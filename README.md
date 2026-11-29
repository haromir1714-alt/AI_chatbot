# 커스텀 AI — 로컬 문서 RAG

Windows에서 Ollama와 Python 기본 모듈 서버로 실행하는 개발 중 프로젝트다. 문서를 분할·임베딩해 저장하고, 웹에서 선택한 자료의 원문 근거와 출처를 확인하며 질문한다. 모델 가중치 재학습은 하지 않는다.

## 바로 이어서 작업하기

1. [현재 상태](docs/HANDOFF.md)와 [종료 전 체크포인트](docs/SESSION_CHECKPOINT.md)를 읽는다.
2. 다른 PC라면 [GitHub 다운로드·복원 절차](docs/PORTABILITY.md)를 따른다.
3. 새 대화에서는 [인계 프롬프트](docs/RESUME_PROMPT.md)를 사용한다.

저장소: https://github.com/haromir1714-alt/AI_chatbot

## 현재 확인한 범위

- 사용자 Windows: Python 3.12.10 / Ollama 0.40.18. 현재 서버는 추가 pip 설치가 필요 없다.
- LLM `qwen3:4b-instruct-2507-q4_K_M`, 임베딩 `qwen3-embedding:0.6b` 1024차원.
- 가상 도서관 2개: 실제 로컬 모델 질문 8/8, 웹의 자료 선택·근거·출처·원문·근거 부족 표시 확인.
- Python 3.12 공식 문서: 고정 URL의 list 메서드 11개 추출·임베딩·저장 확인. 실제 질문 3사례와 웹 검증은 아직 결과 대기.
- 사용자 이관 도구 검사 8개 및 자료3개·모델 digest2개 스냅샷 확인. 원격 push 및 새 clone 복원 성공은 실제 실행 출력으로 별도 확인한다.

## 현재 PC 실행 (CMD)

```bat
cd /d "%USERPROFILE%\Projects\custom_ai_term_20261129"
".venv\Scripts\python.exe" main.py
```

http://127.0.0.1:8000 에 접속한다. Ollama도 실행 중이어야 한다.
새 PC에서는 먼저 setup_windows.cmd와 docs/PORTABILITY.md를 따른다. 모델은 각 PC에 따로 설치한다.

## 구조

- main.py / static/: 로컬 웹 서버와 자료 선택·질문 화면.
- knowledge_store.py / document_registry.py: 분할·임베딩·저장·검색·문서 ID 조회.
- rag.py: LLM 구간 ID 선택, 프로그램 원문 인용·출처 조립 및 검증.
- python_methods_parser.py / scripts/ingest_python_methods.py: 고정 공식 Python 문서 CLI 수집.
- scripts/project_handoff.py / handoff/: 이전용 자료 스냅샷·해시 검증·충돌 보존 복원.
- docs/: 근거 기록·보고서·발표 초안·인계 안내.

## 한계와 검증 원칙

질문과 답변을 앱 파일·DB에 저장하지 않는다. 원문·벡터는 저장하며 세 시험 자료의 이전 스냅샷은 Git에 포함한다.
현재 공식 문서 수집은 고정 주소용 CLI다. 일반 URL 입력·인증·삭제·외부 공개·다중 사용자 운영을 완료했다고 주장하지 않는다.
답변은 원문 인용 방식으로 영어 문서는 영어로 표시될 수 있다. 구간 ID 검증이 질문과 인용의 의미적 관련성을 완전히 보장하지는 않는다.
검사 통과는 해당 사례에 한정하며 코드 단위 검사·실제 모델 검사·웹 확인을 구분한다.
코드·문서·PDF는 ChatGPT가 작성·수정을 지원했고, 사용자가 Windows 실행·출력 제공·웹 확인·자료 분야 선택을 수행했다.
