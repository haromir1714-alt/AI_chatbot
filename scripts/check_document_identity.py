"""실제 자료를 변경하지 않고 자료 ID 표시·선택·원문 일치를 검사한다."""
from datetime import datetime, timedelta, timezone
import http.client
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from document_registry import list_documents
from scripts.check_url_ingestion import hashes, request


def main(replay_script='check_document_identity_dom.cjs', record_prefix='document_identity',
         success_label='DOCUMENT_IDENTITY_CHECK_OK'):
    before = hashes()
    now = datetime.now(timezone(timedelta(hours=9)))
    output = ROOT / 'data/verification_runs' / (record_prefix + '_' + now.strftime('%Y%m%d_%H%M%S_%f') + '.json')
    output.parent.mkdir(parents=True, exist_ok=True)
    report = {'created_kst': now.isoformat(), 'store_hashes_before': before,
              'documents': [], 'originals': [], 'model_requests': 0, 'passed': False}
    try:
        status, listing = request('GET', '/api/documents')
        documents = listing['documents']
        assert status == 200 and documents == list_documents(ROOT / 'data/search_check_runs')
        assert documents and {doc['id'] for doc in documents} == set(before)
        report['documents'] = documents
        for doc in documents:
            status, original = request('GET', '/api/documents/' + doc['id'])
            expected = json.loads((ROOT / 'data/search_check_runs' / doc['id'] / 'store.json').read_text(encoding='utf-8'))
            assert status == 200 and original['id'] == doc['id'] and original['document'] == expected['document']
            report['originals'].append({'id': doc['id'], 'result': original})
        for url, relative in [('/', 'static/index.html'), ('/static/app.js', 'static/app.js'),
                              ('/static/style.css', 'static/style.css')]:
            connection = http.client.HTTPConnection('127.0.0.1', 8000, timeout=10)
            try:
                connection.request('GET', url)
                response = connection.getresponse()
                assert response.status == 200 and response.read() == (ROOT / relative).read_bytes()
            finally:
                connection.close()
        report['served_files_match'] = True
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        node = shutil.which('node')
        if node is None:
            raise RuntimeError('Node.js is required for the recorded DOM check, not for the app.')
        replay = subprocess.run([node, str(ROOT / 'scripts' / replay_script), str(output)],
                                cwd=ROOT, capture_output=True, text=True, encoding='utf-8', timeout=30)
        report['dom_replay'] = {'exit_code': replay.returncode, 'output': replay.stdout.strip()}
        if replay.returncode:
            raise RuntimeError(replay.stderr)
        print(replay.stdout.strip(), flush=True)
        report['passed'] = hashes() == before
        assert report['passed']
    finally:
        report['store_hashes_after'] = hashes()
        report['stores_unchanged'] = report['store_hashes_after'] == before
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        print('RESULT_FILE:', output.relative_to(ROOT), flush=True)
        print('STORES_UNCHANGED:', report['stores_unchanged'], flush=True)
    print(success_label)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
