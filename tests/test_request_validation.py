"""실제 HTTP 입력 경계와 거절 시 모델을 호출하지 않는지 확인한다."""
import hashlib
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from knowledge_store import make_store, split_text, save_new_store
from main import Handler, LocalServer
from scripts.check_registration_and_scope import invalid_cases, PYTHON_ID


class RequestValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        text = 'Test text for request validation.'
        folder = cls.root / PYTHON_ID
        folder.mkdir()
        save_new_store(folder / 'store.json', make_store(text, 'Test', 'sample://test', split_text(text), [[1.0] + [0.0] * 1023]))
        cls.call = Mock(return_value={'status': 'insufficient', 'answer': 'No evidence', 'sources': []})
        cls.log = patch.object(Handler, 'log_message', lambda *args: None)
        cls.log.start()
        cls.server = LocalServer(('127.0.0.1', 0), data_root=cls.root, rag_call=cls.call)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        cls.log.stop()
        cls.temp.cleanup()

    def setUp(self):
        self.call.reset_mock()

    def request(self, body, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_address[1], timeout=3)
        try:
            values = {'Content-Type': 'application/json'}
            values.update(headers or {})
            connection.request('POST', '/api/rag', body=body, headers=values)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def test_invalid_requests_do_not_call_provider_or_change_stores(self):
        path = self.root / PYTHON_ID / 'store.json'
        before = hashlib.sha256(path.read_bytes()).hexdigest()
        for name, body, headers, expected in invalid_cases():
            with self.subTest(name=name):
                status, data = self.request(body, headers)
                self.assertEqual(status, expected)
                self.assertIn('detail', data)
                self.call.assert_not_called()
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), before)

    def test_question_length_boundary(self):
        for length, expected in [(1, 200), (1000, 200), (1001, 422)]:
            with self.subTest(length=length):
                body = json.dumps({'document_id': PYTHON_ID, 'message': 'x' * length}).encode('utf-8')
                self.assertEqual(self.request(body)[0], expected)
        self.assertEqual(self.call.call_count, 2)

    def test_request_after_invalid_input_still_works(self):
        self.assertEqual(self.request(b'{')[0], 400)
        body = json.dumps({'document_id': PYTHON_ID, 'message': 'test'}).encode('utf-8')
        self.assertEqual(self.request(body)[0], 200)
        self.call.assert_called_once()


if __name__ == '__main__':
    unittest.main()
