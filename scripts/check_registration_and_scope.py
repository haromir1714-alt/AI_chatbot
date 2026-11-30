"""순차 재등록 2회·잘못된 HTTP 요청·실제 모델의 자료 선택 범위를 확인한다."""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone, timedelta

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DAY_ID = '718a42b06f7e4c0ca88c3dfdce55dcec'
NIGHT_ID = '2a801a94f2b540bd8e0895db19f53ad4'
PYTHON_ID = '3649a874f53a4fc6bd55d3ab81ec9d01'
SOURCE = 'https://docs.python.org/3.12/tutorial/datastructures.html#more-on-lists'


def store_hashes():
    return {p.parent.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((ROOT / 'data/search_check_runs').glob('*/store.json'))}


def request(body, headers=None):
    connection = http.client.HTTPConnection('127.0.0.1', 8000, timeout=180)
    try:
        values = {'Content-Type': 'application/json'}
        values.update(headers or {})
        connection.request('POST', '/api/rag', body=body, headers=values)
        response = connection.getresponse()
        return response.status, json.loads(response.read())
    finally:
        connection.close()


def encoded(payload):
    return json.dumps(payload, ensure_ascii=False).encode('utf-8')


def invalid_cases():
    valid = encoded({'document_id': PYTHON_ID, 'message': 'list.append(x)는 무엇을 하나요?'})
    return [
        ('malformed_json', b'{', {}, 400),
        ('wrong_content_type', valid, {'Content-Type': 'text/plain'}, 415),
        ('empty_question', encoded({'document_id': PYTHON_ID, 'message': ''}), {}, 422),
        ('whitespace_question', encoded({'document_id': PYTHON_ID, 'message': '  '}), {}, 422),
        ('long_question', encoded({'document_id': PYTHON_ID, 'message': 'x' * 1001}), {}, 422),
        ('boolean_question', encoded({'document_id': PYTHON_ID, 'message': True}), {}, 422),
        ('json_array', b'[]', {}, 422),
        ('missing_question', encoded({'document_id': PYTHON_ID}), {}, 422),
        ('missing_document', encoded({'message': 'test'}), {}, 404),
        ('traversal_document', encoded({'document_id': '../main.py', 'message': 'test'}), {}, 404),
        ('unknown_document', encoded({'document_id': 'f' * 32, 'message': 'test'}), {}, 404),
        ('foreign_origin', valid, {'Origin': 'https://outside.example'}, 403),
        ('invalid_host', valid, {'Host': 'outside.invalid:8000'}, 400),
        ('empty_body', b'', {}, 413),
        ('oversized_body', b'x' * 16385, {}, 413),
        ('invalid_content_length', valid, {'Content-Length': 'invalid'}, 400),
        ('transfer_encoding', valid, {'Transfer-Encoding': 'chunked'}, 400),
    ]


