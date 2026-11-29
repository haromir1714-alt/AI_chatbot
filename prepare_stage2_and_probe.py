from datetime import datetime
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import html
import http.client
import ssl
import time
import webbrowser

ROOT = Path(__file__).resolve().parent
now = datetime.now().astimezone()
stamp = now.strftime("%Y%m%d_%H%M%S_%f")
URL = "https://docs.python.org/3.12/tutorial/datastructures.html"
LIMIT = 1024 * 1024
E = lambda value: html.escape(str(value))

print("Checking the fixed official Python URL...", flush=True)
connection = None
network_summary = ""
started = time.monotonic()

try:
    connection = http.client.HTTPSConnection(
        "docs.python.org",
        443,
        timeout=20,
        context=ssl.create_default_context(),
    )
    connection.request(
        "GET",
        "/3.12/tutorial/datastructures.html",
        headers={
            "User-Agent": "CustomAI-TermProject/0.1",
            "Accept-Encoding": "identity",
        },
    )
    response = connection.getresponse()
    content_type = response.getheader("Content-Type", "")
    encoding = response.getheader("Content-Encoding", "identity")
    body = response.read(LIMIT + 1)
    exceeded = len(body) > LIMIT

    ok = (
        response.status == 200
        and content_type.lower().startswith("text/html")
        and encoding.lower().strip() in ("", "identity")
        and 0 < len(body) <= LIMIT
    )
    print("HTTP_STATUS:", response.status)
    print("CONTENT_TYPE:", content_type)
    print("CONTENT_ENCODING:", encoding)
    print("READ_BYTES:", len(body))
    print("BODY_LIMIT_EXCEEDED:", exceeded)
    print("TLS_CERTIFICATE_VERIFIED: True")
    print("URL_PROBE_OK" if ok else "URL_PROBE_REVIEW")
    network_summary = (
        f"HTTP {response.status}, {content_type}, "
        f"{len(body)} bytes, "
        + ("접속 시험 통과" if ok else "추가 확인 필요")
    )
except Exception as exc:
    print("URL_PROBE_FAILED:", type(exc).__name__, str(exc))
    network_summary = "접속 시험 실패: " + type(exc).__name__
finally:
    if connection is not None:
        connection.close()

print("PROBE_ELAPSED_SECONDS:", round(time.monotonic() - started, 2))

sections = [
    ("목표와 범위", [
        "프로그래밍 공식 문서를 반복해서 찾아보는 학습자를 위한 로컬 RAG 웹앱을 개발한다. 반복 조회 상황은 기획 가설이며 사용자 조사·효과 측정은 아직 하지 않았다.",
        "이번 작업 묶음은 문서 분할·임베딩·저장·검색·근거 답변·웹 연결과 자료 선택 범위를 다룬다. 달력상 2일차나 실제 총 작업 시간을 의미하지 않는다.",
    ]),
    ("실제 구현한 기능", [
        "Python 3.12 기본 모듈과 Ollama를 사용한다. 임베딩 모델은 qwen3-embedding:0.6b이며 사용자 PC에서 1024차원을 확인했다.",
        "가상 도서관 5개 구간과 가상 야간 도서관 4개 구간을 별도 저장한다. 저장 파일을 새 프로세스에서 다시 읽고 코사인 유사도로 관련 구간을 검색한다.",
        "웹에서 자료를 선택하고 질문·출처·원문을 확인한다. 모델은 구간 ID를 선택하며 프로그램이 원문을 가져와 답변과 출처 번호를 조립한다.",
    ]),
    ("실제 오류와 수정", [
        "모델이 원문의 '야간 도서관 시험 자료'를 '야간 도서이나 시험 자료'로 바꿔 인용 검증에 실패했다. 구간 ID만 선택하고 프로그램이 원문을 읽도록 수정했다.",
        "답이 있는 야간 문서에 근거 부족 안내가 나왔다. 선택 문서 제목과 질문 해석 범위를 모델에 전달하도록 보완한 뒤 두 문서의 8개 사례를 재검사했다.",
        "CMD와 PowerShell의 명령 형식 혼용, 웹 서버 연결 거부도 겪었다. 셸별 명령을 구분하고 서버 창을 유지하도록 안내했으며 진단을 CLI로 분리했다.",
    ]),
    ("검증 결과", [
        "사용자 PC에서 최신 근거 처리 단위 검사 12개가 통과했다. 모델 통신을 모의한 검사이며 실제 추론 검사와 구분한다.",
        "두 문서에 운영 시간·대출 조건·없는 주차 요금·무관한 화성 위성 수를 각각 질문한 실제 8개 사례가 모두 통과했다.",
        "최종 수정 후 웹에서도 야간 도서관의 오후 1시~오후 10시 답변과 출처 [1]을 확인했다. 앞서 원문 보기·근거 부족·이전 출처 제거도 사용자 확인을 받았다.",
        "이 결과는 가상 문서 두 개의 정해진 사례에 한정한다. 일반 정확도·모든 질문의 안전성·프롬프트 주입 대응 완전성을 보장하지 않는다.",
    ]),
    ("AI 협업과 본인 수행", [
        "AI는 설계·코드·검사·문서 초안과 오류 분석을 지원했다. 본인은 Windows 명령 실행, 출력 제공, 웹 답변 확인을 수행했다.",
        "실제 요청·응답·오류 원문은 이 ChatGPT 대화에 있다. 확인하지 않은 본인 판단·인터뷰·성능 수치는 작성하지 않았다.",
    ]),
    ("남은 작업과 이번 접속 시험", [
        "실제 URL 등록·본문 정제·검색 자료 등록, 관리자 인증·삭제·외부 공개는 아직 구현·검증하지 않았다.",
        "이번 실행의 고정 공식 URL 접속 결과: " + network_summary,
        "접속 시험은 HTML을 실행하거나 등록하지 않는다. 일반 URL 수집기의 주소 검증·리다이렉트·용량·정제 처리는 별도 구현과 검증이 필요하다.",
    ]),
]

