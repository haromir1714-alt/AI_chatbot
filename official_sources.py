"""지원하는 공식 문서 URL과 설명 문단 추출. 네트워크 대상은 고정한다."""
import hashlib
import re
import uuid
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from document_registry import get_document, list_documents
from knowledge_store import embed_texts, make_store, save_new_store, validate_store
from scripts.ingest_python_methods import (
    URL as PAGE_URL, SOURCE as LIST_SOURCE, ALLOWED_PAGES, download, download_page, register_document,
)

CONTROL_URL = 'https://docs.python.org/3.12/tutorial/controlflow.html'
SOURCES = {
    LIST_SOURCE: ('Python 3.12 list methods (공식 문서 발췌)', 'more-on-lists'),
    PAGE_URL + '#using-lists-as-stacks': ('Python 3.12 lists as stacks (공식 문서 발췌)', 'using-lists-as-stacks'),
    PAGE_URL + '#using-lists-as-queues': ('Python 3.12 lists as queues (공식 문서 발췌)', 'using-lists-as-queues'),
    CONTROL_URL + '#if-statements': ('Python 3.12 if statements (공식 문서 발췌)', 'if-statements'),
    CONTROL_URL + '#for-statements': ('Python 3.12 for statements (공식 문서 발췌)', 'for-statements'),
    CONTROL_URL + '#the-range-function': ('Python 3.12 range function (공식 문서 발췌)', 'the-range-function'),
}


def validate_url(value):
    """지원 목록의 주소만 정규화한다. DNS·다운로드 전에 호출한다."""
    if not isinstance(value, str) or len(value) > 2048:
        raise ValueError('지원하는 Python 공식 문서 URL을 입력해 주세요.')
    value = value.strip()
    if any(ord(char) < 33 or ord(char) == 127 for char in value) or '\\' in value or '%' in value:
        raise ValueError('URL에 허용되지 않은 문자가 있습니다.')
    try:
        parts = urlsplit(value)
        if (parts.scheme.lower() != 'https' or parts.netloc.lower() != 'docs.python.org'
                or parts.path not in ALLOWED_PAGES or parts.query):
            raise ValueError('지원 목록의 HTTPS 공식 문서 주소만 등록할 수 있습니다.')
        canonical = 'https://docs.python.org' + parts.path + '#' + parts.fragment
        if canonical not in SOURCES:
            raise ValueError('지원 목록의 설명 구간 중 하나를 선택해 주세요.')
        return canonical
    except (ValueError, TypeError):
        raise ValueError('지원 목록의 공식 문서 주소를 확인해 주세요.') from None


class SectionParagraphs(HTMLParser):
    """지정 section 안의 설명 p만 수집한다. 코드 예제·탐색·스크립트는 제외한다."""
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
    IGNORED = {'script', 'style', 'noscript', 'nav', 'pre', 'template', 'svg'}

    def __init__(self, section_id):
        super().__init__(convert_charrefs=True)
        self.section_id = section_id
        self.stack = []
        self.matches = 0
        self.closed_section = False
        self.paragraphs = []
        self.parts = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'section' and attrs.get('id') == self.section_id:
            self.matches += 1
        if not self.stack:
            if tag != 'section' or attrs.get('id') != self.section_id:
                return
        inherited = bool(self.stack and self.stack[-1][1])
        ignored = inherited or tag in self.IGNORED or 'headerlink' in attrs.get('class', '').split()
        if tag == 'p' and not ignored:
            if self.parts is not None:
                raise ValueError('Nested paragraph rejected.')
            self.parts = []
        if tag not in self.VOID:
            self.stack.append((tag, ignored))
        elif self.parts is not None and not ignored:
            self.parts.append(' ')

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if not self.stack or tag in self.VOID:
            return
        if self.stack[-1][0] != tag:
            raise ValueError('Malformed section HTML rejected.')
        _, ignored = self.stack.pop()
        if tag == 'p' and not ignored and self.parts is not None:
            text = re.sub(r'\s+', ' ', ''.join(self.parts)).strip()
            if text:
                self.paragraphs.append(text)
            self.parts = None
        if not self.stack:
            self.closed_section = True

    def handle_data(self, data):
        if self.stack and not self.stack[-1][1] and self.parts is not None:
            self.parts.append(data)

    def extract(self):
        if self.matches != 1 or self.stack or not self.closed_section or not self.paragraphs:
            raise ValueError('Expected one complete, nonempty official section.')
        text = '\n\n'.join(self.paragraphs)
        if len(text) > 20000:
            raise ValueError('Extracted section exceeds the text limit.')
        return text


def split_explanatory_text(text, limit=220):
    """문장·문단 경계를 우선하고 긴 문장은 단어 경계에서 분할한다."""
    chunks = []
    start = 0
    while start < len(text):
        while start < len(text) and text[start].isspace():
            start += 1
        if start == len(text):
            break
        end = min(start + limit, len(text))
        if end < len(text):
            window = text[start:end + 1]
            boundaries = [start + match.start() for match in re.finditer(r'(?<=[.!?])\s+|\n\n', window)]
            if boundaries:
                end = boundaries[-1]
            else:
                space = text.rfind(' ', start + 1, end + 1)
                if space > start:
                    end = space
        while end > start and text[end - 1].isspace():
            end -= 1
        chunks.append({'id': len(chunks) + 1, 'start': start, 'end': end, 'text': text[start:end]})
        start = end
    return chunks


def register_section(raw, source, data_root, embedder=embed_texts):
    source = validate_url(source)
    title, section_id = SOURCES[source]
    if source == LIST_SOURCE:
        return register_document(raw, data_root, embedder)
    parser = SectionParagraphs(section_id)
    parser.feed(raw.decode('utf-8-sig'))
    parser.close()
    text = parser.extract()
    digest = hashlib.sha256(text.encode('utf-8')).hexdigest()
    data_root = Path(data_root)
    for item in list_documents(data_root):
        if item['source'] == source:
            existing = get_document(data_root, item['id'])
            if existing['document']['sha256'] == digest:
                return item['id'], len(existing['chunks']), False
    # RAG 인용 검사의 240자 상한 안에서 원문 구간을 만든다.
    chunks = split_explanatory_text(text)
    if len(chunks) > 64:
        raise ValueError('Extract exceeds the chunk limit.')
    vectors = []
    for start in range(0, len(chunks), 8):
        vectors.extend(embedder([chunk['text'] for chunk in chunks[start:start + 8]]))
    store = make_store(text, title, source, chunks, vectors)
    store['document'].update({
        'fetch_url': source.split('#')[0], 'fetched_at': datetime.now(timezone.utc).isoformat(),
        'html_sha256': hashlib.sha256(raw).hexdigest(),
        'extraction_scope': section_id + ': explanatory paragraphs only; code examples excluded',
        'normalization': 'HTML whitespace normalized; offsets refer to extracted text',
    })
    validate_store(store)
    ident = uuid.uuid4().hex
    folder = data_root / ident
    folder.mkdir(parents=True, exist_ok=False)
    save_new_store(folder / 'store.json', store)
    return ident, len(chunks), True


def ingest_url(url, data_root):
    source = validate_url(url)
    # 지원 목록에서 검증한 고정 경로만 수집기에 전달한다.
    page = urlsplit(source).path
    raw = download() if source.startswith(PAGE_URL + '#') else download_page(page)
    ident, _, added = register_section(raw, source, data_root)
    store = get_document(data_root, ident)
    return {'status': 'registered' if added else 'reused',
            'document': {'id': ident, 'title': store['document']['title'],
                         'source': source, 'chunk_count': len(store['chunks'])}}
