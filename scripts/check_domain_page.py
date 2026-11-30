"""실제 허용 페이지 등록·재사용·질문과 기존 파일 보존을 확인한다."""
from datetime import datetime, timedelta, timezone
import http.client
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.check_url_ingestion import hashes
from knowledge_store import load_store

URL = 'https://ko.javascript.info/intro'


def request(method, path, payload=None):
    connection = http.client.HTTPConnection('127.0.0.1', 8000, timeout=300)
    try:
        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode('utf-8')
        connection.request(method, path, body, {'Content-Type': 'application/json'} if body else {})
        response = connection.getresponse()
        return response.status, json.loads(response.read())
    finally:
        connection.close()


def main():
    before = hashes()
    report = {'created_kst': datetime.now(timezone(timedelta(hours=9))).isoformat(),
              'store_hashes_before': before, 'registrations': [], 'rejections': [], 'questions': [], 'passed': False}
    output = ROOT / 'data/verification_runs' / ('domain_page_' + datetime.now(
        timezone(timedelta(hours=9))).strftime('%Y%m%d_%H%M%S_%f') + '.json')
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        status, report['policy'] = request('GET', '/api/allowed-domains')
        assert status == 200 and report['policy']['domains'] == ['ko.javascript.info']
        _, listing = request('GET', '/api/documents')
        report['documents_before'] = listing['documents']
        for url in ['https://example.com/intro', 'http://ko.javascript.info/intro',
                    'https://127.0.0.1/intro', 'https://ko.javascript.info.evil.example/intro',
                    'https://user@ko.javascript.info/intro', 'https://ko.javascript.info/intro?x=1',
                    'https://ko.javascript.info/intro#title', 'https://ko.javascript.info/']:
            status, data = request('POST', '/api/documents/import-domain-url', {'url': url})
            assert status == 422 and hashes() == before
            report['rejections'].append({'url': url, 'status': status, 'result': data})
        print('DOMAIN_REJECTIONS_OK', len(report['rejections']), flush=True)
        for index in range(2):
            print('REGISTERING_ALLOWED_PAGE', index + 1, flush=True)
            status, data = request('POST', '/api/documents/import-domain-url', {'url': URL})
            report['registrations'].append({'status': status, 'result': data})
            assert status in {200, 201} and data['status'] in {'registered', 'reused'}, data
            if index:
                assert status == 200 and data['status'] == 'reused' and data['document'] == first
                assert hashes() == after_first
            else:
                first = data['document']
                after_first = hashes()
                assert all(after_first.get(ident) == digest for ident, digest in before.items())
            print('REGISTRATION', status, data['status'], data['document']['id'], flush=True)
        status, listing = request('GET', '/api/documents')
        assert status == 200
        report['documents_after'] = listing['documents']
        ident = first['id']
        store = load_store(ROOT / 'data/search_check_runs' / ident / 'store.json')
        assert store['document']['source'] == URL and store['document']['ingestion_kind'] == 'allowed-domain-page-v1'
        status, report['original'] = request('GET', '/api/documents/' + ident)
        assert status == 200 and report['original']['document'] == store['document']
        cases = [('자바스크립트는 무엇을 하기 위해 만들어진 언어인가요?', 'grounded', '생동감'),
                 ('도서관의 평일 운영 시간은 어떻게 되나요?', 'insufficient', '')]
        for question, expected, marker in cases:
            print('QUESTION', question, flush=True)
            status, result = request('POST', '/api/rag', {'document_id': ident, 'message': question})
            report['questions'].append({'question': question, 'status': status, 'result': result})
            assert status == 200 and result['status'] == expected and result['document_id'] == ident, result
            if expected == 'grounded':
                assert marker in result['answer'] and result['sources']
                for source in result['sources']:
                    assert source['source'] == URL and source['quote'] == store['document']['text'][source['start']:source['end']]
            else:
                assert not result['sources']
            print('QUESTION_PASS', expected, flush=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        node = shutil.which('node')
        if not node:
            raise RuntimeError('Node.js is required for the verification replay.')
        replay = subprocess.run([node, str(ROOT / 'scripts/check_domain_dom.cjs'), str(output)], cwd=ROOT,
                                capture_output=True, text=True, encoding='utf-8', timeout=30)
        report['dom_replay'] = {'exit_code': replay.returncode, 'output': replay.stdout.strip()}
        assert replay.returncode == 0, replay.stderr
        print(replay.stdout.strip(), flush=True)
        assert hashes() == after_first
        report['passed'] = True
    finally:
        report['store_hashes_after'] = hashes()
        report['old_stores_unchanged'] = all(report['store_hashes_after'].get(k) == v for k, v in before.items())
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('RESULT_FILE', output.relative_to(ROOT), flush=True)
        print('OLD_STORES_UNCHANGED', report['old_stores_unchanged'], flush=True)
    print('DOMAIN_PAGE_CHECK_OK')


if __name__ == '__main__':
    main()
