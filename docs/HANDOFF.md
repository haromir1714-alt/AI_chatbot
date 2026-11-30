# AI_chatbot 작업 인계

최신 기준: 2026-11-30 (한국 시간). 아래 상태를 기준으로 이어서 진행한다. 상세 과거 기록은 docs/ai_log.md와 단계별 검증 보고서에 보존한다.

## 현재 프로젝트·실행 환경

- 저장소: https://github.com/haromir1714-alt/AI_chatbot. 직전 중간 저장 dabe4bf의 원격 업로드를 사용자 push 출력으로 확인했다. 이 문서를 포함한 최신 체크포인트 ID는 git log -1 --oneline에서 확인한다.
- 현재 PC 프로젝트: C:/workspace/AI_chatbot. Python 3.12.10 / Ollama 0.40.18 / RTX3060Ti 8192MiB.
- Python: C:/workspace/AI_chatbot_tools/python312/python.exe. 프로젝트 .venv는 이 실행 파일을 사용한다.
- Ollama: C:/workspace/AI_chatbot_tools/ollama/ollama.exe. 모델 경로: C:/workspace/AI_chatbot_models.
- 모델: qwen3:4b-instruct-2507-q4_K_M, qwen3-embedding:0.6b(1024차원). 모델2개 전체 digest가 handoff/manifest.json과 일치함을 확인했다.
- 새 PC 실행 명령은 docs/NEW_PC_SETUP.md, 최신 URL 등록 사용법은 docs/URL_REGISTRATION.md를 따른다. 사용자는 CMD 명령을 선호한다.
- 원래 노트북 프로젝트는 C:/Users/MIN/Projects/custom_ai_term_20261129였고 RTX5070Laptop 8151MiB였다. 새 PC와 구분한다.

## 현재 구현과 확인된 범위

- 최신11/30: 사용자가 지정한 ko.javascript.info의 HTTPS 페이지를 한 개씩 수집해 RAG에 연결했다. allowed_domains.json의 정확한 호스트만 허용하며 내부 링크는 순회하지 않는다. 실제 intro 등록201·재사용200(같은ID)·모델질문2개·비허용입력8개 통과. 전체Python163개(추가18)·모의DOM57개(추가6) 통과. 사용자도 재사용·자동 선택·한글 답변·출처·원문 강조·저장 정보·근거 부족·전체9문서를 모두 정상 확인했다. 기존8파일 해시는 동일하며 현재9자료 스냅샷과 모델digest2개·실제9자료 복원을 확인했다.
- 새 자료 자바스크립트란?: ID0daf8c3575ea439eb24678afa36d5184, 본문4572자·25구간. 수집 도메인은1개이며 사이트 전체 수집·여러 페이지 통합 질문은 추가하지 않았다. 사용법 docs/DOMAIN_PAGES.md, 결과 docs/domain_page_verification_20261130.md/PDF, 발표v0.22. 기록 data/verification_runs/domain_page_20261130_213701_780469.json. 아래는 이전 단계 기록이다.

- 최신11/30: 원문 보기에 저장된 수집 시각·발췌 범위·원문 위치 기준을 표시한다. 시각은 명시적 시간대를 확인해 한국 시간으로 변환하고, 기록이 없는 가상 자료에는 기록 없음을 안내한다. 관련Python23개·모의DOM51개(추가10개 포함) 통과. 실제8문서 응답 재생은 시각 있음6개·없음2개 통과, 기존 ID 화면 재생8문서도 통과했다. 파일8개와 스냅샷 해시 동일. 이번 검사 스크립트는 모델·등록을 요청하지 않았다.
- 사용자가 새 정보 화면의 시각·범위·기록 없음·자료 전환·근거 강조 동시 표시를 모두 정상 확인했다. 사용법 docs/DOCUMENT_METADATA.md, 보고서 docs/document_metadata_verification_20261130.md/PDF, 발표v0.21. 기록 data/verification_runs/document_metadata_20261130_211139_258807.json. 수집 시각은 사이트 수정 시각이나 최신 여부가 아니다. 아래는 이전 단계 기록이다.

