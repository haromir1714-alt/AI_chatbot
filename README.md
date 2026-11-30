# 커스텀 AI — 로컬 문서 RAG

Windows에서 Ollama와 Python 기본 모듈 서버로 실행하는 개발 중 프로젝트다. 문서를 분할·임베딩해 저장하고, 웹에서 선택한 자료의 원문 근거와 출처를 확인하며 질문한다. 모델 가중치 재학습은 하지 않는다.

## 바로 이어서 작업하기

1. [현재 상태](docs/HANDOFF.md)와 [종료 전 체크포인트](docs/SESSION_CHECKPOINT.md)를 읽는다.
2. 다른 PC라면 [GitHub 다운로드·복원 절차](docs/PORTABILITY.md)를 따른다.
3. 새 대화에서는 [인계 프롬프트](docs/RESUME_PROMPT.md)를 사용한다.

저장소: https://github.com/haromir1714-alt/AI_chatbot

## 현재 확인한 범위

답변 출처의 ‘원문에서 확인’으로 저장 원문을 열고 해당 인용문을 강조·이동한다. 관련 Python35개·모의DOM33개, 실제 모델3질문·실제 응답 DOM 재생3사례(강조2·근거부족1) 통과. 문서8개 파일 해시 동일. 사용자도 영문·한글 강조·위치 이동·자료 변경 초기화·근거 부족 표시를 모두 정상 확인했다. 최신 보고서: docs/evidence_navigation_verification_20261130.md/PDF, 발표v0.18. 사용 안내: docs/EVIDENCE_NAVIGATION.md, 보고서용 문장: docs/report_notes_20261130.md. 아직 commit/push 전이다. 아래는 이전 단계 기록이다.

최신11/30: 공식 자료6개 선택 메뉴·URL 자동 입력·직접 입력 동기화·목록 재시도. 관련Python29개·모의DOM23개, 실제 지원 목록6개·비지원 요청2개 거절·기존8파일 보존 확인. 사용자도 새 메뉴와 자료 검색·선택·원문을 정상 확인했다. [최신 보고서](docs/source_picker_verification_20261130.md).

11/30 최신 기능: [등록 자료 찾기](docs/DOCUMENT_CATALOG.md). 제목·출처로 검색해 카드를 선택하고 현재 문서·출처를 확인한다. 관련Python29개·모의DOM17개, 실제 목록/원문8개·질문2개 통과. 자료8개 파일은 유지됐다. [최신 보고서](docs/document_catalog_verification_20261130.md).

아래는 이전 단계 기록이다.

최신 기능: [공식 문서 URL 입력](docs/URL_REGISTRATION.md). Python 3.12 자료구조·제어 흐름 두 페이지의 리스트 메서드·스택·큐·if·for·range 여섯 구간을 등록하고 자동 선택한다. 지원 목록 밖의 주소는 다운로드 전에 거절한다. 이전 고정 버튼 단계의 검증은 [이전 보고서](docs/web_registration_verification_20261129.md)에 보존한다.

이전 한 페이지 URL 단계: Python124개·모의DOM8개, 실제 등록6회·URL거절6개·모델질문6개 통과. 자료5개·모델digest2개 스냅샷 확인. [이전 URL 단계 보고서](docs/url_registration_verification_20261129.md). 두 페이지 단계의 실제 검증은 별도로 기록한다.

최신 두 페이지 단계: 전체Python134개·모의DOM9개, 실제 등록7회·URL거절8개·질문10개 통과. 기존5파일을 유지하고 자료8개·모델digest2개 스냅샷 확인. 사용자 브라우저 등록·질문·원문 확인도 완료했다. [최신 보고서](docs/multiple_pages_verification_20261129.md).

최신 추가 검증: 공식 문서 순차 재등록2/2, 잘못된 HTTP 요청17/17, 실제 모델 자료 범위8/8, 사용자 자료 전환·출처 초기화·원문 변경 확인. [검증 기록](docs/registration_scope_verification_20261129.md).


- 사용자 Windows: Python 3.12.10 / Ollama 0.40.18. 현재 서버는 추가 pip 설치가 필요 없다.
- LLM `qwen3:4b-instruct-2507-q4_K_M`, 임베딩 `qwen3-embedding:0.6b` 1024차원.
- 가상 도서관 2개: 실제 로컬 모델 질문 8/8, 웹의 자료 선택·근거·출처·원문·근거 부족 표시 확인.
- Python 3.12 공식 문서: list 메서드 11개와 스택·큐·if·for·range 설명 문단 등록을 지원한다. 코드 예제는 설명 문단 발췌에서 제외한다. 원문 위치는 정규화된 발췌 본문을 기준으로 한다.
- 이관 도구는 확인된 가상 자료 2개와 공식 문서 발췌 6개를 이전한다. 기존 커밋 7eefe32의 업로드와 새 PC clone·자료 3개 복원은 과거 기록이며, 최신 작업은 아직 commit/push 전이다. 새 PC 실행은 docs/NEW_PC_SETUP.md를 따른다.

## 원래 노트북 실행 (CMD)

```bat
cd /d "%USERPROFILE%\Projects\custom_ai_term_20261129"
".venv\Scripts\python.exe" main.py
```

새 PC의 프로젝트는 C:/workspace/AI_chatbot이다. 해당 폴더에서 같은 가상환경 명령으로 실행한다. 모델 서버 시작 경로는 [새 PC 실행 안내](docs/NEW_PC_SETUP.md)를 따른다.

http://127.0.0.1:8000 에 접속한다. Ollama도 실행 중이어야 한다.
새 PC에서는 먼저 setup_windows.cmd와 docs/PORTABILITY.md를 따른다. 모델은 각 PC에 따로 설치한다.

## 구조

- main.py / static/: 로컬 웹 서버와 자료 선택·질문 화면.
- knowledge_store.py / document_registry.py: 분할·임베딩·저장·검색·문서 ID 조회.
- rag.py: LLM 구간 ID 선택, 프로그램 원문 인용·출처 조립 및 검증.
- python_methods_parser.py / scripts/ingest_python_methods.py: 고정 공식 Python 문서 CLI 수집.
- official_sources.py: 지원 URL 검증·설명 구간 추출·문장 경계 우선 분할·등록.
- scripts/project_handoff.py / handoff/: 이전용 자료 스냅샷·해시 검증·충돌 보존 복원.
- docs/: 근거 기록·보고서·발표 초안·인계 안내.

## 한계와 검증 원칙

질문과 답변을 앱 파일·DB에 저장하지 않는다. 원문·벡터는 저장하며 확인된 자료의 이전 스냅샷은 Git에 포함할 파일로 관리한다.
현재는 지원 목록에 있는 공식 문서 URL을 웹에서 입력할 수 있다. 일반 URL 수집·인증·삭제·외부 공개·다중 사용자 운영은 아직 완료하지 않았다.
답변은 원문 인용 방식으로 영어 문서는 영어로 표시될 수 있다. 구간 ID 검증이 질문과 인용의 의미적 관련성을 완전히 보장하지는 않는다.
검사 통과는 해당 사례에 한정하며 코드 단위 검사·실제 모델 검사·웹 확인을 구분한다.
코드·문서·PDF는 ChatGPT가 작성·수정을 지원했고, 사용자가 Windows 실행·출력 제공·웹 확인·자료 분야 선택을 수행했다.
