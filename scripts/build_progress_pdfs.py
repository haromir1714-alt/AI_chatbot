"""개발 보고서·발표 PDF 작성용. 웹 서버 실행에는 필요 없는 reportlab 도구다."""
import argparse
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

ROOT = Path(__file__).resolve().parents[1]
TODAY = datetime.now(timezone(timedelta(hours=9))).strftime('%Y.%m.%d')
FONT_DIR = Path('C:/Windows/Fonts')
pdfmetrics.registerFont(TTFont('Korean', str(FONT_DIR / 'malgun.ttf')))
pdfmetrics.registerFont(TTFont('KoreanBold', str(FONT_DIR / 'malgunbd.ttf')))
INK = colors.HexColor('#172B36')
TEAL = colors.HexColor('#007E7A')
MUTED = colors.HexColor('#596C74')
BG = colors.HexColor('#F5F3ED')
LINE = colors.HexColor('#CDD5D3')
BODY = ParagraphStyle('Body', fontName='Korean', fontSize=9.7, leading=15,
                      textColor=INK, wordWrap='CJK', spaceAfter=6)
H1 = ParagraphStyle('Title', parent=BODY, fontName='KoreanBold', fontSize=18,
                    leading=25, spaceAfter=15)
H2 = ParagraphStyle('Heading', parent=BODY, fontName='KoreanBold', fontSize=12,
                    leading=19, textColor=TEAL, spaceBefore=9, spaceAfter=7,
                    keepWithNext=True)
CELL = ParagraphStyle('Cell', parent=BODY, fontSize=8, leading=12, spaceAfter=0)


def paragraph(text, style=BODY):
    return Paragraph(escape(text).replace('`', ''), style)


def report(source=None):
    source = source or ROOT / 'docs/official_python_verification_20261129.md'
    output = source.with_suffix('.pdf')
    lines = source.read_text(encoding='utf-8').splitlines()
    date_match = re.search(r'(\d{4})(\d{2})(\d{2})$', source.stem)
    report_date = '.'.join(date_match.groups()) if date_match else TODAY
    story = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith('|'):
            rows = []
            while index < len(lines) and lines[index].startswith('|'):
                row = [item.strip() for item in lines[index].strip('|').split('|')]
                if not all(re.fullmatch(r'[-: ]+', item) for item in row):
                    rows.append([paragraph(item, CELL) for item in row])
                index += 1
            widths = [55 * mm, 52 * mm, 15 * mm, 24 * mm, 22 * mm]
            table = Table(rows, colWidths=widths, repeatRows=1, hAlign='LEFT')
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#E5F0ED')),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 0), (-1, -1), 6),
                ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 7),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
                ('LINEBELOW', (0, 0), (-1, -1), .5, LINE),
            ]))
            story.extend([table, Spacer(1, 10)])
            continue
        if line.startswith('# '):
            story.append(paragraph(line[2:], H1))
        elif line.startswith('## '):
            story.append(paragraph(line[3:], H2))
        elif line:
            story.append(paragraph(line))
        index += 1

    def page_footer(canv, doc):
        canv.setFont('Korean', 8)
        canv.setFillColor(MUTED)
        canv.drawString(20 * mm, 13 * mm, f'커스텀 AI | {report_date} | 실행 주체·검증 종류 구분')
        canv.drawRightString(A4[0] - 20 * mm, 13 * mm, str(doc.page))
    document = SimpleDocTemplate(str(output), pagesize=A4, leftMargin=20 * mm,
        rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=23 * mm,
        title=lines[0].removeprefix('# '),
        author='학번·이름 입력 전 / ChatGPT 작성 지원')
    document.build(story, onFirstPage=page_footer, onLaterPages=page_footer)
    print('REPORT_PDF', output)


