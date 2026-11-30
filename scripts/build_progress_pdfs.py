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
    c.setTitle('커스텀 AI 최종 발표 초안 v0.18')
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
        text(64, 680, f'개발 중 초안 v0.18 | {TODAY} | 학번·이름 입력 전', 14, MUTED)
        label = f'{number:02d} / 06 · {seconds}초' if number <= 6 else f'부록 {number - 6:02d}'
        text(1040, 680, label, 15, MUTED)

    def row(y, number, title, body):
        text(68, y, number, 24, TEAL, True)
        text(128, y, title, 27, INK, True)
        text(128, y + 38, body, 21, MUTED)

    base(1, '공식 문서를 저장하고, 원문 근거로 답한다',
         '로컬 LLM 기반 웹 지식 챗봇 / 프로그래밍 문서 학습자를 위한 개발 초안', 35)
    text(68, 250, '해결하려는 문제', 23, TEAL, True)
    text(68, 300, '여러 문서에서 같은 정보를 반복해서 찾고,', 31, bold=True)
    text(68, 347, '답변의 출처를 다시 확인하는 번거로움', 31, bold=True)
    text(68, 438, '대상 사용자 가설', 23, TEAL, True)
    text(68, 481, '프로그래밍 공식 문서를 반복해서 찾아보는 학습자', 26)
    text(68, 533, '자료 선택 → 질문 → 원문 근거·출처 확인', 26)
    text(68, 593, '사용 상황은 기획 가설이며 사용자 조사·효과 측정은 아직 하지 않았다.', 18, MUTED)
    c.showPage()

    base(2, '자료 등록부터 원문 확인까지 연결했다',
         '지원하는 공식 URL 입력 + 선택 자료의 질문·원문 근거 확인', 40)
    row(240, '01', '추출·임베딩·저장', '지원 목록의 URL을 입력하면 설명을 추출·저장하고 해당 자료를 선택한다.')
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

    base(4, '인용문에서 저장 원문의 근거 위치로 이동한다',
         '원문 확인 버튼 → 인용문 위치 대조 → 노란색 강조·이동', 45)
    row(242, '01', '출처·문자 위치·인용문 대조', '모두 일치할 때만 강조한다. 반복 문장도 전달된 위치로 구분한다.')
    row(345, '02', '한글·이모지의 문자 위치 처리', 'Python과 JavaScript의 차이를 고려해 코드 포인트 단위로 위치를 맞춘다.')
    row(448, '03', '자료 전환·지연 응답·실패 복구', '이전 강조를 지우고 늦은 응답을 구분한다. 원문 조회 실패는 재시도할 수 있다.')
    text(68, 565, '관련 Python 35개 · 모의 화면 33개 통과 / 기존 문서 8개 유지', 25, TEAL, True)
    text(68, 609, '실제 모델 세 질문과 응답 재생 확인. 사용자도 영문·한글 강조와 초기화를 확인했다.', 18, MUTED)
    c.showPage()

    base(5, '시연: 자료 찾기에서 원문 근거 확인까지',
         '등록 자료 검색 → range 질문 → 원문 강조 → 선택 변경·근거 부족', 85)
    row(244, '1', '저장 자료 찾기와 질문', 'range를 검색·선택하고 끝 값이 수열에 포함되는지 질문한다.')
    row(335, '2', '인용문에서 저장 원문으로 이동', '출처의 ‘원문에서 확인’을 눌러 영어 근거의 노란색 강조와 위치 이동을 보인다.')
    row(426, '3', '선택 자료 변경과 없는 정보', '야간 자료의 한글 강조를 확인하고 range의 도서관 질문으로 근거 부족을 시연한다.')
    text(68, 546, '영어 자료는 영어 원문으로 답한다. 번역·자유 요약 기능으로 설명하지 않는다.', 21, TEAL, True)
    text(68, 601, '두 공식 페이지의 여섯 설명 구간이다. range의 검색 구간9개는 문서 수가 아니다.', 19, MUTED)
    c.showPage()

    base(6, '검증 기록을 보존하고 다음 기능을 좁혀 진행한다',
         '개발 중 결과 / 본문·시연 약 275초 + 전환 여유 25초', 25)
    row(240, '01', '완료한 범위', '두 페이지 등록·자료 검색·선택 문서 질문·원문 근거 강조와 자료 보존을 구현했다.')
    row(340, '02', '바로 다음 검토', '지원 범위와 자료 관리 정책을 정하고 실패 보존·검증 사례를 함께 추가한다.')
    row(440, '03', '후속 구현', '일반 URL·관리자 인증·삭제·외부 공개는 아직 완료하지 않았다.')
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
        ('이전 스냅샷', '문서 8개 / 기존 문서 ID·원문·벡터 유지'),
        ('모델 비교', '모델 2개 전체 digest가 이전 manifest와 일치'),
    ]
    for index, (label, value) in enumerate(entries):
        y = 240 + index * 49
        text(68, y, label, 22, TEAL, True)
        text(300, y, value, 22)
    text(68, 614, '실행 경로: C:/workspace/AI_chatbot / 새 PC 안내: docs/NEW_PC_SETUP.md', 18, MUTED)
    c.showPage()

    base(8, '검증 종류와 주장할 수 있는 범위를 구분한다', '단위 검사·실제 모델·HTTP API·사용자 화면 확인')
    row(238, '01', '이번 코드 검사', '관련 Python 35개·모의 화면 33개 통과. 이전 전체 검사 134개와 구분한다.')
    row(336, '02', '실제 서버와 사용자 화면', '실제 질문3개·응답 재생3개·기존8파일 유지. 사용자는 강조·이동·초기화를 확인했다.')
    row(434, '03', '한계와 근거', '정해진 자료·질문·입력 사례에 한정한다. 일반 정확도·보안 수준으로 확대하지 않는다.')
    text(68, 544, '출처: Python 3.12 자료구조·제어 흐름 공식 문서 / 실제 실행 출력 / 사용자 웹 확인', 19, TEAL, True)
    text(68, 584, 'docs/evidence_navigation_verification_20261130.md · docs/ai_log.md · docs/tests.md', 18, MUTED)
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
