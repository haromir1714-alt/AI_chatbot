# Python 공식 문서 질문 검증 및 새 PC 이관 보고서

- 기록일: 2026-11-29 (한국 시간). 작업 단계 기록이며 달력상 3일차나 전체 개발 시간을 뜻하지 않는다.
- 기준 소스: GitHub AI_chatbot, 커밋 7eefe32.
- 실행 구분: 에이전트가 새 Windows PC에서 코드·로컬 모델·HTTP API 검사를 실행했다. 사용자는 GitHub 인증·clone, Ollama 최초 실행 및 브라우저 화면 확인을 수행했다.

## 목표

이전 PC에서 미확인 상태였던 공식 Python 문서의 세 질문을 검증하고, 저장 문서·벡터를 다른 PC에서 그대로 사용할 수 있는지 확인한다. 기존 가상 도서관 검증과 구분한다.

## 환경과 이전

- 새 프로젝트 경로: C:\workspace\AI_chatbot.
- Python 3.12.10 / Ollama 0.40.18 / NVIDIA GeForce RTX 3060 Ti, VRAM 8192 MiB / 드라이버 610.88.
- Python과 Ollama는 별도 도구 폴더에 준비했고 프로젝트 가상환경을 만들었다. 서버 실행에 추가 pip 패키지는 필요 없다.
- HANDOFF_RESTORE_OK, RESTORED: 3 TOTAL: 3. 공식 문서 11구간과 두 가상 문서의 원문·벡터·ID를 유지했다.
- MODEL_CHECK_OK: LLM과 임베딩 모델의 전체 digest가 기존 handoff/manifest.json과 일치했다.
- Python 질문 검증은 기존 원문·임베딩을 재사용하며 질문 세 개의 벡터만 생성했다. URL 다운로드나 문서 재임베딩을 하지 않았다.

## 실제 질문 결과

| 질문 | 기대·관찰 결과 | CLI | HTTP API | 사용자 웹 확인 |
| --- | --- | --- | --- | --- |
| list.append(x)는 무엇을 하나요? | 끝에 항목 추가, 원문 인용·출처 [1] | PASS | 200 / PASS | 정상 |
| list.extend(iterable)는 무엇을 하나요? | iterable의 항목 추가, 원문 인용·출처 [1] | PASS | 200 / PASS | 정상 |
| 이 문서에서 파이썬을 만든 사람은 누구라고 설명하나요? | 근거 부족, 출처 없음 | PASS | 200 / PASS | 정상 |

- PYTHON_RAG_CASES_PASSED=3/3, PYTHON_RAG_CHECK_OK.
- WEB_API_CASES_PASSED=3/3. HTTP 응답의 document_id도 선택한 공식 문서 ID와 일치했다.
- 사용자가 세 질문 모두 기대대로 표시됨을 확인했다. 브라우저 자동화 도구 연결은 실패했으므로 자동 화면 검증 통과로 기록하지 않는다.
- 검증 전후 공식 문서 저장 파일 SHA-256: 5000d6f51aceb38dede24d5b590c901ec1b0bcf0cc7a93d6ef811f758d4036a0. READ_ONLY_STORE_OK.
- 새 환경의 RAG 단위 검사 12개와 HTML 파서 단위 검사 12개, 총 24개가 통과했다. 단위 검사와 실제 모델 질문 3개는 서로 다른 검사다.

## 해석과 한계

이 결과는 공식 문서 발췌 11구간과 정해진 세 질문에 대한 확인이다. 전체 Python 질문 정확도나 임의 URL 수집, 보안, 모든 입력의 안정성을 검증한 것은 아니다.
현재 답변은 모델이 고른 구간의 원문을 프로그램이 직접 인용하는 방식이므로 영어 문서는 영어로 표시된다. 이를 번역·자유 요약 기능으로 설명하지 않는다.
첫 질문 임베딩과 모델 로딩은 지연이 있었으며, 한 번의 초기 실행 시간을 일반 성능 수치로 사용하지 않는다. GPU 활용률의 특정 순간 값과 상시 성능도 구분한다.

## 실제 협업과 다음 작업

- 사용자가 새 PC에서 진행하기로 선택하고 인증·초기 서버 실행·웹 결과 확인을 수행했다.
- 에이전트는 설치 파일 체크섬 확인, 새 가상환경 구성, 복원·digest 비교, 검사 실행, 읽기 전용 검증 스크립트 및 문서 초안 작성을 수행했다.
- 애플리케이션 핵심 main.py, rag.py, 저장 스키마는 이번 검증 과정에서 변경하지 않았다. 공식 문서 저장 파일도 유지했다.
- 다음 우선순위는 동일 자료 반복 등록의 중복 생성 여부, 실패 입력, 선택 범위 유지 확인이다. 일반 URL·인증·삭제·외부 공개는 후속 구현 범위다.
- 이번 작업 파일은 아직 Git에 commit/push하지 않았다. 마지막 확인된 원격 기준은 7eefe32다.

## 자료 출처

- 공식 원문: https://docs.python.org/3.12/tutorial/datastructures.html#more-on-lists
- 실행 근거: 이번 대화의 도구 출력·사용자 clone 출력·Ollama 최초 실행 응답·웹 세 질문 확인 응답.
- 설치 참고: https://docs.python.org/3.12/using/windows.html 및 https://docs.ollama.com/windows
