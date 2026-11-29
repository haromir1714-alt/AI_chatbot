# 작업 종료 전 체크포인트 — 2026-11-29

## 확인된 상태

- GitHub 저장소: https://github.com/haromir1714-alt/AI_chatbot
- 실제 사용자 로컬 Git: main, origin은 위 저장소. git-setup은 commit/push를 수행하지 않는다.
- 사용자 이관 도구 단위 검사 8/8 통과. 테스트는 임시 자료와 임시 Git 저장소를 사용하며 실제 GitHub 통신을 검증한 것은 아니다.
- 실제 자료 스냅샷: DOCUMENT_COUNT=3, MODEL_DIGEST_COUNT=2, HANDOFF_CHECK_OK.
- 실제 수집: Python 공식 문서 메서드 11개, 임베딩 2배치, 저장 11구간 완료.
- 실제 가상 문서 RAG: 두 문서 총 8/8 통과, 야간 운영 시간 웹 답변 재확인.
- 공식 문서 질문은 첫 QUESTION 출력 이후 결과가 아직 전달되지 않았다. 3/3 통과나 공식 문서 웹 확인 완료로 기록하지 않는다.

## 이번에 남은 마무리

1. 이 파일과 갱신된 보고서·발표 PDF를 현재 프로젝트에 적용한다.
2. git add, commit, push를 실행하고 실제 성공 출력을 확인한다.
3. GitHub에서 별도 새 폴더로 clone해 setup_windows.cmd로 자료 복원을 검사한다.
4. 마지막 커밋과 성공 출력으로 이 세션을 종료한다.

현재는 위 2~3번의 실제 실행 결과가 아직 없다. 보고서는 준비 상태와 완료 상태를 구분한다.
새 폴더 검사는 같은 PC의 파일 이전·가상환경 재생성 확인이다. 다른 하드웨어나 OS에서 실제 모델 답변이 검증됐다는 뜻은 아니다.

## 다음에 이어서 시작할 일

- 새 환경이면 docs/PORTABILITY.md에 따라 clone, Python 3.12 가상환경 생성, 자료 복원, Ollama 설치·동일 모델 확인.
- 기존 환경이면 git status 확인 후 clean 상태에서 git pull --ff-only, 자료 복원, 서버 실행.
- 공식 문서 수집 스크립트의 나머지 실제 질문 결과를 확인한다. 중단됐으면 scripts/ingest_python_methods.py를 한 번 실행하고 결과를 받는다.
- 실제 결과를 확인한 뒤 Python 자료를 웹에서 선택해 질문·출처·원문을 대조한다.
- 그 다음 수집·반복 등록·실패 입력·범위 유지를 검토한다.
- 종료하면서 추가 기능 구현이나 외부 공개를 시작하지 않는다.

## 보고서와 발표

- docs/custom_ai_stage2_report.pdf: 수집·이관 준비의 사용자 실측을 반영한 보고서.
- docs/custom_ai_presentation_fixed.pdf: 개발 중 발표 초안 v0.10. 학번·이름 입력 및 최종 시연 반영 전.
- 실제 push·clone 결과는 다음 사용자 출력으로 최종 확인한다.
