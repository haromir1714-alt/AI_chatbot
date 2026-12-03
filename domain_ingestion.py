"""허용 도메인의 정적 HTML 페이지 한 개를 발췌·저장한다. 링크를 순회하지 않는다."""
import hashlib
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.parse import urlsplit

from document_registry import get_document, list_documents
from domain_network import download_page, validate_page_url
from knowledge_store import embed_texts, make_store, save_document_store, validate_store
from official_sources import split_explanatory_text

KIND = 'allowed-domain-page-v1'
SCOPE = 'Static article/main/body text; navigation, scripts, code blocks and comments excluded'


class PageExtractionError(ValueError):
    """검증된 본문 추출 실패 사유를 화면에 전달한다."""


class PageText(HTMLParser):
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
    IGNORED = {'script', 'style', 'noscript', 'nav', 'footer', 'header', 'aside', 'form', 'pre',
               'template', 'svg', 'canvas', 'iframe', 'button'}
    BLOCK = {'p', 'div', 'section', 'article', 'main', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
             'li', 'ul', 'ol', 'dl', 'dt', 'dd', 'table', 'tr', 'blockquote', 'pre', 'hr'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.candidates, self.active, self.title = [], [], [], []

    def flush(self):
        for candidate in self.active:
            text = re.sub(r'\s+', ' ', ''.join(candidate['buffer'])).strip()
            if text:
                candidate['blocks'].append(text)
            candidate['buffer'].clear()

    def handle_starttag(self, tag, attributes):
        attributes = dict(attributes)
        classes = (attributes.get('class') or '').split()
        style = re.sub(r'\s+', '', (attributes.get('style') or '').lower())
        ignored = (bool(self.stack and self.stack[-1][1]) or tag in self.IGNORED
                   or 'hidden' in attributes or (attributes.get('aria-hidden') or '').lower() == 'true'
                   or 'display:none' in style or 'visibility:hidden' in style
                   or any(name in {'headerlink', 'comments', 'tasks', 'toc', 'table-of-contents'}
                          or name.startswith(('comments__', 'tasks__')) for name in classes)
                   or attributes.get('id') in {'comments', 'tasks'})
        if tag in self.BLOCK:
            self.flush()
        priority = 3 if tag == 'article' else 2 if tag == 'main' or attributes.get('role') == 'main' else 1 if tag == 'body' else 0
        if priority and not ignored:
            candidate = {'priority': priority, 'depth': len(self.stack), 'blocks': [], 'buffer': [], 'closed': False,
                         'region_id': len(self.candidates),
                         'parent_ids': tuple(item['region_id'] for item in self.active)}
            self.candidates.append(candidate)
            self.active.append(candidate)
        if tag not in self.VOID:
            self.stack.append((tag, ignored))
        elif tag == 'br' and not ignored:
            for candidate in self.active:
                candidate['buffer'].append(' ')

    def handle_startendtag(self, tag, attributes):
        self.handle_starttag(tag, attributes)
        if tag not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        indexes = [i for i, item in enumerate(self.stack) if item[0] == tag]
        if not indexes:
            return
        index = indexes[-1]
        if tag in self.BLOCK or any(candidate['depth'] >= index for candidate in self.active):
            self.flush()
        for candidate in self.active:
            if candidate['depth'] >= index:
                candidate['closed'] = True
        self.active = [candidate for candidate in self.active if candidate['depth'] < index]
        del self.stack[index:]

    def handle_data(self, data):
        if not self.stack or self.stack[-1][1]:
            return
        if self.stack[-1][0] == 'title':
            self.title.append(data)
        for candidate in self.active:
            candidate['buffer'].append(data)

    def extract(self):
        if not self.candidates:
            raise PageExtractionError('본문 영역을 찾지 못했습니다.')
        priority = max(candidate['priority'] for candidate in self.candidates)
        winners = [candidate for candidate in self.candidates if candidate['priority'] == priority]
        if priority == 3 and len(winners) > 1:
            mains = [candidate for candidate in self.candidates if candidate['priority'] == 2]
            if (len(mains) == 1 and mains[0]['closed']
                    and all(candidate['closed'] and mains[0]['region_id'] in candidate['parent_ids']
                            for candidate in winners)):
                priority, winners = 2, mains
        if len(winners) != 1 or not winners[0]['closed']:
            raise PageExtractionError('하나의 완성된 본문 영역을 확인하지 못했습니다. 개별 설명 페이지를 입력해 주세요.')
        text = '\n\n'.join(winners[0]['blocks'])
        if not 80 <= len(text) <= 20000:
            raise PageExtractionError('본문 길이는80~20000자 범위여야 합니다.')
        title = re.sub(r'\s+', ' ', ''.join(self.title)).strip()[:200]
        return title, text, {3: 'article', 2: 'main', 1: 'body'}[priority]


def extract_page(raw):
    parser = PageText()
    parser.feed(raw.decode('utf-8-sig'))
    parser.close()
    return parser.extract()


def register_page(raw, source, data_root, allowed_domains, embedder=embed_texts):
    source = validate_page_url(source, allowed_domains)
    title, text, region = extract_page(raw)
    title = title or urlsplit(source).hostname + urlsplit(source).path
    digest = hashlib.sha256(text.encode('utf-8')).hexdigest()
    for item in list_documents(data_root):
        if item['source'] == source:
            existing = get_document(data_root, item['id'])
            if existing['document']['sha256'] == digest:
                return {'status': 'reused', 'document': item}
    chunks = split_explanatory_text(text)
    if len(chunks) > 128:
        raise PageExtractionError('본문 검색 구간 수가 상한을 초과했습니다. 더 짧은 설명 페이지를 입력해 주세요.')
    vectors = []
    for start in range(0, len(chunks), 8):
        vectors.extend(embedder([chunk['text'] for chunk in chunks[start:start + 8]]))
    store = make_store(text, title, source, chunks, vectors)
    store['document'].update({'ingestion_kind': KIND, 'fetch_url': source,
        'fetched_at': datetime.now(timezone.utc).isoformat(), 'html_sha256': hashlib.sha256(raw).hexdigest(),
        'extraction_scope': SCOPE, 'content_region': region,
        'normalization': 'HTML whitespace normalized; offsets refer to extracted text'})
    validate_store(store)
    ident = save_document_store(data_root, store)
    return {'status': 'registered', 'document': {'id': ident, 'title': title, 'source': source,
                                               'chunk_count': len(chunks)}}


def ingest_page(url, data_root, allowed_domains):
    source = validate_page_url(url, allowed_domains)
    if urlsplit(source).hostname == 'ko.javascript.info' and urlsplit(source).path == '/':
        raise ValueError('사이트 첫 화면은 목차입니다. /intro 같은 개별 강의 페이지를 입력해 주세요.')
    return register_page(download_page(source, allowed_domains), source, data_root, allowed_domains)