def slides():
    output = ROOT / 'docs/custom_ai_presentation_fixed.pdf'
    c = canvas.Canvas(str(output), pagesize=(1280, 720), pageCompression=1)
    c.setTitle('커스텀 AI 최종 발표 초안 v0.22')
    c.setAuthor('학번·이름 입력 전 / ChatGPT 작성 지원')

    def text(x, y, value, size=23, color=INK, bold=False):
        font = 'KoreanBold' if bold else 'Korean'
        assert x + pdfmetrics.stringWidth(value, font, size) < 1246, value
        c.setFillColor(color)
        c.setFont(font, size)
        c.drawString(x, 720 - y, value)

    def base(number, title, subtitle, seconds=None):
        c.setFillColor(BG)
        c.rect(0, 0, 1280, 720, fill=1, stroke=0)
        text(64, 61, '커스텀 AI / 인공지능활용실습', 16, TEAL, True)
        text(64, 126, title, 36, INK, True)
        text(64, 168, subtitle, 21, MUTED)
        c.setStrokeColor(LINE)
        c.line(64, 75, 1216, 75)
        text(64, 680, f'개발 중 초안 v0.22 | {TODAY} | 학번·이름 입력 전', 14, MUTED)
        label = f'{number:02d} / 06 · {seconds}초' if number <= 6 else f'부록 {number - 6:02d}'
        text(1040, 680, label, 15, MUTED)

    def row(y, number, title, body):
        text(68, y, number, 24, TEAL, True)
        text(128, y, title, 27, INK, True)
        text(128, y + 38, body, 21, MUTED)

    base(1, '웹 자료를 저장하고, 원문 근거로 답한다',
         '로컬 LLM 기반 웹 지식 챗봇 / 프로그래밍 문서 학습자를 위한 개발 초안', 35)
    text(68, 250, '해결하려는 문제', 23, TEAL, True)
    text(68, 300, '여러 문서에서 같은 정보를 반복해서 찾고,', 31, bold=True)
    text(68, 347, '답변의 출처를 다시 확인하는 번거로움', 31, bold=True)
    text(68, 438, '대상 사용자 가설', 23, TEAL, True)
    text(68, 481, '프로그래밍 문서를 반복해서 찾아보는 학습자', 26)
    text(68, 533, '자료 선택 → 질문 → 원문 근거·출처 확인', 26)
    text(68, 593, '사용 상황은 기획 가설이며 사용자 조사·효과 측정은 아직 하지 않았다.', 18, MUTED)
    c.showPage()

    base(2, '자료 등록부터 원문 확인까지 연결했다',
         '고정 공식 자료 + 허용 도메인의 개별 페이지 / 선택 자료의 원문 근거', 40)
    row(240, '01', '추출·임베딩·저장', '허용된 페이지의 설명을 추출·저장하고 해당 자료를 선택한다.')
    row(335, '02', '선택 자료에서 검색', '웹에서 선택한 문서 하나의 구간을 검색한다.')
    row(430, '03', '원문 근거와 출처', 'LLM은 구간 ID를 고르고, 프로그램이 그 원문과 출처를 표시한다.')
    row(525, '04', '자료에 없으면 답변 제한', '근거 부족과 빈 출처를 표시한다. 모델 가중치 재학습 방식이 아니다.')
    c.showPage()

    base(3, '모델의 원문 복사 오류를 직접 확인하고 수정했다',
         'AI 협업 사례 / 원문 오타 진단 → 구간 ID 선택 → 실제 질문 재검증', 45)
    text(68, 245, '관찰한 오류', 24, TEAL, True)
    text(68, 292, '원문 “도서관” → 모델 “도서이나”', 30, bold=True)
    text(68, 338, '원문 대조 검사가 변형된 인용을 차단했다.', 24)
    text(68, 402, '수정한 방식', 24, TEAL, True)
    text(68, 449, '모델은 구간 ID만 선택하고, 프로그램이 원문을 읽는다.', 28, bold=True)
    text(68, 495, '선택 문서 제목도 전달해 일반 명칭의 해석 범위를 보완했다.', 23)
    text(68, 557, '기존 가상 자료 실제 8/8 통과 + 수정 후 야간 운영 시간 웹 답변 확인', 22, TEAL, True)
    text(68, 603, 'AI: 설계·코드·검사·문서 지원 / 본인: 실행·오류 제공·자료 선택·웹 확인', 18, MUTED)
    c.showPage()

    base(4, '지정한 도메인의 페이지도 RAG 자료로 저장한다',
         '사용자 선택: ko.javascript.info / URL 한 페이지씩 / 본문 4,572자·25구간', 45)
    row(242, '01', '허용 도메인과 수집 경계', '정확한 호스트·공개 IP·TLS·robots·크기를 확인하고 리다이렉트는 따라가지 않는다.')
    row(345, '02', '등록과 재사용·질문 연결', '새 등록201 → 같은 자료 재사용200. 한글 근거 질문과 근거 부족 질문을 확인했다.')
    row(448, '03', '기존 자료 보존과 환경 이전', '기존8파일을 유지하고 현재9자료를 스냅샷에 포함했다. 원문·ID·벡터 복원 일치.')
    text(68, 565, '전체 Python 163개 · 모의 화면 57개 / 실제 등록2·질문2·거절8 통과', 25, TEAL, True)
    text(68, 609, '페이지 한 개씩 등록하며 선택 문서에 질문한다. 모델 재훈련·사이트 전체 수집은 하지 않는다.', 18, MUTED)
    c.showPage()

    base(5, '시연: 허용 페이지 등록에서 한글 근거 답변까지',
         '허용 도메인 안내 → intro 재사용·선택 → 질문·출처 → 근거 부족', 85)
    row(244, '1', '허용 페이지 등록', 'https://ko.javascript.info/intro를 등록해 재사용 안내와 자동 선택을 확인한다.')
    row(335, '2', '자바스크립트의 목적 질문', '무엇을 하기 위해 만들어졌는지 묻고 한글 원문·출처·원문 강조를 확인한다.')
    row(426, '3', '자료에 없는 도서관 질문', '도서관 운영 시간을 물어 근거 부족·출처 없음과 전체 문서9개 유지를 확인한다.')
    text(68, 546, '사용자 확인 완료: 등록·선택·한글 답변·출처·원문·저장 정보·근거 부족', 21, TEAL, True)
    text(68, 601, 'Python 고정6구간과 허용 도메인 페이지 등록을 구분한다. 내부 링크는 자동 수집하지 않는다.', 19, MUTED)
    c.showPage()

    base(6, '검증 기록을 보존하고 다음 기능을 좁혀 진행한다',
         '개발 중 결과 / 본문·시연 약 275초 + 전환 여유 25초', 25)
    row(240, '01', '완료한 범위', 'Python6구간·허용 페이지 등록·자료 검색·원문 근거·저장 보존과 이전을 구현했다.')
    row(340, '02', '바로 다음 검토', '등록·실패 안내를 포함한 사용 흐름과 5분 시연을 통합 점검한다.')
    row(440, '03', '후속 구현', '도메인 전체 수집·여러 자료 통합 질문·관리자 인증·외부 공개는 후속 범위다.')
    text(68, 553, '새 검증 스크립트와 보고서는 작업 파일에 반영했다. Git 업로드는 마무리 때 확인한다.', 20, TEAL, True)
    text(68, 603, '학번·이름·최종 일정과 시연 화면을 반영한 뒤 5분 리허설을 진행한다.', 19, MUTED)
    c.showPage()

    base(7, '개발 환경을 바꾸고 같은 자료로 검증했다', '원래 노트북과 새 PC의 결과를 구분한다')
    entries = [
        ('원래 GPU', 'RTX 5070 Laptop GPU / 8151 MiB'),
        ('새 PC GPU', 'RTX 3060 Ti / 8192 MiB / 드라이버 610.88'),
        ('공통 버전', 'Python 3.12.10 / Ollama 0.40.18'),
        ('LLM', 'qwen3:4b-instruct-2507-q4_K_M'),
        ('임베딩', 'qwen3-embedding:0.6b / 1024차원'),
        ('이전 스냅샷', '문서 9개 / manifest v2 / 원문·ID·벡터 복원 일치'),
        ('모델 비교', '모델 2개 전체 digest가 이전 manifest와 일치'),
    ]
    for index, (label, value) in enumerate(entries):
        y = 240 + index * 49
        text(68, y, label, 22, TEAL, True)
        text(300, y, value, 22)
    text(68, 614, '실행 경로: C:/workspace/AI_chatbot / 새 PC 안내: docs/NEW_PC_SETUP.md', 18, MUTED)
    c.showPage()

    base(8, '검증 종류와 주장할 수 있는 범위를 구분한다', '단위 검사·실제 모델·HTTP API·사용자 화면 확인')
    row(238, '01', '이번 코드 검사', '전체 Python 163개·모의 화면 57개 통과. 추가18개·6개는 각 전체 수에 포함한다.')
    row(336, '02', '실제 저장 자료와 HTTP 원문', '실제 등록2·질문2·거절8 통과. 기존8파일 유지·현재9자료 복원·사용자 화면 확인.')
    row(434, '03', '한계와 근거', '정적 페이지·선택 문서 질문에 한정한다. 도메인 전체 학습이나 일반 정확도를 주장하지 않는다.')
    text(68, 544, '출처: Python 3.12 공식 문서 · ko.javascript.info/intro · 실제 실행 출력 · 사용자 확인', 19, TEAL, True)
    text(68, 584, 'docs/domain_page_verification_20261130.md · docs/ai_log.md · docs/tests.md', 18, MUTED)
    text(68, 618, '기획·코드·문서·PDF 제작에 ChatGPT를 활용했으며 실제 본인 수행은 확인된 범위만 기록한다.', 17, MUTED)
    c.showPage()
    c.save()
    print('PRESENTATION_PDF', output)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--report-source', type=Path)
    cli.add_argument('--report-only', action='store_true')
    args = cli.parse_args()
    report(args.report_source)
    if not args.report_only:
        slides()