- 최신11/30: 동일 제목의 저장 자료를 구분하도록 카드·선택 목록·질문 대상·출처에 자료ID를 표시하고 ID 검색을 추가했다. 짧은ID가 겹치면 길이를 늘리며 전체 목록 기준으로 유지한다. 같은 출처의 저장 자료 수를 표시하되 시간순 버전 번호로 해석하지 않는다. 관련Python23개·모의DOM41개(추가8개 포함) 통과. 실제 목록·원문8개와 정적파일3개 일치, 실제 응답 DOM 재생8문서 통과. 기존8파일 해시 동일. 실제 모델·외부 등록 요청은 이번 검사에서 하지 않았다.
- 사용자가 새 ID 화면의 검색·선택·출처 ID·원문 강조·결과0개 선택 유지를 정상 확인했다. 사용 안내 docs/DOCUMENT_IDENTITY.md, 최신 보고서 docs/document_identity_verification_20261130.md/PDF, 발표v0.20. 결과 data/verification_runs/document_identity_20261130_210210_159544.json. 동일 제목·ID 충돌은 모의 검사이며 현재8문서는 각각 다른 제목이다. 아래는 이전 단계 기록이다.

- 최신11/30: 자료 관리 정책과 등록 실패 보존을 보완했다. 동일 출처·본문은 재사용하고 변경된 본문은 새 ID로 보존한다. 저장 직전 충돌 파일을 덮어쓰지 않으며 실패 시 자신이 만든 빈 폴더만 정리한다. 읽기 전용 scripts/check_saved_documents.py를 추가했다. 전체 Python145개(추가11개 포함)·모의DOM33개 통과. 실제8문서 점검·HTTP 원문 대조와 검사 전후·스냅샷 해시 일치 확인. 최초 보존 검사 후 사용자 서버 재시작 완료를 확인했고, 실제 공식 URL 재등록1회(같은ID 재사용)·append 모델질문1개·인용 위치 대조를 추가 통과했다. 문서8개 해시는 동일하다.
- 정책·CMD 안내 docs/DOCUMENT_MANAGEMENT.md, 결과 docs/document_preservation_verification_20261130.md/PDF. 실제 기록: data/verification_runs/document_preservation_20261130_204843_376003.json. 이번 변경은 dabe4bf 이후 아직 commit/push 전이다. 사용자 웹 서버 재시작 완료 및 실제 재등록·질문 확인을 마쳤다. 아래는 이전 기능 단계 기록이다.

- 최신11/30: 답변 출처의 ‘원문에서 확인’으로 저장 원문을 열고 해당 인용문을 강조·이동한다. 관련 Python35개·모의DOM33개, 실제 모델3질문·실제 응답 DOM 재생3사례(강조2·근거부족1) 통과. 문서8개 파일 해시 동일. 사용자도 영문·한글 강조·위치 이동·자료 변경 초기화·근거 부족 표시를 모두 정상 확인했다.
- 출처·문자 위치·인용문 대조, 코드 포인트 단위 처리, 문서·답변 버전 검사와 원문 조회 재시도를 구현했다. 서버 API·저장 형식은 유지했다. 사용자 안내: docs/EVIDENCE_NAVIGATION.md. 보고서용 문장: docs/report_notes_20261130.md. 아래는 이전 단계 기록이다.

