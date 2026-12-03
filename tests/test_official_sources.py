"""URL 제한·문단 추출·저장 보존과 실제 HTTP 경계를 모의 제공자로 검사한다."""
import hashlib
import http.client
import json
import socket
import ssl
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from document_registry import get_document, list_documents
from main import Handler, LocalServer
from official_sources import PAGE_URL, LIST_SOURCE, SOURCES, SectionParagraphs, ingest_url, register_section, validate_url, split_explanatory_text
from tests.test_official_ingestion import html_document
from scripts import ingest_python_methods as collector

STACK = PAGE_URL + '#using-lists-as-stacks'
QUEUE = PAGE_URL + '#using-lists-as-queues'


def section_html(text='The last element added is retrieved first. Use append() and pop().'):
    return ('<html><nav><p>Outside navigation</p></nav>'
            '<section id="using-lists-as-stacks"><h3>Heading<a class="headerlink">¶</a></h3>'
            '<p>' + text + ' <code>inline()</code> &amp; details.</p>'
            '<pre><p>Excluded example</p></pre><script>Excluded script</script>'
            '<nav><p>Excluded navigation</p></nav></section>'
            '<section id="using-lists-as-queues"><p>Queue uses collections.deque.</p></section></html>').encode()


class OfficialSourcesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.embed = Mock(side_effect=lambda texts: [[1.] + [0.] * 1023 for _ in texts])

    def tearDown(self):
        self.temp.cleanup()

    def hashes(self):
        return {p.relative_to(self.root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.root.rglob('store.json')}

    def test_allowed_urls_are_canonicalized(self):
        for url in SOURCES:
            self.assertEqual(validate_url('  ' + url + '  '), url)
            self.assertEqual(validate_url(url.replace('docs.python.org', 'DOCS.PYTHON.ORG')), url)

    def test_unsupported_urls_rejected_before_download(self):
        invalid = [None, True, 3, [], {}, '', 'x' * 2049, PAGE_URL, PAGE_URL + '#unknown',
                   STACK.replace('https:', 'http:'), STACK.replace('docs.python.org', '127.0.0.1'),
                   STACK.replace('docs.python.org', 'docs.python.org.evil.example'),
                   STACK.replace('docs.python.org', 'docs.python.org@evil.example'),
                   STACK.replace('docs.python.org', 'user@docs.python.org'),
                   STACK.replace('docs.python.org', 'docs.python.org:443'),
                   STACK.replace('docs.python.org', '[::1]'),
                   STACK.replace('/3.12/', '/3.13/'), STACK.replace('/3.12/', '/3.12/../3.12/'),
                   STACK.replace('/3.12/', '/%33.12/'), STACK.replace('#', '?x=1#'),
                   STACK.replace('python.org/', 'python.org\\'), STACK.replace('python.org', 'python.\norg'),
                   STACK + '\x00', STACK + '%20', STACK + ' other']
        with patch('official_sources.download') as downloader:
            for url in invalid:
                with self.subTest(url=url), self.assertRaises(ValueError):
                    ingest_url(url, self.root)
            downloader.assert_not_called()
        self.assertEqual(self.hashes(), {})

    def test_paragraph_only_extraction_and_correct_scope(self):
        ident, _, added = register_section(section_html(), STACK, self.root, self.embed)
        self.assertTrue(added)
        store = get_document(self.root, ident)
        text = store['document']['text']
        self.assertIn('inline() & details.', text)
        self.assertNotIn('Excluded', text)
        self.assertNotIn('Queue uses', text)
        self.assertNotIn('Outside', text)
        self.assertEqual(store['document']['source'], STACK)
        self.assertEqual(store['document']['fetch_url'], PAGE_URL)
        for chunk in store['chunks']:
            self.assertEqual(text[chunk['start']:chunk['end']], chunk['text'])

    def test_incremental_parser_and_nested_sections(self):
        parser = SectionParagraphs('target')
        html = '<section id="target"><p>A<br>B</p><section><p>C</p></section></section>'
        for char in html:
            parser.feed(char)
        parser.close()
        self.assertEqual(parser.extract(), 'A B\n\nC')

    def test_missing_empty_duplicate_truncated_malformed_and_oversized_rejected(self):
        target = 'using-lists-as-stacks'
        invalid = ['<p>Missing</p>', f'<section id="{target}"><pre>Only code</pre></section>',
                   f'<section id="{target}"><p>Partial</p>',
                   f'<section id="{target}"><p>Bad</section>',
                   (f'<section id="{target}"><p>Duplicate</p></section>') * 2,
                   f'<section id="{target}"><section id="{target}"><p>Duplicate</p></section></section>',
                   f'<section id="{target}"><p>' + 'x' * 20001 + '</p></section>']
        for html in invalid:
            with self.subTest(html=html[:60]), self.assertRaises(ValueError):
                register_section(html.encode(), STACK, self.root, self.embed)
        self.embed.assert_not_called()
        self.assertEqual(self.hashes(), {})

    def test_reuse_preserves_id_vectors_bytes_and_does_not_embed(self):
        first = register_section(section_html(), STACK, self.root, self.embed)
        before = self.hashes()
        self.embed.reset_mock()
        second = register_section(section_html(), STACK, self.root, self.embed)
        self.assertEqual(first[:2], second[:2])
        self.assertFalse(second[2])
        self.embed.assert_not_called()
        self.assertEqual(self.hashes(), before)

    def test_long_paragraph_chunks_fit_existing_quote_limit(self):
        ident, _, _ = register_section(section_html('Long paragraph. ' * 50), STACK, self.root, self.embed)
        store = get_document(self.root, ident)
        self.assertTrue(all(len(chunk['text']) <= 220 for chunk in store['chunks']))

    def test_sentence_and_word_boundaries_preserve_offsets_and_coverage(self):
        text = 'First complete sentence. ' + 'Another full sentence. ' * 15 + '\n\n' + 'word ' * 100
        chunks = split_explanatory_text(text)
        for chunk in chunks:
            self.assertEqual(text[chunk['start']:chunk['end']], chunk['text'])
            self.assertLessEqual(len(chunk['text']), 220)
            self.assertTrue(chunk['end'] == len(text) or text[chunk['end']].isspace())
        self.assertEqual(' '.join(c['text'] for c in chunks).split(), text.split())
        self.assertTrue(chunks[0]['text'].endswith('.'))

    def test_separate_sections_and_changed_content_preserve_old_versions(self):
        original = register_section(section_html(), STACK, self.root, self.embed)[0]
        original_hash = self.hashes()
        queue = register_section(section_html(), QUEUE, self.root, self.embed)[0]
        changed = register_section(section_html('Changed stack description.'), STACK, self.root, self.embed)[0]
        self.assertEqual(len({original, queue, changed}), 3)
        self.assertEqual(len(list_documents(self.root)), 3)
        self.assertEqual(self.hashes()[original + '/store.json'], original_hash[original + '/store.json'])

    def test_embedding_failure_or_invalid_vectors_write_nothing(self):
        register_section(section_html(), STACK, self.root, self.embed)
        before = self.hashes()
        for embedder in [Mock(side_effect=OSError('Unavailable')), Mock(return_value=[[1.]])]:
            with self.subTest(embedder=embedder), self.assertRaises((OSError, ValueError)):
                register_section(section_html(), QUEUE, self.root, embedder)
            self.assertEqual(self.hashes(), before)

    def test_list_source_reuses_original_extractor(self):
        ident, count, _ = register_section(html_document(), LIST_SOURCE, self.root, self.embed)
        store = get_document(self.root, ident)
        self.assertEqual(store['document']['source'], LIST_SOURCE)
        self.assertIn('list.append', store['document']['text'])
        self.assertGreater(count, 0)

    def test_network_target_is_fixed_for_all_supported_fragments(self):
        with patch('official_sources.download', return_value=section_html()) as downloader, \
             patch('official_sources.register_section', side_effect=lambda raw, source, root:
                   register_section(raw, source, root, self.embed)):
            result = ingest_url(STACK, self.root)
            self.assertEqual(result['document']['source'], STACK)
            downloader.assert_called_once_with()


class URLAPItests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.embed = Mock(side_effect=lambda texts: [[1.] + [0.] * 1023 for _ in texts])
        self.provider = Mock(side_effect=self.register)
        self.log = patch.object(Handler, 'log_message', lambda *args: None)
        self.log.start()
        self.server = LocalServer(('127.0.0.1', 0), data_root=self.root, url_ingest_call=self.provider)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def register(self, source, root):
        ident, count, added = register_section(section_html(), source, root, self.embed)
        return {'status': 'registered' if added else 'reused',
                'document': {'id': ident, 'title': SOURCES[source][0], 'source': source, 'chunk_count': count}}

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.log.stop()
        self.temp.cleanup()

    def request(self, data=None, path='/api/documents/import-url', headers=None, method='POST'):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_address[1], timeout=8)
        try:
            conn.request(method, path, body=json.dumps(data).encode() if method == 'POST' else None,
                         headers={'Content-Type': 'application/json', **(headers or {})})
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def test_register_and_reuse(self):
        status, first = self.request({'url': STACK})
        self.assertEqual(status, 201)
        status, second = self.request({'url': STACK})
        self.assertEqual(status, 200)
        self.assertEqual(second['status'], 'reused')
        self.assertEqual(first['document'], second['document'])
        self.assertEqual(set(first['document']), {'id', 'title', 'source', 'chunk_count'})

    def test_invalid_payload_and_target_rejected_before_provider(self):
        for body in [None, [], {}, {'url': QUEUE, 'extra': True}, {'url': 1}, {'url': 'http://127.0.0.1'}]:
            with self.subTest(body=body):
                self.assertEqual(self.request(body)[0], 422)
        self.assertEqual(self.request({'url': STACK}, path='/api/documents/import-url?url=x')[0], 422)
        self.provider.assert_not_called()

    def test_common_guards_apply_before_provider(self):
        for headers, status in [({'Origin': 'https://evil.example'}, 403),
                                ({'Host': 'evil.example'}, 400), ({'Content-Type': 'text/plain'}, 415)]:
            self.assertEqual(self.request({'url': STACK}, headers=headers)[0], status)
        self.provider.assert_not_called()

    def test_shared_lock_rejects_and_recovers(self):
        self.server.model_lock.acquire()
        try:
            self.assertEqual(self.request({'url': STACK})[0], 409)
            self.provider.assert_not_called()
        finally:
            self.server.model_lock.release()
        self.assertEqual(self.request({'url': STACK})[0], 201)

    def test_error_is_sanitized_and_unlocks(self):
        for error, status in [(TimeoutError('private'), 504), (OSError('private'), 503),
                              (ValueError('private'), 502), (RuntimeError('private'), 502)]:
            self.provider.side_effect = error
            result_status, data = self.request({'url': STACK})
            self.assertEqual(result_status, status)
            self.assertNotIn('private', str(data))
            self.assertFalse(self.server.model_lock.locked())
        self.assertEqual(list_documents(self.root), [])

    def test_legacy_catalog_and_domain_only_registration_ui(self):
        status, data = self.request(path='/api/supported-sources', method='GET')
        self.assertEqual(status, 200)
        self.assertEqual({item['url'] for item in data['sources']}, set(SOURCES))
        html = (Path(__file__).resolve().parents[1] / 'static/index.html').read_text(encoding='utf-8')
        for item in data['sources']:
            self.assertEqual(set(item), {'url', 'title'})
            self.assertEqual(validate_url(item['url']), item['url'])
            self.assertEqual(item['title'], SOURCES[item['url']][0])
        self.assertNotIn('id="source-choice"', html)
        self.assertNotIn('id="register-python"', html)
        for ident in ['add-domain', 'domain-url', 'register-domain', 'catalog-domain']:
            self.assertIn('id="' + ident + '"', html)
        self.assertEqual(self.request(path='/api/documents/import-url', method='GET')[0], 404)


