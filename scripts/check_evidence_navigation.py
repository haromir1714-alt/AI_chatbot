"""실제 모델 인용 위치를 원문과 대조하고 같은 응답을 DOM 모의 검사로 재생한다."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.check_url_ingestion import hashes, request
from scripts.check_document_catalog import static_check


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--api-only', action='store_true', help='Skip Node DOM replay; still run real model questions')
    args = cli.parse_args()
    status, listing = request('GET', '/api/documents')
    if status != 200:
        raise RuntimeError('Web server document list unavailable.')
    status, supported = request('GET', '/api/supported-sources')
    if status != 200:
        raise RuntimeError('Supported sources unavailable.')
    before = hashes()
    stamp = datetime.now(timezone(timedelta(hours=9))).strftime('%Y%m%d_%H%M%S_%f')
    output = ROOT / 'data/verification_runs' / ('evidence_navigation_' + stamp + '.json')
    output.parent.mkdir(parents=True, exist_ok=True)
    report = {'created_kst': datetime.now(timezone(timedelta(hours=9))).isoformat(),
              'documents': listing['documents'], 'supported_sources': supported,
              'store_hashes_before': before, 'cases': [], 'api_only': args.api_only}
    try:
        report['static_ok'] = (static_check('/', ['id="original-status"'])
                               and static_check('/static/app.js', ['Array.from(text)', 'showEvidence', 'documentVersion'])
                               and static_check('/static/style.css', ['evidence-highlight']))
        cases = [
            ('3e9a3235596841a19b55f7210d44b9a8', 'range()가 생성하는 수열에 끝 값도 포함되나요?', 'grounded', 'end point is never part'),
            ('2a801a94f2b540bd8e0895db19f53ad4', '평일 도서관은 몇 시에 열고 몇 시에 닫나요?', 'grounded', '오후 10시'),
            ('3e9a3235596841a19b55f7210d44b9a8', '평일 도서관은 몇 시에 열고 몇 시에 닫나요?', 'insufficient', ''),
        ]
        for ident, question, expected, marker in cases:
            print('QUESTION:', question, flush=True)
            status, result = request('POST', '/api/rag', {'document_id': ident, 'message': question})
            code, original = request('GET', '/api/documents/' + ident)
            passed = (status == 200 and code == 200 and result.get('document_id') == ident
                      and result.get('status') == expected and marker in result.get('answer', ''))
            if expected == 'grounded':
                text = original['document']['text']
                passed = (passed and bool(result.get('sources')) and all(
                    type(s.get('start')) is int and type(s.get('end')) is int
                    and 0 <= s['start'] < s['end'] <= len(text)
                    and text[s['start']:s['end']] == s['quote']
                    and s['source'] == original['document']['source'] for s in result.get('sources', [])))
            else:
                passed = passed and result.get('sources') == []
            report['cases'].append({'document_id': ident, 'question': question, 'http_status': status,
                                    'passed': passed, 'result': result, 'original': original})
            print('EVIDENCE_CASE:', expected, 'PASS' if passed else 'REVIEW', flush=True)
            if status != 200:
                raise RuntimeError('Model service request failed; inspect recorded status before retrying.')
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        if not args.api_only and all(item['passed'] for item in report['cases']):
            node = shutil.which('node')
            if node is None:
                raise RuntimeError('Node is required for DOM replay; use --api-only to skip it explicitly.')
            result = subprocess.run([node, str(ROOT / 'scripts/check_evidence_dom.cjs'), str(output)],
                                    cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=30)
            report['dom_replay'] = {'passed': result.returncode == 0, 'stdout': result.stdout, 'stderr': result.stderr}
            print(result.stdout.strip(), flush=True)
    finally:
        report['store_hashes_after'] = hashes()
        report['stores_unchanged'] = report['store_hashes_after'] == before
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('RESULT_FILE:', output.relative_to(ROOT), flush=True)
        print('STORES_UNCHANGED:', report['stores_unchanged'], flush=True)
    passed = (report['static_ok'] and report['stores_unchanged'] and len(report['cases']) == 3
              and all(item['passed'] for item in report['cases'])
              and (args.api_only or report.get('dom_replay', {}).get('passed', False)))
    print('EVIDENCE_NAVIGATION_CHECK_OK' if passed else 'EVIDENCE_NAVIGATION_CHECK_REVIEW', flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
