# 출처와 AI 활용 범위

- FastAPI 공식 First Steps: https://fastapi.tiangolo.com/tutorial/first-steps/
- Ollama 공식 Generate a response: https://docs.ollama.com/api/generate
- 조회일: 2026-11-29. route/app 구성, /api/generate의 model·prompt·stream·response 형식을 참고했다.
- 의존성: FastAPI, Uvicorn, HTTPX. 자체 배포 시 각 패키지 배포본의 라이선스·NOTICE를 확인·보존한다.
- 공식 프로젝트: https://github.com/fastapi/fastapi , https://github.com/encode/uvicorn , https://github.com/encode/httpx
- 이번 코드·문서 초안은 ChatGPT가 작성했다. 문서의 예시 코드를 대량 복제한 것이 아니며, 사용자 직접 작성으로 표시하지 않는다.
- 사용자 기여: Windows CMD에서 환경·가상환경·Ollama 명령을 실행하고 실제 결과를 제공했다.
- AI 확인: 모의 API 검사, PDF 렌더링. 사용자 PC의 실제 웹 실행은 확인 대기다.

과제 기준: 사용자가 제공한 개인 텀프로젝트 공고와 수정된 최종 발표 공고(각 2쪽).
프로젝트 운영 참고: local_knowledge_ai_restart_prompt.md.
프롬프트·명령·응답 근거: 이 ChatGPT 대화 및 ai_log.md.

발표 글꼴: Noto Sans CJK 원본을 바탕으로 PDF 내 사용 글리프를 포함한 TrueType 형태로 삽입.
원본 Noto 글꼴은 SIL Open Font License 1.1이며, 개별 변환 글꼴 파일은 앱 ZIP에 배포하지 않는다.
앱 화면은 Windows의 맑은 고딕 등 시스템 글꼴을 사용한다.


## 현재 기본 모듈 서버의 참고 자료 / 2026-11-29

- Python 공식 http.server: https://docs.python.org/3.12/library/http.server.html
- Python 공식 http.client: https://docs.python.org/3.12/library/http.client.html
- Python 공식 urllib.request(대안 검토): https://docs.python.org/3.12/library/urllib.request.html
- 현재 구현은 http.server와 http.client를 사용한다. 최초 FastAPI 문서는 이전 구현 출처다.
- http.server는 공개 서비스의 운영 서버로 권장되지 않으므로 현재는 로컬 연결 확인용이다.


다음 단계 임베딩 검사 참고: https://docs.ollama.com/api/embed (2026-11-29 조회).
input 배열과 embeddings 배열 응답을 참고했으며 모델의 실제 반환 차원은 실행 후 확인한다.


- 검색 방식 참고: https://docs.ollama.com/capabilities/embeddings (2026-11-29 조회).
  문서·질문에 같은 모델을 사용하고 코사인 유사도로 관련 구간을 검색하는 기본 방식을 참고했다.
- samples/library_guide.txt는 AI가 작성한 가상 시험 문서다. 실제 기관 정책이나 외부 원문 출처가 아니다.
- source의 sample://library_guide는 내부 시험 식별자이며 접속 가능한 웹 출처 링크가 아니다.


- Ollama JSON 스키마: https://docs.ollama.com/capabilities/structured-outputs
- /api/generate format·system·response: https://docs.ollama.com/api/generate
- 조회일 2026-11-29. Pydantic 예제 의존 없이 스키마 dict를 직접 작성했다.
- 이 스키마 검증은 구조·인용의 존재를 확인하며 사실 정확성·관련성 검증과 구분한다.


samples/evening_library_guide.txt는 AI가 작성한 범위 시험용 가상 자료다. 실제 기관 정책이 아니다.
사용자 실제 수집 분야 선택: 프로그래밍 공식 문서. 정확한 첫 URL은 아직 수집하지 않았다.