- 최신11/30: 공식 자료 선택 메뉴를 서버의 지원 목록으로 구성하고 URL 자동 입력·직접 입력 동기화·목록 재시도를 추가했다. 항목 선택만으로 등록 요청이나 질문 대상 변경을 하지 않는다. 기존 저장 문서 선택과 구분한다.
- 관련Python29개·모의DOM23개 통과. 실제 지원 목록6개·비지원 요청2개 거절·정적 파일3개·문서8개 보존 확인. 결과: data/verification_runs/source_picker_20261130_201243_847073.json. 새 메뉴의 등록 성공 경로는 모의 검사이며 실제 외부 재수집은 수행하지 않았다.
- 사용자 통합 화면 확인 완료: 공식6개 메뉴·range URL 자동 입력, range 검색1/전체8·검색구간9, 카드 선택·원문 표시, 야간 선택 후 검색0개에서 선택 유지 모두 정상. 아래는 앞선 자료 찾기 단계 기록이다.
- 11/30 자료 찾기: 등록 문서를 제목·출처로 검색하고 카드에서 선택한다. 검색 결과0개여도 선택·답변은 유지하며 다른 문서를 고르면 이전 답변·출처·원문을 초기화한다. 질문 영역에 현재 문서·출처·검색 구간 수를 표시한다.
- 관련Python29개·모의DOM17개 통과. 실제 서버의 목록·원문8개·화면 파일3개 및 실제 질문2개 통과. 기존8파일 해시 유지. 결과: data/verification_runs/document_catalog_20261130_192112_118777.json. 이전 전체Python134개와 구분한다.
- 새 자료 찾기는 후속 선택 메뉴와 함께 사용자 확인을 마쳤다. 사용 안내: docs/DOCUMENT_CATALOG.md. 검색은 목록 필터이며 문서 본문 전체 검색 기능은 아니다.
- 재개 시 두 서버가 꺼져 있어 도구 세션으로 실행했다. 웹과 Ollama가127.0.0.1의8000·11434에서 응답하며 모델digest는 일치했다. 외부 URL 실제 수집은 일반CMD 서버에서 확인한다. 아래는 11/29 기록이다.
- 최신 URL 입력: Python 3.12 자료구조·제어 흐름 두 페이지의 리스트 메서드·스택·큐·if·for·range 여섯 구간을 지원한다. POST /api/documents/import-url과 GET /api/supported-sources를 제공한다.
- 두 페이지 단계: 전체Python134개·모의DOM9개 통과. 실제 URL거절8/8·등록7/7(새 등록3·재사용4)·질문10/10, 기존5파일 해시 유지. 결과: data/verification_runs/multiple_pages_20261129_212841_577185.json.
- 자료8개·모델digest2개 스냅샷 확인. 과거3개·5개 체크포인트 복원 호환 포함. 사용자는 새 페이지 등록·질문·원문을 확인했다. range 제목 옆9개는 문서 수가 아닌 검색 구간 수로 확인했고 상태 문구를 구분했다.
- download()는 기존 CLI의 자료구조 고정 진입점으로 유지한다. download_page()는 두 고정 경로만 받으며 선택한 페이지의 robots 정책을 확인한다. 아래는 이전 한 페이지 단계의 기록이다.
- 스택·큐는 설명 문단만 저장하며 코드 예제는 제외한다. 문장 경계를 우선해 분할한다. 초기 고정 길이 분할 파일은 data/verification_runs/initial_url_chunk_layout에 보존하고 재등록했다.
- Python 전체124개·모의DOM8개 통과. 실제 URL거절6/6·등록6/6(새 등록2·재사용4)·실제 질문6/6·기존 세 파일 해시 유지 확인. 최종 기록: data/verification_runs/url_ingestion_20261129_211450_566999.json.
- 자료5개·모델digest2개 스냅샷과 HANDOFF_CHECK_OK. 이관 검사9개 통과, 기존 3개 체크포인트 복원 호환도 확인했다.
- 사용자가 URL 입력 방식의 스택·큐 등록·자동 선택·질문·원문 전환, 비지원 URL 거절·자료5개 유지를 모두 정상으로 확인했다. 아래는 이전 고정 버튼 단계의 결과다.
- Python 기본 모듈 서버, 자료 선택·질문·원문 인용·출처·근거 부족 표시.
- rag.py의 SCHEMA는 insufficient, chunk_ids. SCOPE_CONTEXT_REVISION=1. LLM은 구간 ID를 고르고 프로그램이 원문을 읽는다.
- 원문 재생성 오타와 선택 문서 맥락 문제를 보완했다. 기존 가상 문서 실제8/8, 공식 문서 CLI3/3·API3/3 및 사용자 웹 확인 완료.
- 공식 문서 순차 재등록2/2, 잘못된 RAG요청17/17, 실제 모델 자료범위8/8, 사용자 화면의 이전 답변·출처 초기화·원문 전환 확인 완료.
- 이전 고정 버튼 API인 POST /api/documents/import-python은 본문 {}를 받고 호환 유지한다. 현재 웹 화면은 URL 입력 API를 사용한다.
- 새 등록은201/registered, 재사용은200/reused. 등록 후 목록 갱신·자동 선택, 질문·등록 공유 잠금, 실패 후 입력 복구를 구현했다.
- 이번 Python 검사37개와 모의 DOM검사6개 통과. 실제 API 대상변경 등6요청 거절·기존자료 재등록2/2·등록 후 실제 질문 통과.
- 사용자가 웹에서 등록·재사용·자동 선택·질문·원문 모두 정상을 확인했다. 새 문서의 HTTP201 경로는 모의 단위검사에서 확인했으며 실제 신규 웹수집 통과로 기록하지 않는다.
- 모든 실제 검사 전후 저장된 문서3개의 파일 해시가 유지됐다.

