"""선택 범위 시험용 가상 문서 추가. 같은 내용이 이미 있으면 재사용한다."""
import hashlib
import http.client
from pathlib import Path
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from document_registry import list_documents, get_document
from knowledge_store import split_text, embed_texts, make_store, save_new_store

TITLE = '가상 야간 도서관 안내 (범위 시험용)'
SOURCE = 'sample://evening_library_guide'


def register_sample(data_root, text, embedder=embed_texts):
    data_root = Path(data_root)
    digest = hashlib.sha256(text.encode('utf-8')).hexdigest()
    for item in list_documents(data_root):
        if item['source'] != SOURCE:
            continue
        store = get_document(data_root, item['id'])
        if store['document']['sha256'] == digest:
            return item['id'], len(store['chunks']), False
    chunks = split_text(text)
    vectors = embedder([chunk['text'] for chunk in chunks])
    store = make_store(text, TITLE, SOURCE, chunks, vectors)
    ident = uuid.uuid4().hex
    folder = data_root / ident
    folder.mkdir(parents=True, exist_ok=False)
    save_new_store(folder / 'store.json', store)
    return ident, len(chunks), True


def main():
    print('Preparing fictional document for scope checks...', flush=True)
    try:
        text = (ROOT / 'samples/evening_library_guide.txt').read_text(encoding='utf-8')
        ident, count, added = register_sample(ROOT / 'data/search_check_runs', text)
        print('SCOPE_SAMPLE_ADDED' if added else 'SCOPE_SAMPLE_ALREADY_EXISTS')
        print('DOCUMENT='+TITLE)
        print('DOCUMENT_ID='+ident)
        print(f'CHUNK_COUNT={count}')
        print('DATA_FILE='+str(Path('data/search_check_runs') / ident / 'store.json'))
        print('Refresh the web page and select the document by title.')
        print('Fictional sample only. Actual web answer scope still needs checking.')
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError) as exc:
        print(f'SCOPE_SAMPLE_FAILED: {exc}')
        raise SystemExit(1)


if __name__ == '__main__':
    main()
