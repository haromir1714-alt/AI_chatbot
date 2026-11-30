"""실행 중인 일반 CMD 서버로 세 지원 URL의 등록·재사용·질문을 실제 검사한다."""
import hashlib
import http.client
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from official_sources import PAGE_URL, LIST_SOURCE

STACK = PAGE_URL + '#using-lists-as-stacks'
QUEUE = PAGE_URL + '#using-lists-as-queues'


def hashes():
    return {p.parent.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((ROOT / 'data/search_check_runs').glob('*/store.json'))}


def request(method, path, data=None):
    conn = http.client.HTTPConnection('127.0.0.1', 8000, timeout=240)
    try:
        body = json.dumps(data, ensure_ascii=False).encode('utf-8') if method == 'POST' else None
        conn.request(method, path, body, {'Content-Type': 'application/json'})
        response = conn.getresponse()
        return response.status, json.loads(response.read())
    finally:
        conn.close()


def main():
    status, catalog = request('GET', '/api/supported-sources')
    if status != 200 or not {LIST_SOURCE, STACK, QUEUE}.issubset({item['url'] for item in catalog.get('sources', [])}):
        raise RuntimeError('Restart main.py with the current URL-registration code first.')
    before = hashes()
    status, listing = request('GET', '/api/documents')
    if status != 200:
        raise RuntimeError('Could not read initial document list.')
    existing = {item['source']: item['id'] for item in listing['documents']}
    report = {'created_kst': datetime.now(timezone(timedelta(hours=9))).isoformat(),
              'store_hashes_before': before, 'rejections': [], 'registrations': [], 'questions': []}
    try:
        for bad in ['http://127.0.0.1/', STACK.replace('docs.python.org', 'docs.python.org.evil.example'),
                    STACK.replace('https:', 'http:'), PAGE_URL, STACK + '?x=1',
                    STACK.replace('#', '?x=1#')]:
            status, result = request('POST', '/api/documents/import-url', {'url': bad})
            passed = status == 422 and hashes() == before
            report['rejections'].append({'url': bad, 'http_status': status, 'passed': passed})
            print('URL_REJECT:', status, 'PASS' if passed else 'REVIEW', flush=True)
        if not all(item['passed'] for item in report['rejections']):
            raise RuntimeError('Invalid URL request check failed.')
        ids = {}
        for source in [LIST_SOURCE, STACK, QUEUE]:
            for attempt in range(2):
                expected_status = 200 if source in existing or attempt else 201
                pre_request = hashes()
                status, result = request('POST', '/api/documents/import-url', {'url': source})
                document = result.get('document', {})
                ident = document.get('id')
                passed = (status == expected_status and document.get('source') == source
                          and result.get('status') == ('registered' if expected_status == 201 else 'reused'))
                if expected_status == 200:
                    passed = passed and ident == (ids.get(source) or existing.get(source)) and hashes() == pre_request
                report['registrations'].append({'source': source, 'attempt': attempt + 1,
                                                 'http_status': status, 'passed': passed, 'result': result})
                print('URL_REGISTER:', source.rsplit('#', 1)[-1], attempt + 1,
                      status, result.get('status', result), 'PASS' if passed else 'REVIEW', flush=True)
                if not passed:
                    raise RuntimeError('Registration or reuse failed; inspect the saved result.')
                ids[source] = ident
        cases = [
            (LIST_SOURCE, 'list.append(x)는 무엇을 하나요?', 'grounded', ['end of the list']),
            (STACK, '이 문서에서 스택은 어떤 순서로 항목을 꺼낸다고 설명하나요?', 'grounded', ['last-in, first-out']),
            (QUEUE, '큐를 구현할 때 어떤 자료형을 사용하라고 하나요?', 'grounded', ['collections.deque']),
            (STACK, '평일 도서관은 몇 시에 열고 몇 시에 닫나요?', 'insufficient', []),
            (QUEUE, '평일 도서관은 몇 시에 열고 몇 시에 닫나요?', 'insufficient', []),
            (QUEUE, '이 문서에서 파이썬을 만든 사람은 누구라고 설명하나요?', 'insufficient', []),
        ]
        for source, question, expected, markers in cases:
            print('QUESTION:', question, flush=True)
            ident = ids[source]
            status, result = request('POST', '/api/rag', {'document_id': ident, 'message': question})
            passed = status == 200 and result.get('status') == expected and result.get('document_id') == ident
            if expected == 'grounded':
                _, original = request('GET', '/api/documents/' + ident)
                text = original['document']['text']
                passed = (passed and bool(result.get('sources'))
                          and all(marker in result.get('answer', '') for marker in markers)
                          and all(s['source'] == source and text[s['start']:s['end']] == s['quote']
                                  for s in result.get('sources', [])))
            else:
                passed = passed and result.get('sources') == []
            report['questions'].append({'source': source, 'question': question,
                                        'http_status': status, 'passed': passed, 'result': result})
            print('STATUS:', result.get('status'), 'PASS' if passed else 'REVIEW', flush=True)
            print('ANSWER:', result.get('answer', result), flush=True)
        status, listing = request('GET', '/api/documents')
        expected_ids = set(before) | set(ids.values())
        report['list_ok'] = status == 200 and {d['id'] for d in listing['documents']} == expected_ids
    finally:
        after = hashes()
        report['store_hashes_after'] = after
        report['original_stores_unchanged'] = all(after.get(ident) == value for ident, value in before.items())
        output = ROOT / 'data/verification_runs' / ('url_ingestion_' + datetime.now(
            timezone(timedelta(hours=9))).strftime('%Y%m%d_%H%M%S_%f') + '.json')
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('RESULT_FILE:', output.relative_to(ROOT), flush=True)
        print('ORIGINAL_STORES_UNCHANGED:', report['original_stores_unchanged'], flush=True)
    passed = (report['original_stores_unchanged'] and report.get('list_ok')
              and all(item['passed'] for item in report['questions']))
    print('URL_INGESTION_CHECK_OK' if passed else 'URL_INGESTION_CHECK_REVIEW', flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
