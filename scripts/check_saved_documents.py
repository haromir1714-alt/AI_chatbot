"""저장 자료 무결성과 미완성 폴더를 읽기 전용으로 점검한다. 파일을 수정하지 않는다."""
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from knowledge_store import load_store


def inspect_documents(data_root):
    root = Path(data_root)
    documents, issues, groups = [], [], {}
    if not root.is_dir():
        return {'documents': [], 'issues': [{'id': None, 'problem': 'data_folder_missing'}],
                'repeated_content': []}
    for folder in sorted(root.iterdir()):
        if not re.fullmatch(r'[0-9a-f]{32}', folder.name):
            continue
        if folder.is_symlink() or not folder.is_dir():
            issues.append({'id': folder.name, 'problem': 'unexpected_document_path'})
            continue
        path = folder / 'store.json'
        if path.is_symlink():
            issues.append({'id': folder.name, 'problem': 'unexpected_store_link'})
            continue
        if not path.is_file():
            issues.append({'id': folder.name, 'problem': 'incomplete_document'})
            continue
        try:
            store = load_store(path)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            issues.append({'id': folder.name, 'problem': 'invalid_store', 'error': type(exc).__name__})
            continue
        document = store['document']
        documents.append({'id': folder.name, 'title': document['title'], 'source': document['source'],
                          'chunk_count': len(store['chunks']), 'text_sha256': document['sha256'],
                          'file_sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        key = (document['source'], document['sha256'])
        groups.setdefault(key, []).append(folder.name)
        if any(p.name != 'store.json' for p in folder.iterdir()):
            issues.append({'id': folder.name, 'problem': 'additional_files_present'})
    repeated = [{'source': source, 'text_sha256': digest, 'ids': ids}
                for (source, digest), ids in groups.items() if len(ids) > 1]
    return {'documents': documents, 'issues': issues, 'repeated_content': repeated}


def main():
    report = inspect_documents(ROOT / 'data/search_check_runs')
    print('DOCUMENT_COUNT:', len(report['documents']))
    print('ISSUE_COUNT:', len(report['issues']))
    print('REPEATED_CONTENT_GROUPS:', len(report['repeated_content']))
    for item in report['documents']:
        print('DOCUMENT:', item['id'], '|', item['title'], '| CHUNKS:', item['chunk_count'])
    if report['issues'] or report['repeated_content']:
        print(json.dumps({'issues': report['issues'], 'repeated_content': report['repeated_content']},
                         ensure_ascii=False, indent=2))
        print('SAVED_DOCUMENTS_REVIEW_REQUIRED')
        return 1
    print('SAVED_DOCUMENTS_OK')
    print('Read only. No documents were repaired, removed or downloaded.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
