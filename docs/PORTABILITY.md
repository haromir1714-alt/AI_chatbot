# 다른 Windows PC에서 실행하기

## 1. 프로젝트와 실행 도구 준비

Git으로 저장소를 받고 Python3.12와 Ollama를 설치합니다. 다른 PC에서는 GitHub에 업로드된 상태를 받습니다. 현재 PC에서 수정한 내용은 먼저 commit/push해야 전달됩니다. 모델 가중치와 가상환경은 Git에 포함하지 않습니다.

CMD에서 실행합니다.

```bat
git clone https://github.com/haromir1714-alt/AI_chatbot.git C:\workspace\AI_chatbot
cd /d C:\workspace\AI_chatbot
setup_windows.cmd
```

setup_windows.cmd는 py -3.12로 가상환경을 만들고 스냅샷을 복원합니다. py가 없으면 설치한 Python3.12 실행 파일로 `python.exe -m venv .venv`를 먼저 수행한 뒤 다시 실행합니다. 기존 환경이나 충돌 자료를 임의로 삭제하지 않습니다.

기대 결과는 HANDOFF_RESTORE_OK, SETUP_FILES_OK입니다. 현재 스냅샷은 문서9개·manifest v2입니다. 이미 복원됐다면 새로 추가된 수는0이어도 됩니다.

## 2. 모델 준비와 확인

Ollama를 실행하고 아래 모델을 준비합니다.

```bat
ollama pull qwen3:4b-instruct-2507-q4_K_M
ollama pull qwen3-embedding:0.6b
".venv\Scripts\python.exe" scripts\project_handoff.py check
".venv\Scripts\python.exe" scripts\project_handoff.py models
```

기대 결과는 HANDOFF_CHECK_OK와 MODEL_CHECK_OK입니다. digest가 다르면 같은 이름이라도 저장된 실행 기준과 다른 모델일 수 있습니다. 기존 벡터를 다른 임베딩 모델에 맞는 것처럼 그대로 사용하지 않습니다.

## 3. 웹 서버 실행

```bat
".venv\Scripts\python.exe" main.py
```

http://127.0.0.1:8000 에서 문서9개와 도메인별 보관함을 확인합니다. 새 도메인은 화면에서 추가하며 allowed_domains.json에 저장됩니다. 새 PC에도 이 설정 파일과 스냅샷을 함께 옮깁니다. 현재 PC의 고정 경로를 사용하는 시작 명령은 README.md에 있습니다. 다른 PC에서는 실제 설치 경로에 맞춥니다.

## 4. 새 자료를 다른 환경에 옮기기

새 공개 자료를 등록한 뒤 스냅샷과 모델 식별 정보를 갱신합니다.

```bat
".venv\Scripts\python.exe" scripts\project_handoff.py snapshot
".venv\Scripts\python.exe" scripts\project_handoff.py check
git status --short
```

변경 목록을 확인하고 commit/push합니다. 가상환경, 실행 파일, 모델 폴더, data 검사 기록은 Git에 넣지 않습니다. 원문·ID·벡터는 복원되지만 모델 실행과 새 질문 결과는 해당 PC에서 다시 확인합니다.

## 5. GitHub에 변경 내용 올리기

`add`는 업로드할 파일을 준비하고, `commit`은 변경 내용을 로컬 Git 기록으로 남기며, `push`는 그 기록을 GitHub로 보냅니다. 이전 파일 정리도 함께 반영하므로 `git add -A`를 사용합니다.

```bat
git add -A
git diff --cached --stat
git commit -m "Finalize domain-based document chatbot and project report"
git push -u origin main
git status --short
```

push가 성공하고 마지막 명령에 출력이 없으면 현재 폴더의 변경 내용까지 반영된 상태입니다. GitHub 업로드 성공 여부는 push 결과로 확인합니다.