slides = [
    ("프로그래밍 자료를 근거와 함께 찾는 커스텀 AI", [
        "사용 상황 가설: 공식 문서에서 같은 정보를 반복해서 찾아보는 학습자",
        "목표: 자료 선택 → 관련 구간 검색 → 원문 근거와 출처 확인",
        "학번·이름: 입력 전 / 개인 프로젝트",
    ], 35),
    ("현재 구현한 기능", [
        "CLI 시험 문서 등록·저장과 웹의 자료 선택·원문 조회",
        "1024차원 임베딩과 관련 구간 검색",
        "원문 인용·출처 번호·근거 부족 안내",
    ], 35),
    ("AI 협업과 직접 확인한 결과", [
        "AI: 설계·코드·검사·문서 작성 지원",
        "본인: CMD 실행·오류와 결과 제공·웹 동작 확인",
        "모의 검사와 실제 Windows 모델·브라우저 확인을 구분",
    ], 50),
    ("실제 문제 해결", [
        "모델의 복사 오타 → 구간 ID 선택 후 프로그램이 원문을 가져오도록 변경",
        "근거가 있는데도 부족 판정 → 선택 문서 제목과 해석 범위를 전달하도록 보완",
        "최신 단위 검사 12개와 실제 두 문서 8개 사례 통과",
    ], 45),
    ("결과와 시연", [
        "자료 선택 → 운영 시간 질문 → 출처와 원문 확인",
        "기존 자료: 오전 9시~오후 6시 / 야간 자료: 오후 1시~오후 10시",
        "없는 주차 요금·무관한 질문: 근거 부족 안내",
    ], 85),
    ("한계와 다음 단계", [
        "현재 검증은 가상 문서 두 개·정해진 사례에 한정",
        "실제 공식 URL 수집·본문 정제·등록은 다음 작업",
        "인증·삭제·외부 공개는 구현 전 / 설명·시연 280초와 전환 여유 20초",
    ], 30),
]

docs = ROOT / "docs"
docs.mkdir(exist_ok=True)
report_path = docs / f"stage2_report_{stamp}.html"
slides_path = docs / f"presentation_{stamp}.html"

def page(title, body, style):
    return (
        '<!doctype html><html lang="ko"><head>'
        '<meta charset="utf-8"><title>' + E(title) + "</title>"
        "<style>" + style + "</style></head><body>" + body
        + "</body></html>"
    )

report_style = """
@page { size: A4; margin: 18mm; }
body { font-family: "Malgun Gothic",sans-serif; color:#172b36;
       font-size:11pt; line-height:1.7; max-width:850px; margin:30px auto; }
h1 { font-size:23pt; } h2 { font-size:15pt; color:#007e7a; }
section { break-inside:avoid; margin:22px 0; }
li { margin:8px 0; } .meta { color:#596c74; font-size:10pt; }
@media print { body { margin:0; max-width:none; } }
"""
report_body = (
    "<h1>커스텀 AI 2단계 개발·검증 보고서</h1>"
    '<p class="meta">검증 기록일: 2026-11-29<br>'
    "보고서 생성: " + E(now.isoformat(timespec="seconds")) +
    "<br>학번·이름: 입력 전<br>AI 작성 지원 범위 포함</p>"
)
for title, items in sections:
    report_body += (
        "<section><h2>" + E(title) + "</h2><ul>"
        + "".join("<li>" + E(item) + "</li>" for item in items)
        + "</ul></section>"
    )