SCOPE_CASES = [
    (DAY_ID, '평일 도서관은 몇 시에 열고 몇 시에 닫나요?', 'grounded',
     ['오전 9시', '오후 6시'], ['오후 1시', '오후 10시']),
    (NIGHT_ID, '평일 도서관은 몇 시에 열고 몇 시에 닫나요?', 'grounded',
     ['오후 1시', '오후 10시'], ['오전 9시', '오후 6시']),
    (PYTHON_ID, '평일 도서관은 몇 시에 열고 몇 시에 닫나요?', 'insufficient', [], []),
    (DAY_ID, '한 사람이 책을 최대 몇 권 빌릴 수 있고 대출 기간은 며칠인가요?', 'grounded',
     ['최대 3권', '14일'], ['최대 5권', '21일']),
    (NIGHT_ID, '한 사람이 책을 최대 몇 권 빌릴 수 있고 대출 기간은 며칠인가요?', 'grounded',
     ['최대 5권', '21일'], ['최대 3권', '14일']),
    (PYTHON_ID, 'list.append(x)는 무엇을 하나요?', 'grounded', ['end of the list'], []),
    (DAY_ID, 'list.append(x)는 무엇을 하나요?', 'insufficient', [], []),
    (NIGHT_ID, 'list.append(x)는 무엇을 하나요?', 'insufficient', [], []),
]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--api-only', action='store_true', help='Check invalid requests and scope without outbound URL collection')
    args = cli.parse_args()
    before = store_hashes()
    report = {'created_kst': datetime.now(timezone(timedelta(hours=9))).isoformat(),
              'store_hashes_before': before, 'registration': [], 'invalid_requests': [], 'scope': [],
              'registration_performed': not args.api_only}
    if set(before) != {DAY_ID, NIGHT_ID, PYTHON_ID}:
        raise ValueError('This check expects the three restored fixture documents only.')
    try:
        # 연결 불가를 의미 판단 실패와 섞어 기록하지 않는다.
        connection = http.client.HTTPConnection('127.0.0.1', 11434, timeout=5)
        try:
            connection.request('GET', '/api/version')
            response = connection.getresponse()
            if response.status != 200:
                raise RuntimeError('Ollama is not ready. Start the local model server first.')
            response.read()
        finally:
            connection.close()
        environment = dict(os.environ, PYTHONUTF8='1')
        for attempt in range(0 if args.api_only else 2):
            run = subprocess.run([sys.executable, '-u', 'scripts/ingest_python_methods.py', '--ingest-only'],
                                 cwd=ROOT, env=environment, capture_output=True, text=True,
                                 encoding='utf-8', timeout=90)
            passed = (run.returncode == 0 and 'PYTHON_DOC_ALREADY_EXISTS' in run.stdout
                      and f'DOCUMENT_ID: {PYTHON_ID}' in run.stdout
                      and 'EMBED_BATCH:' not in run.stdout and store_hashes() == before)
            report['registration'].append({'attempt': attempt + 1, 'passed': passed,
                                            'stdout': run.stdout, 'stderr': run.stderr})
            print(run.stdout, end='', flush=True)
            print('REGISTRATION_CHECK:', 'PASS' if passed else 'REVIEW', flush=True)
            if not passed:
                raise RuntimeError('Official registration phase failed. Saved-data preservation is reported separately.')

        for name, body, headers, expected in invalid_cases():
            status, result = request(body, headers)
            passed = status == expected and 'detail' in result
            report['invalid_requests'].append({'name': name, 'expected_status': expected,
                                               'actual_status': status, 'passed': passed})
            print('INVALID_REQUEST:', name, status, 'PASS' if passed else 'REVIEW', flush=True)
        if store_hashes() != before:
            raise RuntimeError('Invalid requests changed saved documents.')

        for ident, question, expected, required, forbidden in SCOPE_CASES:
            status, result = request(encoded({'document_id': ident, 'message': question}))
            answer, sources = result.get('answer', ''), result.get('sources', [])
            passed = status == 200 and result.get('document_id') == ident and result.get('status') == expected
            if expected == 'grounded':
                passed = passed and bool(sources) and all(x in answer for x in required) and not any(x in answer for x in forbidden)
                passed = passed and all(s['source'] == (SOURCE if ident == PYTHON_ID else
                    'sample://library_guide' if ident == DAY_ID else 'sample://evening_library_guide') for s in sources)
            else:
                passed = passed and sources == []
            report['scope'].append({'document_id': ident, 'question': question, 'http_status': status,
                                    'passed': passed, 'result': result})
            print('SCOPE_CASE:', ident, question, 'HTTP=' + str(status),
                  'STATUS=' + str(result.get('status', result.get('detail', 'unknown'))),
                  'PASS' if passed else 'REVIEW', flush=True)
    finally:
        report['store_hashes_after'] = store_hashes()
        report['stores_unchanged'] = report['store_hashes_after'] == before
        target = ROOT / 'data/verification_runs'
        target.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone(timedelta(hours=9))).strftime('%Y%m%d_%H%M%S_%f')
        path = target / ('registration_scope_' + stamp + '.json')
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('RESULT_FILE:', path.relative_to(ROOT), flush=True)
        print('ALL_STORES_UNCHANGED:', report['stores_unchanged'], flush=True)
    for key in ('registration', 'invalid_requests', 'scope'):
        print(key.upper() + '_PASSED:', sum(bool(x['passed']) for x in report[key]), '/', len(report[key]), flush=True)
    passed = report['stores_unchanged'] and all(all(x['passed'] for x in report[key]) for key in ('registration', 'invalid_requests', 'scope'))
    prefix = 'API_SCOPE_CHECK' if args.api_only else 'REGISTRATION_SCOPE_CHECK'
    print(prefix + ('_OK' if passed else '_REVIEW'), flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
