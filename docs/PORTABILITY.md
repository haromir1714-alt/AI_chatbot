# GitHub 저장과 다른 PC 복원 (CMD)

최신 기준: 2026-11-30. dabe4bf까지 업로드 확인, 이후 허용 도메인 기능과9자료 스냅샷은 아직 로컬 작업이다. 새 PC에서 받기 전에 현재 변경을 commit/push해야 한다.

## 현재 PC에서 처음 준비하기

현재 앱과 수집 코드·설정·보고서 및 스냅샷을 함께 이전한다. 최신 소스와 allowed_domains.json을 포함한다.
현재 수집 스크립트 실행이 끝난 뒤 새 CMD에서 실행한다.

```bat
cd /d C:\workspace\AI_chatbot
".venv\Scripts\python.exe" -m unittest tests.test_project_handoff -v
".venv\Scripts\python.exe" scripts\project_handoff.py snapshot
".venv\Scripts\python.exe" scripts\project_handoff.py check
```

최신 자료를 모두 갖춘 경우 HANDOFF_SNAPSHOT_OK, DOCUMENT_COUNT: 9, HANDOFF_CHECK_OK를 확인한다.
snapshot은 기존 가상2개·공식발췌6개와 허용 도메인의 수집 표식이 있는 자료를 복사하며 Python 기본 모듈만 사용한다. 현재는9자료·manifest버전2다. 기존버전1의3개·5개·8개 체크포인트도 복원한다. 모델을 실행하거나 질문을 저장하지 않는다.
모델이 실행 중인 경우 `/api/tags`로 설치된 모델 digest를 기록한다. MODEL_DIGEST_COUNT가 2보다 작으면 마무리 전에 Ollama 실행 상태를 확인하고 snapshot을 다시 실행한다.

사용자가 지정한 저장소는 https://github.com/haromir1714-alt/AI_chatbot 이다. 저장소의 공개 여부나 내용은 아직 확인하지 않았다.
아래 도구는 프로젝트 자체의 Git 저장소가 없으면 main 브랜치로 초기화하고 origin을 이 주소에 연결한다. 기존 origin이 다르면 보존한 채 멈추며, commit/push는 수행하지 않는다.

```bat
".venv\Scripts\python.exe" scripts\project_handoff.py git-setup
```

실제 로컬 상태도 확인한다.

```bat
git rev-parse --show-toplevel
git remote -v
```

저장소가 아직 없으면 `git init -b main`으로 만든다.
상위 폴더가 Git 저장소로 나온다면 이 프로젝트 안에 별도로 초기화할지 먼저 확인한다.
원격 저장소가 없을 때만 `git remote add origin 저장소주소`를 사용한다. 기존 origin은 자동 교체하지 않는다.
처음 사용 인증은 Git의 로그인 안내를 따른다. 토큰을 코드나 원격 URL에 적지 않는다.

## 올릴 파일 확인

