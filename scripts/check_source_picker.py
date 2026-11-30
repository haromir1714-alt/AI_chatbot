"""지원 자료 선택 화면의 실제 API·정적 파일·거절 요청과 저장 보존을 확인한다."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from official_sources import SOURCES, validate_url
from scripts.check_document_catalog import static_check
from scripts.check_url_ingestion import hashes, request


def main():
    before = hashes()
    report = {'created_kst': datetime.now(timezone(timedelta(hours=9))).isoformat(),
              'store_hashes_before': before, 'rejections': []}
    try:
        status, data = request('GET', '/api/supported-sources')
        items = data.get('sources', [])
        report['supported_sources_ok'] = (status == 200 and len(items) == len(SOURCES)
            and {item['url'] for item in items} == set(SOURCES)
            and all(item['title'] == SOURCES[item['url']][0] and validate_url(item['url']) == item['url'] for item in items))
        report['supported_source_count'] = len(items)
        print('SUPPORTED_SOURCE_LIST:', len(items), 'PASS' if report['supported_sources_ok'] else 'REVIEW', flush=True)
        status, data = request('GET', '/api/documents')
        report['document_count'] = len(data.get('documents', []))
        report['documents_ok'] = status == 200 and {item['id'] for item in data.get('documents', [])} == set(before)
        report['static_ok'] = (
            static_check('/', ['id="source-choice"', 'id="source-choice-status"', 'id="reload-sources"'])
            and static_check('/static/app.js', ['/api/supported-sources', 'loadSupportedSources', 'syncSourceChoice'])
            and static_check('/static/style.css', ['.secondary', '#source-choice-status']))
        for source in ['https://example.com', 'https://docs.python.org/3.12/tutorial/controlflow.html#using-lists-as-queues']:
            status, result = request('POST', '/api/documents/import-url', {'url': source})
            passed = status == 422 and 'detail' in result and hashes() == before
            report['rejections'].append({'source': source, 'http_status': status, 'passed': passed})
            print('UNSUPPORTED_URL:', status, 'PASS' if passed else 'REVIEW', flush=True)
    finally:
        report['store_hashes_after'] = hashes()
        report['stores_unchanged'] = report['store_hashes_after'] == before
        output = ROOT / 'data/verification_runs' / ('source_picker_' + datetime.now(
            timezone(timedelta(hours=9))).strftime('%Y%m%d_%H%M%S_%f') + '.json')
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('RESULT_FILE:', output.relative_to(ROOT), flush=True)
        print('STORES_UNCHANGED:', report['stores_unchanged'], flush=True)
    passed = (report['supported_sources_ok'] and report['documents_ok'] and report['static_ok']
              and len(report['rejections']) == 2 and all(item['passed'] for item in report['rejections'])
              and report['stores_unchanged'])
    print('SOURCE_PICKER_CHECK_OK' if passed else 'SOURCE_PICKER_CHECK_REVIEW', flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
