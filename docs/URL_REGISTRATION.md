# 웹에서 공식 문서 URL 등록하기

Python 3.12 자료구조·제어 흐름 두 페이지의 아래 여섯 주소를 지원한다. 목록 밖의 사이트·버전·페이지·구간은 아직 지원하지 않는다.

| 자료 | 지원 URL |
| --- | --- |
| 리스트 메서드 11개 | https://docs.python.org/3.12/tutorial/datastructures.html#more-on-lists |
| 리스트를 스택으로 사용 | https://docs.python.org/3.12/tutorial/datastructures.html#using-lists-as-stacks |
| 리스트를 큐로 사용 | https://docs.python.org/3.12/tutorial/datastructures.html#using-lists-as-queues |
| if문 | https://docs.python.org/3.12/tutorial/controlflow.html#if-statements |
| for문 | https://docs.python.org/3.12/tutorial/controlflow.html#for-statements |
| range() | https://docs.python.org/3.12/tutorial/controlflow.html#the-range-function |

## 사용 순서

1. Ollama와 웹 서버를 실행한다. 새 PC 경로는 docs/NEW_PC_SETUP.md를 따른다.
2. http://127.0.0.1:8000 에서 Ctrl+F5로 새로고침한다.
3. ‘등록할 공식 자료 고르기’에서 항목을 고르면 URL이 자동 입력된다. 직접 URL을 입력할 수도 있다.
4. ‘공식 문서 URL 등록’을 누른다. 성공하면 목록을 갱신하고 해당 자료를 자동 선택한다.
5. 같은 주소를 다시 등록하면 출처와 추출 본문 해시를 비교한다. 같으면 기존 ID·벡터를 재사용한다. 본문이 달라지면 기존 자료를 보존하고 새 자료로 저장한다.
6. 질문하고 원문·출처를 대조한다. 영어 원문을 인용하며 번역·자유 요약은 제공하지 않는다.

공식 자료 메뉴는 서버의 지원 목록을 읽어 구성한다. 자료를 고르는 것만으로는 등록되거나 질문 대상이 바뀌지 않는다. 지원 목록 조회에 실패하면 직접 URL을 입력하거나 ‘지원 목록 다시 불러오기’를 누른다. 질문·등록 중에는 메뉴와 재시도도 잠근다.
지원 공식 발췌6가지와 저장 문서8개는 다른 수치다. 저장 문서에는 기존 가상 자료2개가 포함된다. 실제 웹 화면 확인과 등록 검사는 단계별 보고서를 따른다.

스택 질문: ‘이 문서에서 스택은 어떤 순서로 항목을 꺼낸다고 설명하나요?’
기대: last-in, first-out이 포함된 영어 원문과 출처.

큐 질문: ‘큐를 구현할 때 어떤 자료형을 사용하라고 하나요?’
기대: collections.deque가 포함된 영어 원문과 출처.

자료에 없는 질문: ‘평일 도서관은 몇 시에 열고 몇 시에 닫나요?’
기대: 근거 부족, 출처 없음. 이 질문은 Python 자료를 선택한 상태에서 한다.

스택·큐·if·for·range 자료는 해당 section의 설명 문단만 저장한다. 제목·코드 예제·탐색·스크립트는 제외한다. 리스트 자료는 기존의 11개 메서드 추출을 유지한다. 원문 보기는 HTML 전체가 아닌 정규화해 저장한 발췌 본문이다.
분할은 기존 인용 길이 제한 안에서 문장·문단 경계를 우선하고, 긴 문장은 단어 경계에서 나눈다. 선택된 인용 구간의 의미적 관련성은 별도 확인이 필요하다.

자료가 없어도 등록할 수 있다. 등록·질문 중에는 URL·자료 선택·질문 입력을 잠근다. 같은 서버의 다른 브라우저가 동시에 작업하면 409를 반환한다. 이 잠금은 웹 서버 한 프로세스 안에 한정된다.
‘저장 문서’는 전체 문서 수이고 제목 옆 ‘검색 구간’은 한 문서의 본문을 나눈 수다. 예를 들어 문서가8개일 때 range 자료는 검색 구간9개일 수 있으며, 문서9개가 저장됐다는 뜻이 아니다.

