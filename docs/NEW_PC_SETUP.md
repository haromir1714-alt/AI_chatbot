# 새 PC 실행 안내 (2026-11-29)

현재 프로젝트: `C:\workspace\AI_chatbot`, 복원 기준 커밋: `7eefe32`.
원래 노트북의 프로젝트와 다른 PC이며 GPU는 RTX 3060 Ti 8GB다.

## 설치 상태

- Python 3.12.10: `C:\workspace\AI_chatbot_tools\python312\python.exe`
- 프로젝트 가상환경: `C:\workspace\AI_chatbot\.venv`
- Ollama 0.40.18: `C:\workspace\AI_chatbot_tools\ollama\ollama.exe`
- Ollama 모델: `C:\workspace\AI_chatbot_models`
- Python은 프로젝트용 실행 파일 경로로 사용한다. 전역 `py -3.12` 등록이나 PATH 변경은 하지 않았다.
- 저장 자료 3개를 복원했다. 모델 2개의 digest가 이전 PC manifest와 일치했다.
- Python·Ollama 실행 파일 및 모델 가중치는 Git에 올리지 않는다.

## 다음에 서버를 시작할 때 (CMD)

첫 번째 CMD에서 Ollama가 아직 실행 중이지 않을 때만 실행하고 창을 유지한다.

```bat
set "OLLAMA_MODELS=C:\workspace\AI_chatbot_models"
set "OLLAMA_HOST=127.0.0.1:11434"
"C:\workspace\AI_chatbot_tools\ollama\ollama.exe" serve
```

두 번째 CMD에서 웹 서버를 실행한다.

```bat
cd /d C:\workspace\AI_chatbot
".venv\Scripts\python.exe" main.py
```

http://127.0.0.1:8000 에 접속한다. 이미 서버가 실행 중이면 같은 포트로 중복 실행하지 않는다.
실행을 마칠 때 각 서버 창에서 Ctrl+C로 종료한다.
최초 Ollama는 사용자가 개인 폴더 생성 권한으로 직접 실행했다. 이번 범위 검사에서는 위 고정 경로의 Ollama로 재시작해 동작을 확인했다.

## 공식 문서 질문을 다시 검증할 때

```bat
cd /d C:\workspace\AI_chatbot
".venv\Scripts\python.exe" scripts\project_handoff.py models
".venv\Scripts\python.exe" -u scripts\check_python_rag.py
```

기대 결과: MODEL_CHECK_OK, PYTHON_RAG_CASES_PASSED=3/3, PYTHON_RAG_CHECK_OK, READ_ONLY_STORE_OK.
질문 검증 전용 스크립트는 기존 저장 파일을 읽고 세 질문만 임베딩·검색·검증한다. URL 재수집이나 저장 자료 재생성을 하지 않는다.
이번 실제 결과는 docs/official_python_verification_20261129.md와 같은 이름의 PDF에 정리했다.

## Git 상태

다운로드한 원격 기준은 7eefe32다. 이번에 추가한 검증 스크립트·보고서·인계 수정은 작업 파일에 있으며 아직 commit/push하지 않았다.
다음에 “일단 끝내자”라고 하면 최종 상태를 갱신하고 변경 목록 검토 후 저장한다.
새로운 PC의 설치 경로는 해당 PC에만 적용된다. 다른 환경에서는 docs/PORTABILITY.md를 따른다.


## 반복 등록·입력·자료 범위 검사

두 서버가 실행 중일 때 `".venv\Scripts\python.exe" -u scripts\check_registration_and_scope.py --api-only`로 입력 17개·범위 8사례를 확인한다.
공식 사이트 직접 연결이 가능한 CMD에서는 --api-only 없이 순차 재등록 2회도 함께 검사할 수 있다.
모델 응답 검사 전에 Ollama 실행 여부를 확인한다. 503은 서버·모델 연결 문제이며 의미 판단 실패로 집계하지 않는다.
최신 결과는 docs/registration_scope_verification_20261129.md를 참고한다.


## 웹 등록 기능 추가 후

최신 main.py를 일반 CMD에서 다시 실행하고 Ctrl+F5로 화면을 갱신한다. 최신 URL 입력 사용 순서는 docs/URL_REGISTRATION.md를 따른다. 이전 고정 버튼의 등록·자동 선택·재사용·등록 후 질문·원문은 사용자 화면에서 확인했다. URL 입력 방식의 검증은 별도 최신 보고서를 따른다.

현재는 자료구조·제어 흐름 두 페이지의 여섯 설명 구간을 지원하며 문서8개를 스냅샷으로 관리한다. 최신 보고서는 docs/multiple_pages_verification_20261129.md/PDF다. 문서8개와 range 검색구간9개는 별개 수치다.

11/30: 등록 자료 목록을 제목·출처로 검색하고 카드에서 선택할 수 있다. docs/DOCUMENT_CATALOG.md를 참고한다. 최신 보고서는 docs/document_catalog_verification_20261130.md/PDF다. 재개하면서 웹·Ollama를 도구 세션으로 실행했다. 같은 포트로 중복 실행하기 전에 기존 서버 상태를 확인한다.

11/30 후속: ‘등록할 공식 자료 고르기’에서 서버의 지원6가지 항목을 선택해 URL을 자동 입력한다. 새 메뉴와 자료 찾기의 사용자 화면 확인을 마쳤다. 최신 보고서는 docs/source_picker_verification_20261130.md/PDF다. 기존 서버에서 Ctrl+F5로 새 화면을 불러올 수 있다.


## 2026-11-30 중간 저장 이후

dabe4bf의 GitHub 업로드는 사용자 push 출력으로 확인했다. 최신 상태는 docs/HANDOFF.md를 우선한다. 이후 자료 관리·보존 모듈 변경은 아직 로컬 작업이며 다음 등록 전 웹 서버를 재시작한다. 읽기 점검은 docs/DOCUMENT_MANAGEMENT.md를 따른다.


## 허용 도메인 기능 추가 후

사용자가 CustomAI/0.6.0 서버를 재시작했다. ko.javascript.info/intro 실제 등록·재사용·질문·사용자 웹 확인을 완료했다. 현재9문서·스냅샷v2·모델digest2개다. 다른 환경으로 옮길 때 allowed_domains.json과 새 수집 모듈을 함께 받는다. 자세한 안내는 docs/DOMAIN_PAGES.md와 최신 docs/HANDOFF.md를 따른다. 이번 변경은 아직 로컬 작업이다.
