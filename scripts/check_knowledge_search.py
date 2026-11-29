"""가상 시험 문서 분할 -> 임베딩 -> 새 파일 저장 -> 재읽기 -> 검색."""
import argparse
import http.client
from pathlib import Path
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from knowledge_store import MODEL, EXPECTED_DIMENSION, split_text, embed_texts, make_store, save_new_store, load_store, search

QUESTIONS = [
    ("평일 도서관은 몇 시에 열고 몇 시에 닫나요?", ["오전 9시", "오후 6시"]),
    ("한 사람이 책을 최대 몇 권 빌릴 수 있고 대출 기간은 며칠인가요?", ["최대 3권", "14일"]),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inspect', help='저장 파일을 읽기만 하여 새 프로세스에서 재확인')
    args = parser.parse_args()
    try:
        if args.inspect:
            store = load_store(args.inspect)
            print('STORE_REOPEN_OK')
            print(f'CHUNK_COUNT={len(store["chunks"])}')
            print(f'DIMENSION={store["dimension"]}')
            return
        text = (ROOT / 'samples/library_guide.txt').read_text(encoding='utf-8')
        chunks = split_text(text)
        print(f'CHUNK_COUNT={len(chunks)}', flush=True)
        print('Embedding sample chunks and two questions... first load may take time.', flush=True)
        vectors = embed_texts([c['text'] for c in chunks] + [q[0] for q in QUESTIONS])
        store = make_store(text, '가상 도서관 안내 (시험용)', 'sample://library_guide', chunks, vectors[:len(chunks)])
        # 실행마다 새 경로를 사용한다. 기존 수집 자료를 수정·삭제하지 않는다.
        folder = ROOT / 'data/search_check_runs' / uuid.uuid4().hex
        folder.mkdir(parents=True, exist_ok=False)
        path = folder / 'store.json'
        save_new_store(path, store)
        loaded = load_store(path)
        print('STORE_READBACK_OK')
        print(f'MODEL={MODEL}')
        print(f'DIMENSION={EXPECTED_DIMENSION}')
        print(f'DATA_FILE={path.relative_to(ROOT)}')
        all_hits = True
        for index, (question, markers) in enumerate(QUESTIONS):
            results = search(loaded, vectors[len(chunks) + index])
            first = results[0]
            hit = all(marker in first['text'] for marker in markers)
            all_hits = all_hits and hit
            print(f'\nQUERY_{index+1}={question}')
            for rank, result in enumerate(results, 1):
                print(f'RANK_{rank}: CHUNK={result["id"]} SCORE={result["score"]:.4f}')
                print(f'TEXT={result["text"]}')
            print(f'EXPECTED_MARKERS_IN_TOP1={"YES" if hit else "NO"}')
        print('\nSEARCH_CHECK_OK' if all_hits else '\nSEARCH_CHECK_REVIEW')
        print('Two fictional sample questions only. Scores are not correctness probabilities.')
        print('No URL download or LLM answer generation was performed.')
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError) as exc:
        print(f'SEARCH_CHECK_FAILED: {exc}')
        raise SystemExit(1)


if __name__ == '__main__':
    main()
