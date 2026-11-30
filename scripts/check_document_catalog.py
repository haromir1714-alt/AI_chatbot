"""목록·원문·정적 화면 제공과 재개 환경의 질문 동작을 읽기 전용으로 확인한다."""
import argparse
from datetime import datetime, timedelta, timezone
import http.client
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from document_registry import list_documents
from scripts.check_url_ingestion import hashes, request


def static_check(path, markers):
    conn = http.client.HTTPConnection('127.0.0.1', 8000, timeout=10)
    try:
        conn.request('GET', path)
        response = conn.getresponse()
        raw = response.read()
        source = raw.decode('utf-8')
        return (response.status == 200 and response.getheader('Cache-Control') == 'no-store'
                and all(marker in source for marker in markers))
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skip-model', action='store_true', help='Check the catalog without LLM requests')
    args = parser.parse_args()
    before = hashes()
    report = {'created_kst': datetime.now(timezone(timedelta(hours=9))).isoformat(),
              'store_hashes_before': before, 'originals': [], 'questions': [], 'skip_model': args.skip_model}
    try:
        status, result = request('GET', '/api/documents')
        documents = result.get('documents', [])
        report['list_ok'] = (status == 200 and documents == list_documents(ROOT / 'data/search_check_runs'))
        report['document_count'] = len(documents)
        report['total_chunk_count'] = sum(item['chunk_count'] for item in documents)
        print('CATALOG_LIST:', len(documents), 'PASS' if report['list_ok'] else 'REVIEW', flush=True)
        for item in documents:
            status, original = request('GET', '/api/documents/' + item['id'])
            expected = json.loads((ROOT / 'data/search_check_runs' / item['id'] / 'store.json').read_text(encoding='utf-8'))
            passed = (status == 200 and original.get('document') == expected['document']
                      and original.get('chunk_count') == item['chunk_count']
                      and set(original) == {'id', 'document', 'chunk_count'})
            report['originals'].append({'id': item['id'], 'passed': passed})
        report['static_ok'] = (
            static_check('/', ['id="catalog-search"', 'id="catalog-list"', 'id="selected-document"'])
            and static_check('/static/app.js', ['function renderCatalog()', '검색 결과', 'clearDocumentContext();'])
            and static_check('/static/style.css', ['.document-card', '#catalog-list']))
        print('ORIGINALS:', sum(x['passed'] for x in report['originals']), '/', len(documents), flush=True)
        print('CATALOG_STATIC_FILES:', 'PASS' if report['static_ok'] else 'REVIEW', flush=True)
        if not args.skip_model:
            cases = [
                ('3e9a3235596841a19b55f7210d44b9a8', 'range()가 생성하는 수열에 끝 값도 포함되나요?',
                 'end point is never part'),
                ('2a801a94f2b540bd8e0895db19f53ad4', '평일 도서관은 몇 시에 열고 몇 시에 닫나요?',
                 '오후 10시'),
            ]
            for ident, question, marker in cases:
                print('QUESTION:', question, flush=True)
                status, answer = request('POST', '/api/rag', {'document_id': ident, 'message': question})
                source = next(item['source'] for item in documents if item['id'] == ident)
                passed = (status == 200 and answer.get('status') == 'grounded'
                          and answer.get('document_id') == ident and marker in answer.get('answer', '')
                          and bool(answer.get('sources')) and all(s['source'] == source for s in answer.get('sources', [])))
                report['questions'].append({'document_id': ident, 'question': question,
                                            'http_status': status, 'passed': passed, 'result': answer})
                print('QUESTION_CHECK:', 'PASS' if passed else 'REVIEW', flush=True)
    finally:
        report['store_hashes_after'] = hashes()
        report['stores_unchanged'] = report['store_hashes_after'] == before
        output = ROOT / 'data/verification_runs' / ('document_catalog_' + datetime.now(
            timezone(timedelta(hours=9))).strftime('%Y%m%d_%H%M%S_%f') + '.json')
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('RESULT_FILE:', output.relative_to(ROOT), flush=True)
        print('STORES_UNCHANGED:', report['stores_unchanged'], flush=True)
    passed = (report['list_ok'] and report['static_ok'] and bool(report['originals'])
              and all(x['passed'] for x in report['originals']) and report['stores_unchanged']
              and (args.skip_model or (len(report['questions']) == 2 and all(x['passed'] for x in report['questions']))))
    print('DOCUMENT_CATALOG_CHECK_OK' if passed else 'DOCUMENT_CATALOG_CHECK_REVIEW', flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
