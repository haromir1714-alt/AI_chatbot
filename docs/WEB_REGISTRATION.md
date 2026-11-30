# 웹에서 공식 문서 등록하기

최신 URL 입력·지원 범위·검사 안내는 docs/URL_REGISTRATION.md를 따른다.
아래는 이전 고정 버튼 API의 동작과 검증 기록이다. 기존 API는 호환 목적으로 유지하며 현재 웹 화면은 URL 입력 방식이다.

## 사용 순서

1. Ollama와 웹 서버를 실행한다. 새 PC의 경로는 docs/NEW_PC_SETUP.md를 따른다.
2. http://127.0.0.1:8000 에서 Ctrl+F5로 새로고침한다.
3. ‘Python 공식 문서 등록’을 누른다.
4. 처음 등록한 경우 자료를 저장하고 자동 선택한다. 같은 출처·본문이면 기존 문서를 재사용하고 선택한다.
5. ‘list.append(x)는 무엇을 하나요?’를 질문해 원문과 출처를 확인한다.

자료가 하나도 없어도 등록 버튼을 사용할 수 있다. 질문·자료 선택은 등록을 마친 뒤 사용할 수 있다.
같은 브라우저에서는 등록·질문 중 관련 입력을 잠근다. 다른 브라우저에서 동시에 요청하면 서버가 409로 안내한다.
등록 후 자료 목록 갱신이 실패하면 등록 자체의 성공과 목록 실패를 구분해 표시한다. 페이지를 새로고침해 목록을 다시 확인한다.

## API와 서버 동작

- POST /api/documents/import-python, Content-Type: application/json, 본문 {}.
- 새 등록은 HTTP 201 / status=registered, 재사용은 HTTP 200 / status=reused.
- document에는 id, title, source, chunk_count만 반환한다. 파일 경로·원문 벡터를 반환하지 않는다.
- 임의의 URL·추가 본문 필드·쿼리 인자는 422로 거절한다. GET은 등록을 실행하지 않는다.
- Host·Origin·요청 형식·크기를 검사하고, 등록과 질문은 같은 작업 잠금을 사용한다.
- 수집기는 기존 고정 HTTPS 대상·공개 IPv4 검증·IP 고정·TLS·robots·크기 제한·리다이렉트 거절 정책을 사용한다.
- 연결 실패·시간 초과·문서 형식 오류는 사용자용 메시지로 안내한다. 내부 예외 내용과 로컬 경로는 API에 노출하지 않는다.
- 이 잠금은 웹 서버 한 프로세스 안에서 적용된다. 여러 서버 프로세스의 동시 등록까지 보장하지 않는다.

## 실행 환경 주의

현재 에이전트 작업 환경은 공식 사이트의 직접 소켓 연결이 WinError 10013으로 막힌다.
실제 등록 확인은 일반 CMD에서 실행한 웹 서버를 사용한다. TLS·공개 IP 검사를 완화하지 않는다.
서버 코드를 수정했을 때는 실행 중인 웹 서버를 Ctrl+C로 종료한 뒤 다시 실행한다. Ollama 창은 유지한다.

## 검사

```bat
cd /d C:\workspace\AI_chatbot
".venv\Scripts\python.exe" -m unittest tests.test_web_ingestion tests.test_web_rag tests.test_request_validation tests.test_connection -v
node --test tests\test_web_controls.cjs
".venv\Scripts\python.exe" -u scripts\check_web_ingestion.py
```

Python 단위 검사는 다운로드·임베딩을 모의하며 새 등록·재사용·오류 복구·작업 충돌을 확인한다.
Node 검사는 브라우저를 모의한 상태 전환 검사이며 실제 브라우저 화면 검증과 구분한다.
check_web_ingestion.py는 복원된 기존 Python 자료를 대상으로 실제 API 재등록 2회·잘못된 요청 6개·등록 후 질문을 확인한다.
새 문서의 HTTP 201 경로는 별도 빈 저장소를 사용하는 단위 검사에서 확인하며, 이 실제 재사용 검사를 신규 등록의 실제 검증으로 설명하지 않는다.
