"""시험 저장 폴더 안의 문서를 ID로 조회한다. 브라우저에서 경로를 받지 않는다."""
from pathlib import Path
import re

from knowledge_store import load_store

ID_PATTERN = re.compile(r'[0-9a-f]{32}')


def get_document(root, document_id):
    if not isinstance(document_id, str) or ID_PATTERN.fullmatch(document_id) is None:
        raise FileNotFoundError('자료를 찾을 수 없습니다.')
    root = Path(root).resolve()
    directory = root / document_id
    path = directory / 'store.json'
    if directory.is_symlink() or path.is_symlink() or not path.resolve().is_relative_to(root):
        raise FileNotFoundError('자료를 찾을 수 없습니다.')
    return load_store(path)


def list_documents(root):
    root = Path(root)
    if not root.exists():
        return []
    documents = []
    for directory in sorted(root.iterdir(), key=lambda p: p.name):
        if ID_PATTERN.fullmatch(directory.name) is None:
            continue
        try:
            store = get_document(root, directory.name)
        except (OSError, ValueError, KeyError, TypeError):
            continue
        documents.append({'id': directory.name, 'title': store['document']['title'],
                          'source': store['document']['source'], 'chunk_count': len(store['chunks'])})
    return documents