## API와 정책

- GET /api/supported-sources: 지원 URL과 제목 목록.
- POST /api/documents/import-url: JSON 객체의 url 필드 하나만 허용한다.
- 새 등록 HTTP 201 / registered, 재사용 HTTP 200 / reused.
- 반환 document 필드: id, title, source, chunk_count. 벡터·로컬 경로는 반환하지 않는다.
- 기존 POST /api/documents/import-python과 빈 객체 요청은 호환 목적으로 유지한다.
- 지원하지 않는 URL·자격증명·포트·쿼리·인코딩한 우회 경로·추가 필드·API 쿼리는 다운로드 전에 422로 거절한다.
- Host·Origin·요청 형식·크기를 검사한다. 연결·형식 오류를 사용자용 메시지로 안내하고 잠금을 해제한다.
- 네트워크는 허용된 두 HTTPS 페이지에만 연결한다. 공개 IPv4 검증·IP 고정·TLS 인증서·robots·1MiB 제한·45초 네트워크 대기 제한·리다이렉트 거절·압축 거절을 유지한다.
- 사용자 URL을 네트워크 연결 대상으로 직접 전달하지 않는다. 지원 목록으로 경로와 fragment의 조합을 검증한 뒤 고정 경로를 선택한다. robots 정책도 선택된 페이지 URL에 대해 확인한다.
- 본문 추출과 모든 임베딩 검증을 마친 다음 새 경로에 저장한다. 기존 파일을 덮어쓰지 않는다.
- 일반 URL 수집·관리자 인증·삭제·외부 공개·여러 서버 프로세스 동기화는 아직 지원하지 않는다.

## 실행과 검사

서버 코드 변경 뒤에는 기존 웹 서버 CMD에서 Ctrl+C 후 다시 실행한다. Ollama는 그대로 둔다.

```bat
cd /d C:\workspace\AI_chatbot
".venv\Scripts\python.exe" main.py
```

새 CMD에서 검사한다.

```bat
cd /d C:\workspace\AI_chatbot
".venv\Scripts\python.exe" -m unittest tests.test_official_sources tests.test_web_ingestion tests.test_web_rag tests.test_request_validation tests.test_connection -v
node --test tests\test_web_controls.cjs
".venv\Scripts\python.exe" -u scripts\check_url_ingestion.py
".venv\Scripts\python.exe" -u scripts\check_multiple_pages.py
```

단위 검사는 다운로드·임베딩 또는 서버 제공자를 모의한다. Node 검사는 DOM 모의 상태 전환이며 실제 브라우저 검증과 구분한다.
check_url_ingestion.py는 실제 서버를 통해 세 자료를 등록하고 재사용하며, 질문·출처·원문 위치·기존 파일 보존을 확인한다. 새 스택·큐 자료가 없다면 각각 한 개를 실제 저장한다. 결과 JSON은 data/verification_runs에 보관한다.
check_multiple_pages.py는 기존 자료를 유지하며 if·for·range를 등록·재사용하고 두 페이지 사이의 출처·질문 범위를 확인한다. 새 자료가 없다면 세 발췌 자료를 저장한다. 검증 결과는 해당 단계 보고서를 따른다.

제어 흐름 질문 예: ‘elif는 무엇의 줄임말인가요?’, ‘Python의 for문은 시퀀스 항목을 어떤 순서로 순회하나요?’, ‘range()가 생성하는 수열에 끝 값도 포함되나요?’
선택한 자료의 설명 원문·출처를 확인한다. if 자료에서 큐 구현법을 묻거나 큐 자료에서 elif를 물으면 근거 부족·출처 없음이 기대 결과다.

현재 에이전트 작업 환경의 직접 공식 사이트 소켓은 WinError 10013으로 막힐 수 있다. 실제 수집은 일반 CMD에서 실행한 웹 서버를 통해 확인한다. TLS·IP 정책을 완화하지 않는다.
