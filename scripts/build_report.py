"""프로젝트 설명 PDF 작성 도구. ReportLab은 문서 제작에만 필요하다."""
import argparse
from html import escape
from pathlib import Path
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Flowable, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
FONT_DIR = Path('C:/Windows/Fonts')
pdfmetrics.registerFont(TTFont('Korean', str(FONT_DIR / 'malgun.ttf')))
pdfmetrics.registerFont(TTFont('KoreanBold', str(FONT_DIR / 'malgunbd.ttf')))
INK = colors.HexColor('#18243A')
BLUE = colors.HexColor('#3559CE')
MUTED = colors.HexColor('#66748B')
LINE = colors.HexColor('#E1E6EF')
BODY = ParagraphStyle('Body', fontName='Korean', fontSize=10, leading=17,
                      textColor=INK, wordWrap='CJK', spaceAfter=9)
TITLE = ParagraphStyle('Title', parent=BODY, fontName='KoreanBold',
                       fontSize=25, leading=34, spaceAfter=17)
H2 = ParagraphStyle('Section', parent=BODY, fontName='KoreanBold',
                    fontSize=15, leading=23, textColor=BLUE,
                    spaceBefore=14, spaceAfter=10, keepWithNext=True)
H3 = ParagraphStyle('Subsection', parent=H2, fontSize=11, leading=18,
                    spaceBefore=7, spaceAfter=6)
CELL = ParagraphStyle('Cell', parent=BODY, fontSize=9, leading=14, spaceAfter=0)


def paragraph(text, style=BODY):
    text = escape(text)
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    text = text.replace('`', '')
    return Paragraph(text, style)


class ProcessFlow(Flowable):
    """원문 저장과 질문 처리의 관계를 나타내는 벡터 도식."""
    def __init__(self):
        super().__init__()
        self.width = 170 * mm
        self.height = 135 * mm

    def draw(self):
        c = self.canv
        rows = [
            ('페이지 등록', '지원 주소의 본문을 가져옵니다. 메뉴·댓글 등은 제외합니다.'),
            ('설명 발췌와 저장', '본문을 작은 구간으로 나누고 원문·출처·벡터를 함께 저장합니다.'),
            ('선택 자료에서 검색', '질문도 벡터로 바꿔 선택한 문서 안에서 관련 구간을 찾습니다.'),
            ('모델의 근거 선택', '로컬 모델이 검색된 구간 중 근거로 사용할 ID를 선택합니다.'),
            ('원문 대조와 답변', '프로그램이 인용과 위치를 검증하고 원문·출처를 표시합니다.'),
        ]
        for i, (title, description) in enumerate(rows):
            y = self.height - (i + 1) * 25 * mm
            c.setFillColor(colors.HexColor('#F4F6FC'))
            c.setStrokeColor(LINE)
            c.roundRect(0, y, self.width, 21 * mm, 3 * mm, fill=1, stroke=1)
            c.setFillColor(BLUE)
            c.setFont('KoreanBold', 15)
            c.drawString(5 * mm, y + 12 * mm, f'{i + 1:02d}')
            p = paragraph(title, H3)
            p.wrapOn(c, 140 * mm, 20 * mm)
            p.drawOn(c, 20 * mm, y + 11 * mm)
            p = paragraph(description, CELL)
            p.wrapOn(c, 144 * mm, 20 * mm)
            p.drawOn(c, 20 * mm, y + 4 * mm)
            if i < len(rows) - 1:
                x = self.width / 2
                c.setStrokeColor(colors.HexColor('#A8B7DD'))
                c.line(x, y, x, y - 3 * mm)
                c.line(x, y - 3 * mm, x - 1 * mm, y - 2 * mm)
                c.line(x, y - 3 * mm, x + 1 * mm, y - 2 * mm)


def build(source, output):
    lines = source.read_text(encoding='utf-8').splitlines()
    date_match = re.search(r'\b(20\d{2})-(\d{2})-(\d{2})\b', '\n'.join(lines[:12]))
    report_date = '.'.join(date_match.groups()) if date_match else '작성일 미기록'
    story = []
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        if line.startswith('|'):
            rows = []
            while index < len(lines) and lines[index].strip().startswith('|'):
                row = [item.strip() for item in lines[index].strip().strip('|').split('|')]
                if not all(re.fullmatch(r'[-: ]+', item) for item in row):
                    rows.append([paragraph(item, CELL) for item in row])
                index += 1
            count = len(rows[0])
            ratios = {2: [48, 122], 3: [42, 85, 43], 4: [35, 70, 25, 40]}
            widths = [w * mm for w in ratios.get(count, [170 / count] * count)]
            table = Table(rows, colWidths=widths, repeatRows=1, hAlign='LEFT')
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#EDF1FC')),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 0), (-1, -1), 8),
                ('RIGHTPADDING', (0, 0), (-1, -1), 8),
                ('TOPPADDING', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                ('LINEBELOW', (0, 0), (-1, -1), .5, LINE),
            ]))
            story.extend([table, Spacer(1, 10)])
            continue
        if line == '<!-- pagebreak -->':
            story.append(PageBreak())
        elif line == '<!-- process-flow -->':
            story.extend([ProcessFlow(), Spacer(1, 5)])
        elif line.startswith('# '):
            story.append(paragraph(line[2:], TITLE))
        elif line.startswith('## '):
            story.append(paragraph(line[3:], H2))
        elif line.startswith('### '):
            story.append(paragraph(line[4:], H3))
        elif line:
            story.append(paragraph(line.removeprefix('- '), BODY))
        index += 1

    def footer(c, doc):
        c.setStrokeColor(LINE)
        c.line(20 * mm, 19 * mm, 190 * mm, 19 * mm)
        c.setFillColor(MUTED)
        c.setFont('Korean', 8)
        c.drawString(20 * mm, 13 * mm, f'커스텀 AI | 프로젝트 설명서 | {report_date}')
        c.drawRightString(190 * mm, 13 * mm, str(doc.page))

    doc = SimpleDocTemplate(str(output), pagesize=A4, leftMargin=20 * mm,
                            rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=25 * mm,
                            title=lines[0].removeprefix('# '),
                            author='작성자 미입력 / ChatGPT 작성 지원')
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print('REPORT_PDF:', output)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--source', type=Path, default=ROOT / 'docs/PROJECT_REPORT.md')
    cli.add_argument('--output', type=Path, default=ROOT / 'docs/PROJECT_REPORT.pdf')
    args = cli.parse_args()
    build(args.source, args.output)
