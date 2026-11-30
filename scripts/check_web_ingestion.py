"""실제 서버의 기존 Python 자료 재등록 API·요청 거절·등록 후 질문을 확인한다."""
import hashlib
import http.client
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta

ROOT = Path(__file__).resolve().parents[1]
PYTHON_ID = '3649a874f53a4fc6bd55d3ab81ec9d01'
SOURCE = 'https://docs.python.org/3.12/tutorial/datastructures.html#more-on-lists'


def hashes():
    return {p.parent.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((ROOT / 'data/search_check_runs').glob('*/store.json'))}


def request(method, path, payload=None, headers=None):
    connection = http.client.HTTPConnection('127.0.0.1', 8000, timeout=180)
    values = {'Content-Type': 'application/json'}
    values.update(headers or {})
    body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode('utf-8')
    try:
        connection.request(method, path, body, values)
        response = connection.getresponse()
        return response.status, json.loads(response.read())
    finally:
        connection.close()


def main():
    before = hashes()
    if PYTHON_ID not in before:
        raise ValueError('Restore the existing Python fixture before running this reuse check.')
    report = {'created_kst': datetime.now(timezone(timedelta(hours=9))).isoformat(),
              'store_hashes_before': before, 'registration': [], 'rejected_requests': []}
    endpoint = '/api/documents/import-python'
    try:
        invalid = [
            ('url_override', endpoint, {'url': 'http://127.0.0.1'}, {}, 422),
            ('query_override', endpoint + '?url=http://127.0.0.1', {}, {}, 422),
            ('array_payload', endpoint, [], {}, 422),
            ('wrong_type', endpoint, {}, {'Content-Type': 'text/plain'}, 415),
            ('foreign_origin', endpoint, {}, {'Origin': 'https://outside.example'}, 403),
            ('foreign_host', endpoint, {}, {'Host': 'outside.invalid'}, 400),
        ]
        for name, route, payload, headers, expected in invalid:
            status, result = request('POST', route, payload, headers)
            passed = status == expected and 'detail' in result
            report['rejected_requests'].append({'name': name, 'expected_status': expected,
                                                'actual_status': status, 'passed': passed})
            print('REGISTRATION_INPUT:', name, status, 'PASS' if passed else 'REVIEW', flush=True)
        if not all(x['passed'] for x in report['rejected_requests']):
            raise RuntimeError('New registration API is unavailable or its request guards failed.')
        for attempt in range(2):
            status, result = request('POST', endpoint, {})
            document = result.get('document', {})
            passed = (status == 200 and result.get('status') == 'reused'
                      and document.get('id') == PYTHON_ID and document.get('source') == SOURCE
                      and document.get('chunk_count') == 11 and hashes() == before)
            report['registration'].append({'attempt': attempt + 1, 'http_status': status,
                                            'passed': passed, 'result': result})
            print('WEB_REGISTRATION:', attempt + 1, status, result.get('status', result),
                  'PASS' if passed else 'REVIEW', flush=True)
            if not passed:
                raise RuntimeError('Expected reuse of the existing Python document.')
        status, listing = request('GET', '/api/documents')
        report['list_unchanged'] = status == 200 and {d['id'] for d in listing['documents']} == set(before)
        status, result = request('POST', '/api/rag', {'document_id': PYTHON_ID, 'message': 'list.append(x)는 무엇을 하나요?'})
        passed = (status == 200 and result.get('status') == 'grounded'
                  and result.get('document_id') == PYTHON_ID and 'end of the list' in result.get('answer', '')
                  and bool(result.get('sources')) and all(s['source'] == SOURCE for s in result['sources']))
        report['post_registration_rag'] = {'passed': passed, 'http_status': status, 'result': result}
        print('POST_REGISTRATION_RAG:', 'PASS' if passed else 'REVIEW', flush=True)
    finally:
        report['store_hashes_after'] = hashes()
        report['stores_unchanged'] = report['store_hashes_after'] == before
        stamp = datetime.now(timezone(timedelta(hours=9))).strftime('%Y%m%d_%H%M%S_%f')
        out = ROOT / 'data/verification_runs' / ('web_ingestion_' + stamp + '.json')
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('RESULT_FILE:', out.relative_to(ROOT), flush=True)
        print('ALL_STORES_UNCHANGED:', report['stores_unchanged'], flush=True)
    passed = (report['stores_unchanged'] and report['list_unchanged']
              and all(x['passed'] for x in report['registration'])
              and report['post_registration_rag']['passed'])
    print('WEB_INGESTION_CHECK_OK' if passed else 'WEB_INGESTION_CHECK_REVIEW', flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
