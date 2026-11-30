# 허용 도메인의 한 페이지를 RAG 자료로 등록하기

현재 허용 도메인은 ko.javascript.info다. 서버의 allowed_domains.json 설정과 정확히 일치하는 호스트의 HTTPS URL만 수집한다. 기존 Python 공식 문서 여섯 주소 등록 기능은 별도로 유지한다.

## 사용 순서

1. 새 Python 코드로 웹 서버를 재시작하고 Ctrl+F5로 화면을 갱신한다.
2. ‘허용 도메인의 페이지 추가’에서 허용 도메인 안내를 확인한다.
3. https://ko.javascript.info/intro 같은 강의 페이지를 입력하고 ‘이 페이지를 자료로 등록’을 누른다.
4. 등록 또는 재사용 후 선택된 자료에서 질문하고 출처·원문·저장 정보를 확인한다.

첫 화면 https://ko.javascript.info/ 는 목차이므로 개별 강의 페이지를 입력하도록 안내한다. 첫 화면의 링크를 순회하거나 도메인 전체를 자동 수집하지 않는다. 등록한 한 페이지를 선택해 질문한다. 서로 다른 페이지를 합쳐 답하는 도메인 전체 검색은 추가하지 않았다.

RAG 방식으로 설명을 발췌·분할하고 기존 임베딩 모델로 저장한다. LLM 가중치를 재훈련하지 않는다. 새 URL의 첫 등록은 시간이 걸릴 수 있다. 같은 출처와 정규화 본문은 같은 ID·벡터를 재사용하며, 변경된 본문은 새 ID로 보존한다.

## 수집 범위

정적 HTML의 article·main·본문 영역을 우선순위로 선택한다. 스크립트·스타일·탐색·폼·댓글·코드 블록 등을 제외하고 텍스트를 발췌한다. 인라인 코드 용어는 텍스트로 남을 수 있다. 원문 위치는 정리한 발췌 본문 기준이다. 동적 렌더링·로그인 페이지·PDF·이미지·코드 실행은 지원하지 않는다. 사이트별 실제 추출 결과는 확인이 필요하다.

본문80~20000자, HTML1MiB, 검색 구간128개 이하로 제한한다. 본문이 없거나 여러 주요 본문이 충돌하면 등록하지 않는다. 네트워크 단계는 최대45초이며 시간 초과 후 네트워크 작업이 늦게 끝나도 문서를 쓰는 작업은 수행하지 않는다.

정확한 호스트를 허용하며 하위 도메인도 자동 허용하지 않는다. 일반 영문 경로의 HTTPS URL만 받으며 사용자 정보·포트·쿼리·#구간·퍼센트 인코딩은 현재 지원하지 않는다. DNS의 공개 주소를 검사하고 연결 IP를 고정하며 TLS 인증서의 호스트 검증을 유지한다. 리다이렉트는 따라가지 않는다.

robots.txt가200이면 규칙과 제공된 요청 간격을 확인한다.404·410은 규칙 파일 부재로 처리하고 그 외 실패·거절·리다이렉트는 수집을 중단한다. robots 전체 표준의 모든 동작을 구현한 것은 아니다. 요청 간격은 최소1초이며 요구 간격이10초를 초과하면 현재 제한 안에서 수집하지 않는다.

## 도메인 설정

allowed_domains.json에 정확한 호스트를 최대20개까지 지정할 수 있다. 현재 실제 수집 확인 대상은 ko.javascript.info뿐이다. 다른 사이트를 추가하면 본문 추출·robots·문서 크기를 별도로 확인한다. 설정 변경 후 서버를 재시작한다. 웹 화면에서 도메인을 임의 추가하는 관리 기능은 아직 없다.

## 검사·이전

```bat
".venv\Scripts\python.exe" -u scripts\check_domain_page.py
".venv\Scripts\python.exe" scripts\check_saved_documents.py
".venv\Scripts\python.exe" scripts\project_handoff.py snapshot
".venv\Scripts\python.exe" scripts\project_handoff.py check
```

첫 명령은 실제 거절 입력·페이지 등록2회·모델 질문2개와 실제 응답 화면 재생을 수행한다. 웹 서버와 Ollama가 필요하다. 등록 전후 기존 파일 해시를 대조한다. CLI 등록은 scripts/ingest_domain_page.py, 등록 없는 HTML 확인은 --probe-only 옵션이다.

스냅샷은 기존 여덟 자료 외에 현재 허용한 도메인의 수집 표식이 있는 문서를 포함한다. 도메인 자료가 있으면 manifest 버전2를 사용하며 기존 버전1의3개·5개·8개 자료 복원도 유지한다. 임의의 다른 로컬 자료를 자동 포함하지 않는다. 복원은 네트워크 수집 없이 저장한 원문·ID·벡터를 유지한다. 소스 코드와 allowed_domains.json도 함께 이전해야 한다.

참고: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html, https://www.rfc-editor.org/rfc/rfc9309.html, https://docs.python.org/3.12/library/urllib.robotparser.html. 이 구현의 검사 결과와 표준 권고는 구분한다.
