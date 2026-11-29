# Python 공식 문서 파서 수정

## 확인된 오류

사용자 PC에서 LOCAL_GUARDS_OK와 NETWORK_POLICY_OK 이후 11개 메서드를 모두 찾지 못했다.
네트워크 다운로드와 본문 구조 해석을 구분해 조사했다.

2026-11-29 AI 환경에서도 동일 URL의 실제 HTML 96,503바이트를 내려받았다.
현재 문서의 메서드 정의는 `dl.py.method` 안에 있고, `dt`에 `id="list.append"` 같은 ID가 없다.
표시 서명은 list.·append·인자 등이 여러 span에 나뉘어 있다.
기존 파서는 dt ID가 있어야 이름과 서명 수집을 시작해 전부 누락했다.

대상: https://docs.python.org/3.12/tutorial/datastructures.html

## 수정 범위

- python_methods_parser.py: ID 유무와 무관하게 표시 서명을 모아 list 메서드를 식별.
- scripts/fix_python_methods_parser.py: 기존 수집기의 MethodParser 클래스만 새 모듈 import로 교체.
- tests/test_python_methods_parser.py: 파서 회귀 검사 12개.
- tests/test_parser_patch.py: 패치 변경 범위·재실행·실패 복원 검사 4개.

패치 적용기는 원래 수집 스크립트를 백업하고, 파서 외 AST 구조가 유지되는지 검사한다.
회귀 검사나 기존 local_checks가 실패하면 원래 수집 스크립트를 복원한다.
네트워크 정책·임베딩·저장·RAG 로직과 사용자 PC의 최신 rag.py는 교체하지 않는다.
기존 데이터 파일도 변경하지 않는다. 새 파일 네 개와 이 안내만 복사하는 패치다.

## AI 환경에서 실제 확인

- 합성 회귀 12개 + 패치 도구 4개 = 16개 통과.
- 실제 HTML에서 메서드 11개 모두 추출. dt의 list.* ID는 0개임을 별도 확인.
- 추출 본문 1,644자, 현재 분할 함수로 11개 구간.
- 구간 내용과 정규화 본문의 문자 위치 일치 확인.
- 실제 모델 임베딩·LLM 질문은 이 검사에서 실행하지 않았다.

## 사용자 CMD

```bat
cd /d "%USERPROFILE%\Projects\custom_ai_term_20261129"
".venv\Scripts\python.exe" scripts\fix_python_methods_parser.py
```

PARSER_FIX_OK이면 다음을 실행한다.

```bat
".venv\Scripts\python.exe" -u scripts\ingest_python_methods.py
```

같은 내용이 이미 있으면 기존 자료를 재사용한다. 파싱 실패했던 이전 실행은
자료 저장 이전에 중단됐으므로 오류 출력만으로 새 자료가 생성됐다고 기록하지 않는다.
Windows에서 전체 수집·저장·실제 질문 3개가 통과하는지는 재실행 결과로 확인해야 한다.

## 소스 기준 주의

사용자 PC에는 구간 ID 선택과 SCOPE_CONTEXT_REVISION=1 수정을 적용해
단위 검사 12개·두 자료의 실제 8사례·최종 야간 웹 답변을 확인한 최신 rag.py가 있다.
이번 패치는 해당 파일을 포함하지 않는다. 이전 전체 ZIP을 덮어써 수동 수정본을 되돌리지 않는다.
최신 사용자 소스 체크포인트는 사용자 제공 출력 기준
data/checkpoints/rag_scope_verified_20261129_185444_007368.zip이다.
