"""일반 CMD 서버를 통해 두 공식 페이지의 등록·재사용·질문 범위를 검사한다."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from official_sources import CONTROL_URL, PAGE_URL, LIST_SOURCE, SOURCES
from scripts.check_url_ingestion import hashes, request

IF = CONTROL_URL + '#if-statements'
FOR = CONTROL_URL + '#for-statements'
RANGE = CONTROL_URL + '#the-range-function'
QUEUE = PAGE_URL + '#using-lists-as-queues'


def main():
    status, catalog = request('GET', '/api/supported-sources')
    if status != 200 or {item['url'] for item in catalog.get('sources', [])} != set(SOURCES):
        raise RuntimeError('Restart main.py with the current two-page code first.')
    before = hashes()
    status, listing = request('GET', '/api/documents')
    if status != 200:
        raise RuntimeError('Could not read initial documents.')
    existing = {item['source']: item['id'] for item in listing['documents']}
    if not {LIST_SOURCE, QUEUE}.issubset(existing):
        raise RuntimeError('Restore the previously verified documents first.')
    ids = dict(existing)
    report = {'created_kst': datetime.now(timezone(timedelta(hours=9))).isoformat(),
              'store_hashes_before': before, 'rejections': [], 'registrations': [], 'questions': []}
    try:
        invalid = [CONTROL_URL, CONTROL_URL + '#using-lists-as-queues', PAGE_URL + '#if-statements',
                   IF.replace('/3.12/', '/3.13/'), IF.replace('#', '?x=1#'),
                   IF.replace('controlflow.html', '../tutorial/controlflow.html'),
                   IF.replace('docs.python.org', 'docs.python.org.evil.example'),
                   IF.replace('https:', 'http:')]
        for source in invalid:
            status, result = request('POST', '/api/documents/import-url', {'url': source})
            passed = status == 422 and hashes() == before
            report['rejections'].append({'source': source, 'http_status': status, 'passed': passed})
            print('PAGE_URL_REJECT:', status, 'PASS' if passed else 'REVIEW', flush=True)
        if not all(item['passed'] for item in report['rejections']):
            raise RuntimeError('URL scope checks failed.')
        for source, attempts in [(QUEUE, 1), (IF, 2), (FOR, 2), (RANGE, 2)]:
            for attempt in range(attempts):
                expected = 200 if source in ids else 201
                pre_request = hashes()
                status, result = request('POST', '/api/documents/import-url', {'url': source})
                document = result.get('document', {})
                ident = document.get('id')
                passed = (status == expected and document.get('source') == source
                          and result.get('status') == ('registered' if expected == 201 else 'reused'))
                if expected == 200:
                    passed = passed and ident == ids[source] and hashes() == pre_request
                if passed:
                    code, original = request('GET', '/api/documents/' + ident)
                    passed = code == 200 and original['document']['fetch_url'] == source.split('#')[0]
                report['registrations'].append({'source': source, 'attempt': attempt + 1,
                                                 'http_status': status, 'passed': passed, 'result': result})
                print('PAGE_REGISTER:', source.rsplit('#', 1)[-1], attempt + 1,
                      status, result.get('status', result), 'PASS' if passed else 'REVIEW', flush=True)
                if not passed:
                    raise RuntimeError('Registration or fetch_url scope failed.')
                ids[source] = ident
        cases = [
            (IF, 'elif는 무엇의 줄임말인가요?', 'grounded', ['else if']),
            (IF, 'if문에서 else 부분은 필수인가요?', 'grounded', ['optional']),
            (FOR, 'Python의 for문은 시퀀스 항목을 어떤 순서로 순회하나요?', 'grounded', ['in the order that they appear']),
            (RANGE, 'range()가 생성하는 수열에 끝 값도 포함되나요?', 'grounded', ['end point is never part']),
            (RANGE, 'range()는 어떤 숫자 수열을 생성하나요?', 'grounded', ['arithmetic progressions']),
            (IF, '큐를 구현할 때 어떤 자료형을 사용하라고 하나요?', 'insufficient', []),
            (QUEUE, 'elif는 무엇의 줄임말인가요?', 'insufficient', []),
            (RANGE, '이 문서에서 list.append(x)의 동작을 어떻게 설명하나요?', 'insufficient', []),
            (RANGE, '평일 도서관은 몇 시에 열고 몇 시에 닫나요?', 'insufficient', []),
            (LIST_SOURCE, 'list.append(x)는 무엇을 하나요?', 'grounded', ['end of the list']),
        ]
        for source, question, expected, markers in cases:
            print('QUESTION:', question, flush=True)
            ident = ids[source]
            status, result = request('POST', '/api/rag', {'document_id': ident, 'message': question})
            if status != 200:
                report['questions'].append({'source': source, 'question': question, 'http_status': status,
                                            'passed': False, 'result': result})
                raise RuntimeError('Model service failed; this is not a semantic correctness score.')
            passed = result.get('status') == expected and result.get('document_id') == ident
            if expected == 'grounded':
                _, original = request('GET', '/api/documents/' + ident)
                text = original['document']['text']
                passed = (passed and bool(result.get('sources'))
                          and all(marker in result.get('answer', '') for marker in markers)
                          and all(s['source'] == source and text[s['start']:s['end']] == s['quote']
                                  for s in result.get('sources', [])))
            else:
                passed = passed and result.get('sources') == []
            report['questions'].append({'source': source, 'question': question, 'http_status': status,
                                        'passed': passed, 'result': result})
            print('STATUS:', result.get('status'), 'PASS' if passed else 'REVIEW', flush=True)
            print('ANSWER:', result.get('answer', result), flush=True)
        status, listing = request('GET', '/api/documents')
        report['list_ok'] = status == 200 and {d['id'] for d in listing['documents']} == set(ids.values())
    finally:
        after = hashes()
        report['store_hashes_after'] = after
        report['original_stores_unchanged'] = all(after.get(ident) == value for ident, value in before.items())
        output = ROOT / 'data/verification_runs' / ('multiple_pages_' + datetime.now(
            timezone(timedelta(hours=9))).strftime('%Y%m%d_%H%M%S_%f') + '.json')
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('RESULT_FILE:', output.relative_to(ROOT), flush=True)
        print('ORIGINAL_STORES_UNCHANGED:', report['original_stores_unchanged'], flush=True)
    passed = (report['original_stores_unchanged'] and report.get('list_ok')
              and len(report['questions']) == 10 and all(item['passed'] for item in report['questions']))
    print('MULTIPLE_PAGES_CHECK_OK' if passed else 'MULTIPLE_PAGES_CHECK_REVIEW', flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
