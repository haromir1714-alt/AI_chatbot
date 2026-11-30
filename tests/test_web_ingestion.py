"""실제 HTTP 등록 API와 모의 다운로드·임베딩으로 동작과 실패 보존을 검사한다."""
import hashlib
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from document_registry import list_documents
from main import Handler, LocalServer
from scripts.ingest_python_methods import register_document, SOURCE
from tests.test_official_ingestion import html_document


class WebIngestionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.embed = Mock(side_effect=lambda texts: [[1.0] + [0.0] * 1023 for _ in texts])
        self.download = Mock(return_value=html_document())
        self.download_patch = patch('main.download_python', self.download)
        self.registration_patch = patch('main.register_python', side_effect=lambda raw, root:
                                        register_document(raw, root, self.embed))
        self.log_patch = patch.object(Handler, 'log_message', lambda *args: None)
        self.download_patch.start()
        self.registration_patch.start()
        self.log_patch.start()
        self.rag = Mock(return_value={'status': 'insufficient', 'answer': 'No evidence', 'sources': []})
        self.server = LocalServer(('127.0.0.1', 0), data_root=self.root, rag_call=self.rag)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.download_patch.stop()
        self.registration_patch.stop()
        self.log_patch.stop()
        self.temp.cleanup()

    def request(self, data=None, raw=None, headers=None, path='/api/documents/import-python', method='POST'):
        body = raw if raw is not None else json.dumps({} if data is None else data).encode('utf-8')
        values = {'Content-Type': 'application/json'}
        values.update(headers or {})
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_address[1], timeout=8)
        try:
            connection.request(method, path, body=None if method == 'GET' else body, headers=values)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def hashes(self):
        return {p.parent.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.root.glob('*/store.json')}

    def test_register_then_reuse_returns_public_metadata(self):
        status, first = self.request()
        self.assertEqual(status, 201)
        self.assertEqual(first['status'], 'registered')
        self.assertEqual(set(first['document']), {'id', 'title', 'source', 'chunk_count'})
        self.assertEqual(first['document']['source'], SOURCE)
        self.assertEqual(len(list_documents(self.root)), 1)
        before = self.hashes()
        self.embed.reset_mock()
        status, second = self.request()
        self.assertEqual(status, 200)
        self.assertEqual(second['status'], 'reused')
        self.assertEqual(second['document'], first['document'])
        self.embed.assert_not_called()
        self.assertEqual(self.hashes(), before)
        self.assertEqual(self.download.call_count, 2)
        self.download.assert_called_with()

    def test_custom_url_and_nonempty_payloads_rejected(self):
        for body in [b'[]', b'null', b'false', b'1', b'{"url":"http://127.0.0.1"}',
                     b'{"source":"https://docs.python.org"}']:
            with self.subTest(body=body):
                self.assertEqual(self.request(raw=body)[0], 422)
        self.assertEqual(self.request(path='/api/documents/import-python?url=http://127.0.0.1')[0], 422)
        self.download.assert_not_called()

    def test_common_request_guards_before_downloading(self):
        for body, headers, expected in [(b'{', {}, 400), (b'{}', {'Content-Type': 'text/plain'}, 415),
                                         (b'', {}, 413), (b'x' * 16385, {}, 413)]:
            with self.subTest(expected=expected, headers=headers):
                self.assertEqual(self.request(raw=body, headers=headers)[0], expected)
        self.download.assert_not_called()

    def test_foreign_origin_and_host_rejected(self):
        self.assertEqual(self.request(headers={'Origin': 'https://outside.example'})[0], 403)
        self.assertEqual(self.request(headers={'Host': 'outside.invalid'})[0], 400)
        self.download.assert_not_called()

    def test_same_origin_accepted(self):
        origin = 'http://127.0.0.1:' + str(self.server.server_address[1])
        self.assertEqual(self.request(headers={'Origin': origin})[0], 201)

    def test_get_never_registers_document(self):
        self.assertEqual(self.request(method='GET')[0], 404)
        self.download.assert_not_called()
        self.assertEqual(self.hashes(), {})

    def test_busy_request_rejected_without_downloading(self):
        self.server.model_lock.acquire()
        try:
            self.assertEqual(self.request()[0], 409)
            self.download.assert_not_called()
        finally:
            self.server.model_lock.release()
        self.assertEqual(self.request()[0], 201)

    def test_registration_blocks_rag_and_second_registration(self):
        _, document = self.request()
        ident = document['document']['id']
        entered, release = threading.Event(), threading.Event()

        def blocked_download():
            entered.set()
            if not release.wait(timeout=5):
                raise TimeoutError('Test did not release its worker')
            return html_document()

        self.download.side_effect = blocked_download
        result = []
        worker = threading.Thread(target=lambda: result.append(self.request()))
        worker.start()
        try:
            self.assertTrue(entered.wait(timeout=2))
            self.assertEqual(self.request()[0], 409)
            self.assertEqual(self.request({'document_id': ident, 'message': 'test'}, path='/api/rag')[0], 409)
            self.rag.assert_not_called()
            self.assertEqual(self.request(method='GET', path='/api/documents')[0], 200)
        finally:
            release.set()
            worker.join(timeout=7)
        self.assertFalse(worker.is_alive())
        self.assertEqual(result[0][0], 200)
        self.assertFalse(self.server.model_lock.locked())

    def test_provider_errors_are_sanitized_and_release_lock(self):
        errors = [(TimeoutError('private path'), 504), (OSError('private path'), 503),
                  (RuntimeError('private path'), 502), (ValueError('private path'), 502),
                  (Exception('private path'), 500)]
        for error, expected in errors:
            with self.subTest(error=type(error).__name__):
                self.download.side_effect = error
                status, data = self.request()
                self.assertEqual(status, expected)
                self.assertNotIn('private path', json.dumps(data))
                self.assertFalse(self.server.model_lock.locked())
                self.assertEqual(self.hashes(), {})
        self.download.side_effect = None
        self.assertEqual(self.request()[0], 201)

    def test_failed_embedding_keeps_existing_document(self):
        self.request()
        before = self.hashes()
        self.download.return_value = html_document('Changed content requiring embeddings.')
        self.embed.side_effect = OSError('simulated embedding outage')
        self.assertEqual(self.request()[0], 503)
        self.assertEqual(self.hashes(), before)
        self.assertFalse(self.server.model_lock.locked())

    def test_bad_html_is_not_saved(self):
        self.download.return_value = b'<html>No method definitions</html>'
        self.assertEqual(self.request()[0], 502)
        self.embed.assert_not_called()
        self.assertEqual(self.hashes(), {})


if __name__ == '__main__':
    unittest.main()