## 저장 자료

| ID | 자료 | 구간 |
| --- | --- | --- |
| 0daf8c3575ea439eb24678afa36d5184 | 자바스크립트란? (ko.javascript.info) | 25 |
| 718a42b06f7e4c0ca88c3dfdce55dcec | 가상 도서관 안내 | 5 |
| 2a801a94f2b540bd8e0895db19f53ad4 | 가상 야간 도서관 안내 | 4 |
| 3649a874f53a4fc6bd55d3ab81ec9d01 | Python 3.12 list methods | 11 |
| 37715b8a504249a192cf722961f61a3d | Python 3.12 lists as stacks | 2 |
| cc9248d0bc5742368b54f9397d0512ed | Python 3.12 lists as queues | 3 |
| 0f12dfd41fb542b4af45152dc7916285 | Python 3.12 if statements | 3 |
| 3619ad35d5e141f19c82c97bc5d6fc6c | Python 3.12 for statements | 4 |
| 3e9a3235596841a19b55f7210d44b9a8 | Python 3.12 range function | 9 |

현재 자료는 data/search_check_runs/<ID>/store.json, 이전 스냅샷은 handoff/stores와 manifest다. 기존8자료와 허용 도메인 수집 표식이 있는 자료를 이전한다. 현재 manifest버전2·9문서이며 버전1의3·5·8자료 호환을 유지한다. allowed_domains.json도 함께 이전한다.

## 바로 다음 작업

허용 도메인 한 페이지 등록·질문·화면 확인을 완료했다. 등록·실패 안내를 포함해 사용 흐름을 통합 점검하고 발표 시연을 정리한다. 현재범위는 Python 고정6구간 + ko.javascript.info의 개별 정적페이지다. 등록은 한 페이지씩이며 질문은 선택한 문서 하나에 한정한다. 다른 도메인은 설정 추가 후 추출 품질·수집 조건을 검증한다.

정확한 호스트·공개IP 고정·TLS·robots·크기·본문 제한과 기존 자료 보존을 유지한다. 다중 페이지 자동 순회·여러 자료 통합 질문·관리자 인증·삭제·외부 공개·다중 사용자 운영은 후속 범위다. 잠금은 한 서버 프로세스 안에 적용된다. 새 서버는 CustomAI/0.6.0이며 사용자가 재시작을 완료했다.

## 실행·검사와 제약

- 허용 도메인 실제 검사: scripts/check_domain_page.py. ko.javascript.info/intro 등록2회·실제질문2개·거절입력8개와 화면 재생을 수행한다. 사용자 일반CMD 서버가 실제 외부 수집을 담당한다. probe는 scripts/ingest_domain_page.py --probe-only다.
- 설정 allowed_domains.json은 정확한 호스트 목록이며 현재ko.javascript.info 하나다. 변경 시 서버를 재시작한다. 웹 화면은 GET /api/allowed-domains, POST /api/documents/import-domain-url을 사용한다.

- 저장 정보 실제 자료 검사: scripts/check_document_metadata.py. 공통 수집 도구로 목록·원문·정적 파일을 읽고 새 메타데이터 모의 DOM 재생을 수행한다. 모델·등록 요청은 없다. Node.js는 검사 전용이다.

- ID 표시 실제 자료 검사: scripts/check_document_identity.py. 목록·원문8개·정적파일 일치 후 실제 응답을 Node.js 모의 DOM에 재생한다. GET 요청과 검사 기록 작성만 수행하며 모델·등록을 요청하지 않는다.

- 저장 자료 읽기 전용 점검: scripts/check_saved_documents.py. 등록 작업 종료 후 실행한다. 실제8문서·문제0·중복0 확인. 문제를 자동 수정·삭제하지 않는다.

- 근거 이동 실제 검사: scripts/check_evidence_navigation.py. 실제 모델3질문·원문 위치·파일 해시를 대조하고 Node.js로 실제 응답 DOM 재생을 수행한다. --api-only는 재생 검사를 생략한다. 기록: data/verification_runs/evidence_navigation_20261130_203001_999953.json. 실제 브라우저 자동화와 구분한다.

