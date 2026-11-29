"""기존 저장 파일을 새로 열어 검색·근거 인용·근거 부족 처리를 확인한다."""
import argparse
import http.client
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from knowledge_store import load_store, embed_texts
from rag import LLM_MODEL, answer_question

CASES = [
    ("평일 도서관은 몇 시에 열고 몇 시에 닫나요?", "grounded", ["오전 9시", "오후 6시"]),
    ("한 사람이 책을 최대 몇 권 빌릴 수 있고 대출 기간은 며칠인가요?", "grounded", ["최대 3권", "14일"]),
    ("도서관 주차 요금은 얼마인가요?", "insufficient", []),
    ("화성의 위성은 몇 개인가요?", "insufficient", []),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store', required=True, help='앞 단계가 출력한 store.json 경로')
    args = parser.parse_args()
    try:
        store = load_store(args.store)
        print('STORE_REOPEN_OK', flush=True)
        print(f'DOCUMENT={store["document"]["title"]}', flush=True)
        print(f'CHUNK_COUNT={len(store["chunks"])}', flush=True)
        print('Embedding four test questions...', flush=True)
        vectors = embed_texts([case[0] for case in CASES])
        print(f'LLM_MODEL={LLM_MODEL}', flush=True)
        passed = 0
        for index, (question, expected, markers) in enumerate(CASES):
            print(f'\nCASE_{index+1}: {question}', flush=True)
            print('Waiting for local LLM evidence selection...', flush=True)
            result = answer_question(store, question, vectors[index])
            print('STATUS='+result['status'], flush=True)
            print('ANSWER='+result['answer'], flush=True)
            for source in result['sources']:
                print(f'[{source["number"]}] {source["title"]} | CHUNK={source["chunk_id"]} | CHARS={source["start"]}:{source["end"]}', flush=True)
                print('SOURCE='+source['source'], flush=True)
                print('QUOTE='+source['quote'], flush=True)
            if 'validation_error' in result:
                print('VALIDATION_ERROR='+result['validation_error'], flush=True)
            ok = result['status'] == expected and all(marker in result['answer'] for marker in markers)
            if expected == 'insufficient':
                ok = ok and not result['sources']
            passed += int(ok)
            print('CASE_CHECK='+('PASS' if ok else 'REVIEW'), flush=True)
        print(f'\nRAG_CASES_PASSED={passed}/{len(CASES)}')
        print('RAG_CHECK_OK' if passed == len(CASES) else 'RAG_CHECK_REVIEW')
        print('Fictional sample only. Exact quotes are checked; semantic relevance still needs human review.')
        print('The saved file was read only. No URL download or browser UI change was performed.')
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError) as exc:
        print(f'RAG_CHECK_FAILED: {exc}')
        raise SystemExit(1)


if __name__ == '__main__':
    main()
