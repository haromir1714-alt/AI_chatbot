# 커스텀 AI — 로컬 문서 RAG

Windows에서 Ollama와 Python 기본 모듈 서버로 실행하는 개발 중 프로젝트다. 문서를 분할·임베딩해 저장하고, 웹에서 선택한 자료의 원문 근거와 출처를 확인하며 질문한다. 모델 가중치 재학습은 하지 않는다.

## 바로 이어서 작업하기

1. [현재 상태](docs/HANDOFF.md)와 [종료 전 체크포인트](docs/SESSION_CHECKPOINT.md)를 읽는다.
2. 다른 PC라면 [GitHub 다운로드·복원 절차](docs/PORTABILITY.md)를 따른다.
3. 새 대화에서는 [인계 프롬프트](docs/RESUME_PROMPT.md)를 사용한다.

저장소: https://github.com/haromir1714-alt/AI_chatbot

## 현재 확인한 범위

최신11/30: 사용자가 지정한 ko.javascript.info의 HTTPS 페이지를 한 개씩 수집해 RAG에 연결했다. allowed_domains.json의 정확한 호스트만 허용하며 내부 링크는 순회하지 않는다. 실제 intro 등록201·재사용200(같은ID)·모델질문2개·비허용입력8개 통과. 전체Python163개(추가18)·모의DOM57개(추가6) 통과. 사용자도 재사용·자동 선택·한글 답변·출처·원문 강조·저장 정보·근거 부족·전체9문서를 모두 정상 확인했다. 기존8파일 해시는 동일하며 현재9자료 스냅샷과 모델digest2개·실제9자료 복원을 확인했다. 최신 안내 docs/DOMAIN_PAGES.md, 보고서 docs/domain_page_verification_20261130.md/PDF, 발표v0.22. 이번 코드·9자료 스냅샷은 아직 로컬 작업이다. 아래는 이전 단계 기록이다.

최신11/30: 원문 보기에 저장된 수집 시각·발췌 범위·원문 위치 기준을 표시한다. 시각은 명시적 시간대를 확인해 한국 시간으로 변환하고, 기록이 없는 가상 자료에는 기록 없음을 안내한다. 관련Python23개·모의DOM51개(추가10개 포함) 통과. 실제8문서 응답 재생은 시각 있음6개·없음2개 통과, 기존 ID 화면 재생8문서도 통과했다. 파일8개와 스냅샷 해시 동일. 이번 검사 스크립트는 모델·등록을 요청하지 않았다. 사용법 docs/DOCUMENT_METADATA.md. 보고서 docs/document_metadata_verification_20261130.md/PDF, 발표v0.21. 사용자가 저장 정보와 근거 강조의 동시 표시까지 정상 확인했다. 아래는 이전 단계 기록이다.

최신11/30: 동일 제목의 저장 자료를 구분하도록 카드·선택 목록·질문 대상·출처에 자료ID를 표시하고 ID 검색을 추가했다. 짧은ID가 겹치면 길이를 늘리며 전체 목록 기준으로 유지한다. 같은 출처의 저장 자료 수를 표시하되 시간순 버전 번호로 해석하지 않는다. 관련Python23개·모의DOM41개(추가8개 포함) 통과. 실제 목록·원문8개와 정적파일3개 일치, 실제 응답 DOM 재생8문서 통과. 기존8파일 해시 동일. 실제 모델·외부 등록 요청은 이번 검사에서 하지 않았다. 사용 안내 docs/DOCUMENT_IDENTITY.md. 최신 보고서 docs/document_identity_verification_20261130.md/PDF, 발표v0.20. 사용자가 실제 화면의 ID 검색·표시·출처 ID·원문 강조·결과0개 선택 유지를 모두 정상 확인했다. 아래는 이전 단계 기록이다.

최신11/30: 자료 관리 정책과 등록 실패 보존을 보완했다. 동일 출처·본문은 재사용하고 변경된 본문은 새 ID로 보존한다. 저장 직전 충돌 파일을 덮어쓰지 않으며 실패 시 자신이 만든 빈 폴더만 정리한다. 읽기 전용 scripts/check_saved_documents.py를 추가했다. 전체 Python145개(추가11개 포함)·모의DOM33개 통과. 실제8문서 점검·HTTP 원문 대조와 검사 전후·스냅샷 해시 일치 확인. 최초 보존 검사 후 사용자 서버 재시작 완료를 확인했고, 실제 공식 URL 재등록1회(같은ID 재사용)·append 모델질문1개·인용 위치 대조를 추가 통과했다. 문서8개 해시는 동일하다. 정책: docs/DOCUMENT_MANAGEMENT.md. 최신 보고서: docs/document_preservation_verification_20261130.md/PDF, 발표v0.19. 중간 저장 dabe4bf 업로드 완료 후의 이번 변경은 로컬 작업이다. 아래는 이전 단계 기록이다.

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
- domain_network.py / domain_ingestion.py / allowed_domains.json: 허용 도메인의 HTTPS 한 페이지 수집·본문 발췌·등록.
- official_sources.py: 지원 URL 검증·설명 구간 추출·문장 경계 우선 분할·등록.
- scripts/project_handoff.py / handoff/: 이전용 자료 스냅샷·해시 검증·충돌 보존 복원.
- docs/: 근거 기록·보고서·발표 초안·인계 안내.

## 한계와 검증 원칙

질문과 답변을 앱 파일·DB에 저장하지 않는다. 원문·벡터는 저장하며 확인된 자료의 이전 스냅샷은 Git에 포함할 파일로 관리한다.
현재는 지원 목록에 있는 공식 문서 URL을 웹에서 입력할 수 있다. 일반 URL 수집·인증·삭제·외부 공개·다중 사용자 운영은 아직 완료하지 않았다.
답변은 원문 인용 방식으로 영어 문서는 영어로 표시될 수 있다. 구간 ID 검증이 질문과 인용의 의미적 관련성을 완전히 보장하지는 않는다.
검사 통과는 해당 사례에 한정하며 코드 단위 검사·실제 모델 검사·웹 확인을 구분한다.
코드·문서·PDF는 ChatGPT가 작성·수정을 지원했고, 사용자가 Windows 실행·출력 제공·웹 확인·자료 분야 선택을 수행했다.


### 2026-11-30 재시작 후 확인

사용자가 웹 서버 재시작 완료를 알렸다. 실제 공식 list 메서드 URL 재등록은 HTTP200/reused·기존ID 유지, 실제 append 질문은 grounded·인용·출처·원문 위치 일치로 통과했다. 문서8개 파일 해시와 복원 스냅샷이 유지됐고 모델2개 digest도 일치했다. 새 파일 저장 실패 주입 검사와 실제 재사용 검사를 구분한다. 기록: data/verification_runs/post_restart_preservation_20261130_205352_145329.json. 이번 변경은 아직 commit/push 전이다.
