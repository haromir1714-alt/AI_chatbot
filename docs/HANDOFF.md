# 다른 환경에서 이어서 작업하기

기록일: 2026-11-29 (한국 시간). 마지막 제공된 사용자 출력 기준이며, 이후 결과는 마무리할 때 갱신한다.

## 프로젝트와 실행

- 프로젝트: 커스텀 AI / 로컬 웹 기반 문서 RAG. 프로그래밍 공식 문서를 시작 자료로 사용한다.
- 현재 PC 프로젝트 폴더: `%USERPROFILE%\Projects\custom_ai_term_20261129`.
- Python 3.12.10, Ollama 0.40.18. 서버는 Python 기본 모듈만 사용하므로 현재 추가 pip 패키지가 필요 없다.
- 서버: `.venv\Scripts\python.exe main.py`, 접속: http://127.0.0.1:8000.
- LLM: `qwen3:4b-instruct-2507-q4_K_M`, 임베딩: `qwen3-embedding:0.6b` (1024차원).
- 사용자는 CMD 명령으로 진행한다. PowerShell 문법과 섞지 않는다.

## 확인된 완료 범위

- 일반 대화, 임베딩, 저장·재읽기, 검색, 웹 자료 선택·답변·근거·원문 표시를 확인했다.
- 두 가상 도서관의 운영·대출·근거 없는 질문·무관 질문: 실제 로컬 모델 8/8 통과.
- 모델이 인용을 재생성하다 낸 오타를 구간 ID 선택 + 프로그램의 원문 복사로 보완했다.
- 선택 문서 제목을 모델에 전달하도록 보완한 뒤 범위 검사 8/8과 웹의 야간 운영 시간 답변을 확인했다.
- 최신 사용자 rag.py: `SCHEMA`는 `insufficient, chunk_ids`, `SCOPE_CONTEXT_REVISION = 1`.
- 공식 Python 문서 수집 파서 수정: 사용자 PC에서 파서 검사 12개와 LOCAL_GUARDS_OK 통과.
- 실제 수집 결과: NETWORK_POLICY_OK, METHOD_COUNT=11, 임베딩 2배치, PYTHON_DOC_REGISTERED, CHUNK_COUNT=11.

## 바로 이어서 확인할 일

공식 문서 등록 뒤 `QUESTION: list.append(x)는 무엇을 하나요?`까지 출력되었다.
첫 질문 이후의 결과는 아직 받지 못했으므로 공식 문서 RAG 3/3이나 웹 검증 완료로 기록하지 않는다.
먼저 현재 실행 중인 수집 스크립트의 나머지 출력을 받아 확인한다. 재실행이 필요할 때만 아래 명령을 사용한다.

```bat
".venv\Scripts\python.exe" -u scripts\ingest_python_methods.py
```

실제 3사례 결과를 검토한 뒤 웹에서 Python 자료를 선택하고 같은 질문·출처·원문을 대조한다.
이후 반복 등록, 실패 입력, 범위 유지 검증과 관리 기능 구현을 진행한다.
일반 URL 입력·인증·삭제·외부 공개·동시 사용은 완료된 기능으로 주장하지 않는다.

## 저장 자료

| ID | 자료 | 구간 |
| --- | --- | --- |
| 718a42b06f7e4c0ca88c3dfdce55dcec | 가상 도서관 안내 (시험용) | 5 |
| 2a801a94f2b540bd8e0895db19f53ad4 | 가상 야간 도서관 안내 (범위 시험용) | 4 |
| 3649a874f53a4fc6bd55d3ab81ec9d01 | Python 3.12 list methods (공식 문서 발췌) | 11 |

원본 위치는 `data/search_check_runs/<ID>/store.json`이다.
`project_handoff.py snapshot`으로 세 자료의 원문·벡터를 `handoff/stores`에 복사한다.
이 폴더와 manifest는 Git으로 옮긴다. 다른 임의의 자료는 자동 포함하지 않는다.

## 반드시 유지할 작업 원칙

- 사용자 PC의 최신 파일을 Git에 올린다. 예전 전체 ZIP으로 최신 rag.py를 덮어쓰지 않는다.
- 기존 자료를 지우거나 덮어쓰지 않는다. 복원 중 같은 ID의 내용이 다르면 멈추고 비교한다.
- 모델·가상환경은 PC마다 설치한다. GPU가 다르면 속도와 동작을 다시 확인한다.
- 코드 검사, 사용자 실제 모델 검사, 웹 확인을 구분한다. 유사도는 정답 확률이 아니다.
- 보고서와 발표 PDF에는 확인된 결과와 대기 중인 항목을 구분해 반영한다.
- 새 자료를 추가하면 scripts/project_handoff.py의 KNOWN 목록과 이 인계 문서에도 추가해 다음 스냅샷에 포함한다.
- 사용자가 “일단 끝내자”라고 하면 인계 내용·자료 스냅샷·보고서를 갱신하고 Git commit/push 결과까지 확인한다.
- 다음 대화에 이 파일과 `handoff/manifest.json`, `git log -1 --oneline`, 최신 검사 출력을 함께 제공한다.

## 마무리 때 갱신할 칸

- 이번 작업의 마지막 성공 명령과 결과:
- 새 오류 또는 미완료 검사:
- 바로 다음에 실행할 명령:
- 보고서·발표 최신 파일:
- GitHub 주소 및 마지막 업로드 커밋:

저장소: https://github.com/haromir1714-alt/AI_chatbot

이관 도구 검사 8개는 AI 환경과 사용자 Windows에서 모두 통과했다.
사용자 PC에서 GIT_SETUP_OK, main 브랜치와 지정 origin을 확인했다.
HANDOFF_SNAPSHOT_OK / DOCUMENT_COUNT: 3 / MODEL_DIGEST_COUNT: 2 / HANDOFF_CHECK_OK를 확인했다.
사용자 git status 목록에서 코드·문서·세 자료 스냅샷을 확인했고 .venv, 원본 data, 백업은 목록에 없었다.
Git commit/push, GitHub에서 다시 clone한 자료 복원은 아직 확인 전이다. 최종 결과는 docs/SESSION_CHECKPOINT.md를 참고한다.