- 포함: 현재 실제 소스, tests, scripts, samples, docs, setup_windows.cmd, handoff/manifest.json 및 확인된 아홉 자료의 handoff/stores/*.json과 allowed_domains.json.
- 제외: .venv, 모델 가중치, .env, 로그, 원본 data 전체, ZIP 백업, *.bak*.
- 보고서 PDF를 저장하려면 프로젝트의 docs 폴더로 복사한다. 이 도구는 이전 대화의 PDF를 자동 다운로드하지 않는다.
- .gitignore는 이미 추적 중인 파일을 제거하지 않는다. 아래 결과에 .venv, data, 모델, .env 등이 보이면 그대로 올리지 말고 먼저 목록을 검토한다.

```bat
git ls-files .venv data models .env
git status --short --untracked-files=all
```

소스나 docs에 별도로 적어 둔 인증 정보는 .gitignore만으로 걸러지지 않는다.
업로드할 파일 목록을 확인한 후 커밋한다. push가 끝나야 다른 PC에서 같은 작업을 받을 수 있다.

## 매번 “일단 끝내자”라고 할 때

진행 중인 명령의 성공/실패를 확인하고 서버를 Ctrl+C로 중지한다.
docs/HANDOFF.md의 마지막 상태·다음 명령·검증 결과·보고서 위치를 갱신한다.

```bat
".venv\Scripts\python.exe" scripts\project_handoff.py snapshot
".venv\Scripts\python.exe" scripts\project_handoff.py check
git status --short --untracked-files=all
git add .
git diff --cached --stat
git diff --cached --name-only
```

위 파일 목록을 확인한 뒤 실행한다. 최초 업로드에만 `git push -u origin main`을 사용하고 이후에는 `git push`를 사용한다.

```bat
git commit -m "Save project progress and handoff"
git push
git status --short
git log -1 --oneline
```

변경이 없으면 새 커밋이 필요 없다. push 실패나 인증 오류는 해결 전까지 업로드 완료로 기록하지 않는다.
여러 PC에서 동시에 다른 작업을 하지 않고, 환경을 바꾸기 전 push / 작업 시작 전 pull 순서를 지킨다.

## 새 Windows PC에서 처음 받기

Git, Python 3.12, Ollama를 설치한다. 저장소의 Code 버튼에서 복사한 실제 HTTPS 주소로 clone한다.
아래에는 사용자가 지정한 실제 저장소 주소를 넣었다.

```bat
if not exist "%USERPROFILE%\Projects" mkdir "%USERPROFILE%\Projects"
cd /d "%USERPROFILE%\Projects"
git clone https://github.com/haromir1714-alt/AI_chatbot.git custom_ai_term_20261129
cd /d "%USERPROFILE%\Projects\custom_ai_term_20261129"
setup_windows.cmd
ollama pull qwen3:4b-instruct-2507-q4_K_M
ollama pull qwen3-embedding:0.6b
ollama list
".venv\Scripts\python.exe" scripts\project_handoff.py models
".venv\Scripts\python.exe" scripts\check_embeddings.py
".venv\Scripts\python.exe" main.py
```

setup_windows.cmd는 새 .venv를 만들고 해시·저장 형식을 확인한 뒤 자료를 원래 ID로 복원한다.
현재 프로그램에는 추가 pip 설치가 필요 없다. Ollama는 별도로 실행되어 있어야 한다.
http://127.0.0.1:8000에서 자료9개와 원문을 확인하고 기존 운영 시간·Python 질문을 다시 확인한다.
models 명령은 이전 snapshot의 모델 digest와 현재 설치된 모델의 digest를 비교한다. MODEL_DIGEST_BASELINE_MISSING이면 이전 비교 기준이 없다는 뜻이다. 이 목록은 스냅샷 시점의 설치 모델 기록이며, 과거 벡터 생성 당시의 모델을 소급 증명하지 않는다. 임베딩은 1024차원이어야 한다. handoff/manifest.json의 model_digests와 새 PC 모델 digest가 다르면 같은 태그라도 모델 내용이 바뀌었을 수 있다. 기존 벡터의 차원만 같다는 이유로 검색 호환을 확정하지 말고 먼저 비교·재검증한다.
모델 파일은 GitHub에 포함하지 않으므로 새 PC의 최초 설치에는 다운로드가 필요하다.

## 이미 받은 PC에서 이어서 시작

먼저 `git status --short`로 현재 PC에 남은 수정이 없는지 확인한다.
수정이 있으면 덮어쓰지 말고 먼저 정리한다. clean 상태에서 실행한다.

```bat
git pull --ff-only
".venv\Scripts\python.exe" scripts\project_handoff.py restore
".venv\Scripts\python.exe" main.py
```

복원은 같은 파일이면 건너뛰고 내용이 다르면 보존한 채 멈춘다. 그 경우 원본을 백업하고 비교한 다음 처리한다.
첫 이관 성공은 새 PC의 HANDOFF_RESTORE_OK와 실제 웹 질문 결과를 받은 뒤 기록한다.

## 다른 운영체제

데이터와 Python 코드는 상대 경로로 되어 있지만 이번 패키지의 실행 안내는 Windows CMD 기준이다.
Linux/macOS에서는 `python3.12 -m venv .venv`, `.venv/bin/python scripts/project_handoff.py restore`, `.venv/bin/python main.py`를 사용한다.
해당 OS의 Ollama 설치·모델 실행과 전체 검증은 별도로 확인해야 한다. Windows에서 확인된 결과를 다른 OS의 통과로 간주하지 않는다.

## 공식 참고

- GitHub clone: https://docs.github.com/en/repositories/creating-and-managing-repositories/cloning-a-repository
- Git ignore: https://git-scm.com/docs/gitignore
- Ollama pull: https://docs.ollama.com/cli