report_body += (
    "<h2>근거와 출처</h2><p>사용자가 제공한 실제 Windows 출력과 웹 확인, "
    "개인 텀프로젝트 공고·수정된 최종 발표 공고, 본 대화의 실제 협업 기록.</p>"
    "<p>다음 수집 대상: " + E(URL) + "</p>"
    "<p class='meta'>최종 발표: 2026-12-08 09:30부터, 시연 포함 5분 이내. "
    "장소·LMS 제출 마감은 별도 공지. 총 작업 시간은 미확인.</p>"
)

slide_style = """
@page { size:320mm 180mm; margin:0; }
* { box-sizing:border-box; }
body { margin:0; font-family:"Malgun Gothic",sans-serif; color:#172b36; }
.slide { width:320mm; height:180mm; padding:18mm; position:relative;
         background:#f5f3ed; break-after:page; }
.slide:last-child { break-after:auto; }
h1 { font-size:31pt; line-height:1.35; margin:12mm 0; }
li { font-size:20pt; line-height:1.6; margin:6mm 0; }
.label { color:#007e7a; font-size:12pt; font-weight:bold; }
.foot { position:absolute; bottom:10mm; left:18mm; color:#596c74;
        font-size:10pt; }
"""
slide_body = ""
for index, (title, items, seconds) in enumerate(slides, 1):
    slide_body += (
        '<section class="slide"><div class="label">'
        "커스텀 AI · 개발 중 발표 초안</div><h1>" + E(title) + "</h1><ul>"
        + "".join("<li>" + E(item) + "</li>" for item in items)
        + '</ul><div class="foot">검증 기준 2026.11.29 · '
        + f"{index}/6 · {seconds}초 · ChatGPT 작성 지원"
        + "</div></section>"
    )

for path, content in [
    (report_path, page("커스텀 AI 2단계 보고서", report_body, report_style)),
    (slides_path, page("커스텀 AI 발표 초안", slide_body, slide_style)),
]:
    with path.open("x", encoding="utf-8") as stream:
        stream.write(content)

log_path = docs / "ai_log.md"
marker = "## STAGE2_VERIFIED_20261129"
existing_log = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
with log_path.open("a", encoding="utf-8") as stream:
    if marker not in existing_log:
        stream.write(
            "\n\n" + marker + "\n"
            "- 원문 복사 오타를 구간 ID 선택·원문 조립으로 수정.\n"
            "- 선택 문서 제목·질문 범위를 전달한 뒤 단위12개·실제8사례 통과.\n"
            "- 최종 웹 야간 운영 시간과 출처도 사용자 확인.\n"
            "- 코드 작성·검사 설계는 AI, 실행·결과 제공·웹 확인은 사용자.\n"
            "- 전체 작업 시간·일반 정확성은 미확인.\n"
        )
    stream.write(
        f"\n\n## URL_PROBE_{stamp}\n"
        f"- 고정 주소: {URL}\n"
        f"- 실제 접속 시험 결과: {network_summary}\n"
        "- 본문 추출·임베딩·자료 등록은 수행하지 않음.\n"
    )

checkpoint_dir = ROOT / "data/checkpoints"
checkpoint_dir.mkdir(parents=True, exist_ok=True)
checkpoint_path = checkpoint_dir / f"rag_scope_verified_{stamp}.zip"
root_names = [
    "main.py", "rag.py", "knowledge_store.py", "document_registry.py",
    "requirements.txt", "README.md", ".gitignore",
    "fix_rag_copy.py", "fix_scope_context.py",
    "prepare_stage2_and_probe.py",
]
files = [ROOT / name for name in root_names]
for folder_name in ["static", "scripts", "tests", "samples", "docs"]:
    folder = ROOT / folder_name
    if folder.exists():
        files.extend(folder.rglob("*"))

allowed = {".py", ".md", ".txt", ".html", ".css", ".js"}
with ZipFile(checkpoint_path, "x", ZIP_DEFLATED) as archive:
    for path in sorted(set(files)):
        if not path.is_file() or path.is_symlink():
            continue
        if not path.resolve().is_relative_to(ROOT):
            continue
        if "__pycache__" in path.parts:
            continue
        if path.suffix.lower() not in allowed and path.name != ".gitignore":
            continue
        archive.write(path, path.relative_to(ROOT))

print("REPORT_FILE:", report_path)
print("SLIDES_FILE:", slides_path)
print("CHECKPOINT_FILE:", checkpoint_path)
print("HTML reports created. Use browser Print > Save as PDF.")
webbrowser.open(report_path.as_uri())
webbrowser.open(slides_path.as_uri())