- 웹 서버 코드를 바꾸면 서버를 재시작하고 브라우저에서 Ctrl+F5한다. Ollama 창은 유지한다.
- 도구 실행 환경의 공식 사이트 직접 연결은 WinError10013으로 막힌다. TLS·IP 검증을 완화하지 말고 일반 CMD에서 실행한 웹 서버로 실제 등록을 확인한다.
- Ollama 미실행503을 의미 판단 실패로 해석하지 않는다. 시작 여부·모델 digest 확인 후 검사를 실행한다.
- 브라우저 자동화 연결은 사용할 수 없었다. 모의 DOM검사와 사용자의 실제 화면 확인을 구분한다.
- API/모델 실제 재사용 검사: scripts/check_web_ingestion.py. 순차등록·범위: scripts/check_registration_and_scope.py (--api-only 지원).
- 최신 두 페이지 실제 검사: scripts/check_multiple_pages.py. 이전 URL 등록 검사 scripts/check_url_ingestion.py도 유지하며 같은 본문은 재사용한다.
- 자료 찾기 실제 서버 검사: scripts/check_document_catalog.py. --skip-model로 목록·원문·정적 화면 파일만 검사할 수 있다.
- 지원 메뉴 실제 API 검사: scripts/check_source_picker.py. 지원 목록·비지원 요청·정적 파일·저장 보존만 확인하며 실제 등록 다운로드는 하지 않는다.
- 공식 자료 읽기 전용 질문 검사: scripts/check_python_rag.py. 기존 자료는 임의로 지우거나 덮어쓰지 않는다.
- 질문·답변을 앱 파일/DB에 자동 저장하지 않는다. 명시적으로 실행한 검사 기록은 data/verification_runs에 별도로 남긴다.

## 보고서·Git 마무리

- 최신 보고서: docs/domain_page_verification_20261130.md 및 PDF. 실제 등록·질문·사용자 화면 확인·9자료 이전 결과를 반영했다.
- 발표 PDF: docs/custom_ai_presentation_fixed.pdf, 초안v0.22. 학번·이름은 입력 전이다.
- 원문 강조까지의 중간 저장 dabe4bf는 GitHub 업로드 완료다. 이후 이번 자료 관리·보존 변경은 아직 commit/push 전이다.
- 사용자가 “일단 끝내자”라고 하면 기록·보고서를 갱신하고 스냅샷·변경 목록 검토·Git commit/push 결과를 확인한 뒤 종료한다.
- 실제 사용자 기여는 선택·인증·명령 실행·화면 확인 등 확인된 범위만 기록한다. 에이전트 작성·모의 검사·실제 모델 검사를 구분한다.


## 2026-11-30 중간 저장 요청

사용자가 현재 상태의 GitHub 중간 업로드를 요청했다. 전체 Python134개·모의DOM33개를 재실행해 통과했으며 문서8개 스냅샷과 모델2개를 확인했다. 이번 검사 결과는 앞선 기능 단계의 관련 검사35개 결과와 구분한다. 업로드 대상·복원 안내는 docs/MIDPOINT_CHECKPOINT_20261130.md를 따른다. 앞선 ‘commit/push 전’ 문구는 각 단계 작성 시점의 기록이며, 실제 업로드 성공은 최종 Git 결과로 확인한다.


### 2026-11-30 재시작 후 확인

사용자가 웹 서버 재시작 완료를 알렸다. 실제 공식 list 메서드 URL 재등록은 HTTP200/reused·기존ID 유지, 실제 append 질문은 grounded·인용·출처·원문 위치 일치로 통과했다. 문서8개 파일 해시와 복원 스냅샷이 유지됐고 모델2개 digest도 일치했다. 새 파일 저장 실패 주입 검사와 실제 재사용 검사를 구분한다. 기록: data/verification_runs/post_restart_preservation_20261130_205352_145329.json. 이번 변경은 아직 commit/push 전이다.


## 2026-11-30 허용 도메인 기능 중간 업로드

사용자가 현재 상태 업로드를 요청했다. 코드·설정·검사·보고서·발표v0.22·9문서 스냅샷을 이번 체크포인트에 포함한다. 상세목록은 docs/CHECKPOINT_DOMAIN_20261130.md. 앞선 로컬 작업·commit/push 전 문구는 당시 기록이며 실제 업로드 성공은 최종push결과로 확인한다. 실행 중인 웹 서버와 Ollama는 유지한다.
