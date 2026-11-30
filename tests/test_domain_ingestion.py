"""허용 도메인 수집의 URL·DNS·TLS·robots·본문·저장 경계를 모의 제공자로 검사한다."""
import hashlib
import http.client
import json
from pathlib import Path
import socket
import ssl
import tempfile
import threading
import time
import unittest
from unittest.mock import Mock, patch

import domain_network as network
from domain_ingestion import extract_page, register_page, ingest_page, KIND
from document_registry import list_documents, get_document
from main import Handler, LocalServer

HOST = 'ko.javascript.info'
URL = 'https://' + HOST + '/intro'
TEXT = '시험용 강의의 설명 문장입니다. 실제 사이트 내용이 아닌 수집·저장 검증용 자료입니다. ' * 4


def html(text=TEXT):
    return ('<html><head><title>시험 강의</title></head><body><nav>제외 탐색</nav>'
            '<main><p>본문 밖 설명</p><article><h1>시험 제목</h1><p>' + text + '<code>inline()</code></p>'
            '<script>제외 스크립트</script><pre>제외 코드</pre><aside>제외 사이드바</aside>'
            '<div class="comments"><p>제외 댓글</p></div><p hidden>제외 숨김</p>'
            '</article></main><footer>제외 바닥글</footer></body></html>').encode()


class DomainTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.embed = Mock(side_effect=lambda texts: [[1.] + [0.] * 1023 for _ in texts])

    def test_policy_file_and_exact_domain_normalization(self):
        path = self.root / 'allowed_domains.json'
        self.assertEqual(network.load_domains(path), ())
        path.write_text(json.dumps({'version': 1, 'domains': ['KO.JAVASCRIPT.INFO']}))
        self.assertEqual(network.load_domains(path), (HOST,))
        for data in [{'version': 1, 'domains': [HOST, HOST]}, {'version': 1, 'domains': ['*.javascript.info']},
                     {'version': 1, 'domains': ['https://' + HOST]}, {'version': 1, 'domains': ['127.0.0.1']},
                     {'version': 2, 'domains': [HOST]}, {'version': 1, 'domains': [HOST], 'extra': 1}]:
            path.write_text(json.dumps(data))
            with self.subTest(data=data), self.assertRaises(ValueError):
                network.load_domains(path)

    def test_url_accepts_exact_host_and_rejects_alternate_targets_before_download(self):
        self.assertEqual(network.validate_page_url('  HTTPS://KO.JAVASCRIPT.INFO/intro  ', [HOST]), URL)
        invalid = ['http://' + HOST + '/intro', 'https://javascript.info/intro',
                   'https://evil.' + HOST + '/intro', URL.replace(HOST, HOST + '.evil.example'),
                   URL.replace(HOST, HOST + ':443'), URL.replace(HOST, 'user@' + HOST),
                   URL.replace(HOST, '127.0.0.1'), URL.replace(HOST, '[::1]'),
                   URL + '?search=x', URL + '#title', URL + '%20', URL + '\x00',
                   URL.replace('/intro', '/한글'), URL.replace(HOST, HOST + '.'), None, [], True]
        with patch('domain_ingestion.download_page') as download:
            for value in invalid:
                with self.subTest(value=value), self.assertRaises(ValueError):
                    ingest_page(value, self.root, [HOST])
            download.assert_not_called()

    def test_private_or_mixed_dns_is_rejected_before_fetch(self):
        for addresses in [['127.0.0.1'], ['8.8.8.8', '10.0.0.1'], ['::1'], ['fe80::1'],
                          ['8.8.8.8', '::ffff:127.0.0.1'], ['224.0.0.1']]:
            records = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (address, 443)) for address in addresses]
            with self.subTest(addresses=addresses), patch.object(network.socket, 'getaddrinfo', return_value=records), \
                    patch.object(network, 'fetch') as fetch:
                with self.assertRaises(ValueError):
                    network.download_page(URL, [HOST])
                fetch.assert_not_called()

    def test_pinned_socket_keeps_tls_hostname_and_does_not_resolve_it_again(self):
        context = ssl.create_default_context()
        raw = Mock()
        wrapped = Mock()
        with patch.object(network.socket, 'socket', return_value=raw), \
                patch.object(network.socket, 'getaddrinfo') as resolve, \
                patch.object(context, 'wrap_socket', return_value=wrapped) as wrap:
            connection = network.PinnedHTTPS(HOST, '8.8.8.8', context, 2)
            connection.connect()
            raw.connect.assert_called_once_with(('8.8.8.8', 443))
            self.assertEqual(wrap.call_args.kwargs['server_hostname'], HOST)
            resolve.assert_not_called()
            connection.close()

    def test_response_redirect_encoding_type_and_size_guards(self):
        for status, headers, body in [
            (302, {'Content-Type': 'text/html'}, b''),
            (200, {'Content-Type': 'application/pdf'}, b''),
            (200, {'Content-Type': 'text/html', 'Content-Encoding': 'gzip'}, b''),
            (200, {'Content-Type': 'text/html', 'Content-Length': '101'}, b''),
            (200, {'Content-Type': 'text/html'}, b'x' * 101)]:
            response = Mock(status=status)
            response.getheader.side_effect = lambda name, default='', h=headers: h.get(name, default)
            response.read.side_effect = [body, b'']
            connection = Mock()
            connection.getresponse.return_value = response
            with self.subTest(status=status, headers=headers), patch.object(network, 'PinnedHTTPS', return_value=connection):
                with self.assertRaises(ValueError):
                    network.fetch(HOST, '/intro', ['8.8.8.8'], object(), time.monotonic() + 30, 100, {'text/html'})
            connection.close.assert_called_once()

    def test_robots_denial_stops_before_page_and_missing_robots_is_explicit(self):
        records = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8', 443))]
        with patch.object(network.socket, 'getaddrinfo', return_value=records), \
                patch.object(network, 'fetch', return_value=b'User-agent: *\nDisallow: /') as fetch:
            with self.assertRaisesRegex(ValueError, 'robots'):
                network.download_page(URL, [HOST])
            self.assertEqual(fetch.call_count, 1)
        for status, permitted in [(404, True), (410, True), (403, False), (500, False), (302, False)]:
            connection = Mock()
            connection.getresponse.return_value = Mock(status=status)
            with patch.object(network, 'PinnedHTTPS', return_value=connection):
                if permitted:
                    self.assertEqual(network.fetch(HOST, '/robots.txt', ['8.8.8.8'], object(),
                        time.monotonic() + 30, 100, {'text/plain'}, robots=True), b'')
                else:
                    with self.assertRaises(ValueError):
                        network.fetch(HOST, '/robots.txt', ['8.8.8.8'], object(),
                            time.monotonic() + 30, 100, {'text/plain'}, robots=True)

    def test_certificate_failure_is_not_retried(self):
        connection = Mock()
        connection.request.side_effect = ssl.SSLCertVerificationError('certificate failure')
        with patch.object(network, 'PinnedHTTPS', return_value=connection) as constructor:
            with self.assertRaises(ssl.SSLCertVerificationError):
                network.fetch(HOST, '/', ['8.8.8.8', '1.1.1.1'], object(), time.monotonic() + 30, 100, {'text/html'})
            self.assertEqual(constructor.call_count, 1)

    def test_article_priority_and_unwanted_elements_exclusion(self):
        title, text, region = extract_page(html())
        self.assertEqual(title, '시험 강의')
        self.assertEqual(region, 'article')
        self.assertNotIn('제외', text)
        self.assertNotIn('본문 밖', text)
        self.assertIn('inline()', text)

    def test_main_role_and_body_fallback_and_invalid_regions(self):
        for start, end, expected in [('<body><div role="main">', '</div></body>', 'main'),
                                      ('<body>', '</body>', 'body')]:
            self.assertEqual(extract_page((start + '<p>' + TEXT + '</p>' + end).encode())[2], expected)
        for raw in [b'<p>no region</p>', b'<body><article><p>short</p></article></body>',
                    ('<body><article><p>' + TEXT).encode(),
                    ('<body>' + ('<article><p>' + TEXT + '</p></article>') * 2 + '</body>').encode(),
                    ('<body><p>' + TEXT * 200 + '</p></body>').encode()]:
            with self.subTest(raw=raw[:50]), self.assertRaises(ValueError):
                extract_page(raw)

    def test_register_reuse_and_changed_version_preserve_old_bytes(self):
        first = register_page(html(), URL, self.root, [HOST], self.embed)
        ident = first['document']['id']
        path = self.root / ident / 'store.json'
        before = path.read_bytes()
        self.assertEqual(get_document(self.root, ident)['document']['ingestion_kind'], KIND)
        no_embed = Mock(side_effect=AssertionError('Duplicate must reuse vectors'))
        self.assertEqual(register_page(html(), URL, self.root, [HOST], no_embed)['status'], 'reused')
        second = register_page(html(TEXT + ' 변경된 설명입니다.'), URL, self.root, [HOST], self.embed)
        self.assertNotEqual(second['document']['id'], ident)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(len(list_documents(self.root)), 2)
        no_embed.assert_not_called()

    def test_embedding_and_publish_failures_create_no_visible_document(self):
        for embedder in [Mock(side_effect=OSError('embedding unavailable')), Mock(return_value=[[1.]])]:
            with self.assertRaises((OSError, ValueError)):
                register_page(html(), URL, self.root, [HOST], embedder)
            self.assertEqual(list(self.root.iterdir()), [])
        with patch('knowledge_store._publish_new_file', side_effect=OSError('write failure')):
            with self.assertRaises(OSError):
                register_page(html(), URL, self.root, [HOST], self.embed)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_index_is_not_registered_as_an_entire_site(self):
        with patch('domain_ingestion.download_page') as download:
            with self.assertRaisesRegex(ValueError, '목차'):
                ingest_page('https://' + HOST + '/', self.root, [HOST])
            download.assert_not_called()


class DomainAPITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.embed = lambda texts: [[1.] + [0.] * 1023 for _ in texts]
        self.provider = Mock(side_effect=lambda url, root, domains: register_page(html(), url, root, domains, self.embed))
        self.logging = patch.object(Handler, 'log_message', lambda *args: None)
        self.logging.start()
        self.server = LocalServer(('127.0.0.1', 0), data_root=self.root, domain_ingest_call=self.provider,
                                  allowed_domains=[HOST])
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join(timeout=2)
        self.logging.stop(); self.temp.cleanup()

    def request(self, method='POST', path='/api/documents/import-domain-url', data=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_address[1], timeout=5)
        try:
            connection.request(method, path, None if method == 'GET' else json.dumps(data).encode(),
                               {'Content-Type': 'application/json', **(headers or {})})
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def test_policy_and_register_reuse(self):
        status, policy = self.request('GET', '/api/allowed-domains')
        self.assertEqual((status, policy['domains'], policy['max_pages_per_request']), (200, [HOST], 1))
        status, first = self.request(data={'url': URL})
        self.assertEqual(status, 201)
        status, second = self.request(data={'url': URL})
        self.assertEqual(status, 200)
        self.assertEqual(first['document'], second['document'])
        self.assertEqual(len(list_documents(self.root)), 1)

    def test_invalid_requests_and_origins_never_call_provider(self):
        for data in [{}, [], None, {'url': URL, 'extra': True}, {'url': 'https://example.com'},
                     {'url': 'https://' + HOST + '/'}]:
            self.assertEqual(self.request(data=data)[0], 422)
        self.assertEqual(self.request(data={'url': URL}, headers={'Origin': 'https://evil.example'})[0], 403)
        self.assertEqual(self.request(data={'url': URL}, path='/api/documents/import-domain-url?x=1')[0], 422)
        self.provider.assert_not_called()

    def test_shared_lock_and_error_recovery(self):
        self.server.model_lock.acquire()
        try:
            self.assertEqual(self.request(data={'url': URL})[0], 409)
            self.provider.assert_not_called()
        finally:
            self.server.model_lock.release()
        for error, expected in [(OSError('private detail'), 503), (TimeoutError('private detail'), 504),
                                (ValueError('private detail'), 502)]:
            self.provider.side_effect = error
            status, data = self.request(data={'url': URL})
            self.assertEqual(status, expected)
            self.assertNotIn('private detail', str(data))
            self.assertFalse(self.server.model_lock.locked())


if __name__ == '__main__':
    unittest.main()
