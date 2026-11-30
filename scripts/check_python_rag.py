"""저장된 Python 공식 문서의 세 질문을 실제 모델로 검사한다. 재수집·저장 없음."""
import argparse
import hashlib
import http.client
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from knowledge_store import embed_texts, load_store
from rag import answer_question

SOURCE = 'https://docs.python.org/3.12/tutorial/datastructures.html#more-on-lists'
DEFAULT_STORE = ROOT / 'data/search_check_runs/3649a874f53a4fc6bd55d3ab81ec9d01/store.json'
CASES = [
    ('list.append(x)는 무엇을 하나요?', 'grounded', ['end of the list']),
    ('list.extend(iterable)는 무엇을 하나요?', 'grounded', ['from the iterable']),
    ('이 문서에서 파이썬을 만든 사람은 누구라고 설명하나요?', 'insufficient', []),
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store', type=Path, default=DEFAULT_STORE)
    args = parser.parse_args()
    path = args.store.resolve()
    original = digest(path)
    store = load_store(path)
    if store['document']['source'] != SOURCE:
        raise ValueError('Expected the saved official Python list-methods extract.')
    print('STORE_REOPEN_OK', flush=True)
    print('DOCUMENT:', store['document']['title'], flush=True)
    print('CHUNK_COUNT:', len(store['chunks']), flush=True)
    print('STORE_SHA256:', original, flush=True)
    print('Embedding three questions...', flush=True)
    started = time.perf_counter()
    vectors = embed_texts([question for question, _, _ in CASES])
    print('QUERY_EMBEDDING_SECONDS:', round(time.perf_counter() - started, 2), flush=True)
    passed = 0
    try:
        for index, (question, expected, markers) in enumerate(CASES):
            print('\nQUESTION:', question, flush=True)
            started = time.perf_counter()
            result = answer_question(store, question, vectors[index])
            ok = result['status'] == expected
            if expected == 'grounded':
                ok = ok and bool(result['sources']) and all(
                    marker in result['answer'] for marker in markers
                ) and all(item['source'] == SOURCE for item in result['sources'])
            else:
                ok = ok and not result['sources']
            passed += int(ok)
            print('STATUS:', result['status'], flush=True)
            print('ANSWER:', result['answer'], flush=True)
            print('SOURCES:', json.dumps(result['sources'], ensure_ascii=False), flush=True)
            print('RETRIEVED_CHUNK_IDS:', result['retrieved_chunk_ids'], flush=True)
            if 'validation_error' in result:
                print('VALIDATION_ERROR:', result['validation_error'], flush=True)
            print('ELAPSED_SECONDS:', round(time.perf_counter() - started, 2), flush=True)
            print('CASE_CHECK:', 'PASS' if ok else 'REVIEW', flush=True)
    finally:
        if digest(path) != original:
            raise RuntimeError('Saved store changed during the check.')
        print('\nREAD_ONLY_STORE_OK', flush=True)
    print(f'PYTHON_RAG_CASES_PASSED={passed}/{len(CASES)}', flush=True)
    print('PYTHON_RAG_CHECK_OK' if passed == len(CASES) else 'PYTHON_RAG_CHECK_REVIEW', flush=True)
    print('Three fixed questions only; marker checks are not a general accuracy measure.', flush=True)
    return 0 if passed == len(CASES) else 1


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, http.client.HTTPException, ValueError, RuntimeError) as exc:
        print('PYTHON_RAG_CHECK_FAILED:', type(exc).__name__, str(exc), flush=True)
        raise SystemExit(2)