class DownloadGuardTests(unittest.TestCase):
    def test_private_dns_rejected_before_any_fetch(self):
        records = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('127.0.0.1', 443))]
        with patch.object(collector.socket, 'getaddrinfo', return_value=records), \
             patch.object(collector, 'fetch') as fetch:
            with self.assertRaisesRegex(RuntimeError, 'Non-public'):
                collector.download()
            fetch.assert_not_called()

    def test_robots_denial_prevents_page_fetch(self):
        records = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8', 443))]
        with patch.object(collector.socket, 'getaddrinfo', return_value=records), \
             patch.object(collector, 'fetch', return_value=b'User-agent: *\nDisallow: /\n') as fetch:
            with self.assertRaisesRegex(RuntimeError, 'robots.txt'):
                collector.download()
            self.assertEqual(fetch.call_count, 1)
            self.assertEqual(fetch.call_args.args[0], '/robots.txt')

    def test_response_guards_reject_redirect_compression_media_and_size(self):
        for status, headers, body in [
            (302, {'Content-Type': 'text/html'}, b''),
            (200, {'Content-Type': 'application/pdf'}, b''),
            (200, {'Content-Type': 'text/html', 'Content-Encoding': 'gzip'}, b''),
            (200, {'Content-Type': 'text/html', 'Content-Length': '101'}, b''),
            (200, {'Content-Type': 'text/html'}, b'x' * 101),
        ]:
            with self.subTest(status=status, headers=headers):
                response = Mock(status=status)
                response.getheader.side_effect = lambda name, default='', values=headers: values.get(name, default)
                response.read.return_value = body
                connection = Mock()
                connection.getresponse.return_value = response
                with patch.object(collector, 'PinnedHTTPS', return_value=connection):
                    with self.assertRaises(ValueError):
                        collector.fetch('/fixed', 100, {'text/html'}, ['8.8.8.8'], object())
                connection.close.assert_called_once()

    def test_certificate_failure_is_not_retried(self):
        connection = Mock()
        connection.request.side_effect = ssl.SSLCertVerificationError('certificate failure')
        with patch.object(collector, 'PinnedHTTPS', return_value=connection) as constructor:
            with self.assertRaises(ssl.SSLCertVerificationError):
                collector.fetch('/fixed', 100, {'text/html'}, ['8.8.8.8', '1.1.1.1'], object())
            self.assertEqual(constructor.call_count, 1)
        connection.close.assert_called_once()


if __name__ == '__main__':
    unittest.main()
