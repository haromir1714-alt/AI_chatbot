"""표준 라이브러리 서버 검사. 실제 Ollama 추론·Windows 정책 검사는 별도다."""
import http.client
import json
import threading
import unittest
from unittest.mock import MagicMock, patch

from main import AppError, Handler, LocalServer, MAX_BODY, MAX_RESPONSE, MODEL, call_ollama


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.log_patch = patch.object(Handler, 'log_message', lambda *args: None)
        cls.log_patch.start()
        cls.server = LocalServer(('127.0.0.1', 0), model_call=lambda text: '모의 답변: '+text)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)
        cls.log_patch.stop()

    def request(self, method, path, data=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=3)
        h = {'Content-Type': 'application/json'}
        h.update(headers or {})
        payload = json.dumps(data, ensure_ascii=False).encode() if data is not None else None
        try:
            connection.request(method, path, body=payload, headers=h)
            result = connection.getresponse()
            return result.status, result.read()
        finally:
            connection.close()

    def test_health_home_static(self):
        status, raw = self.request('GET', '/api/health')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)['server'], 'python-stdlib')
        for path in ['/', '/static/app.js', '/static/style.css']:
            self.assertEqual(self.request('GET', path)[0], 200)

    def test_chat(self):
        status, raw = self.request('POST', '/api/chat', {'message': '  안녕  '})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)['answer'], '모의 답변: 안녕')
        self.assertIs(json.loads(raw)['grounded'], False)

    def test_invalid_inputs(self):
        for data in [{'message': ''}, {'message':'   '}, {'message':'a'*1001}, {'message':1}, []]:
            self.assertEqual(self.request('POST', '/api/chat', data)[0], 422)

    def test_host_and_origin(self):
        self.assertEqual(self.request('GET', '/api/health', headers={'Host':'evil.example'})[0],400)
        self.assertEqual(self.request('POST','/api/chat',{'message':'안녕'}, {'Origin':'https://evil.example'})[0],403)

    def test_bad_json_content_type_and_size(self):
        self.assertEqual(self.request('POST','/api/chat',{'message':'안녕'}, {'Content-Type':'text/plain'})[0],415)
        self.assertEqual(self.request('POST','/api/chat',{'message':'a'*MAX_BODY})[0],413)
        connection=http.client.HTTPConnection('127.0.0.1',self.port,timeout=3)
        try:
            connection.request('POST','/api/chat',body=b'{invalid',headers={'Content-Type':'application/json'})
            response=connection.getresponse()
            self.assertEqual(response.status,400)
            response.read()
        finally:
            connection.close()

    def test_no_directory_or_arbitrary_files(self):
        for path in ['/main.py','/docs/ai_log.md','/static/../main.py','/static/']:
            self.assertEqual(self.request('GET',path)[0],404)

    def test_busy(self):
        self.server.model_lock.acquire()
        try:
            self.assertEqual(self.request('POST','/api/chat',{'message':'안녕'})[0],409)
        finally:
            self.server.model_lock.release()


class OllamaTests(unittest.TestCase):
    def connection(self, payload=b'{"response":"hello"}', status=200):
        connection=MagicMock()
        response=connection.getresponse.return_value
        response.status=status
        response.read.return_value=payload
        return connection

    def test_success_and_destination(self):
        connection=self.connection()
        with patch('main.http.client.HTTPConnection',return_value=connection) as factory:
            self.assertEqual(call_ollama('hello'),'hello')
        factory.assert_called_once_with('127.0.0.1',11434,timeout=120)
        args,kwargs=connection.request.call_args
        self.assertEqual(args,('POST','/api/generate'))
        self.assertEqual(json.loads(kwargs['body'])['model'],MODEL)
        self.assertIs(json.loads(kwargs['body'])['stream'],False)
        connection.close.assert_called_once()

    def test_status_errors(self):
        for status,expected in [(404,503),(500,502),(302,502)]:
            with patch('main.http.client.HTTPConnection',return_value=self.connection(status=status)):
                with self.assertRaises(AppError) as caught:
                    call_ollama('hello')
                self.assertEqual(caught.exception.status,expected)

    def test_invalid_responses(self):
        for payload in [b'invalid',b'[]',b'{"response":""}']:
            with patch('main.http.client.HTTPConnection',return_value=self.connection(payload)):
                with self.assertRaises(AppError) as caught:
                    call_ollama('hello')
                self.assertEqual(caught.exception.status,502)

    def test_oversized_response(self):
        with patch('main.http.client.HTTPConnection',return_value=self.connection(b'a'*(MAX_RESPONSE+1))):
            with self.assertRaises(AppError) as caught:
                call_ollama('hello')
            self.assertEqual(caught.exception.status,502)

    def test_timeout(self):
        connection=self.connection()
        connection.request.side_effect=TimeoutError()
        with patch('main.http.client.HTTPConnection',return_value=connection):
            with self.assertRaises(AppError) as caught:
                call_ollama('hello')
            self.assertEqual(caught.exception.status,504)

    def test_connect_error(self):
        connection=self.connection()
        connection.request.side_effect=ConnectionRefusedError()
        with patch('main.http.client.HTTPConnection',return_value=connection):
            with self.assertRaises(AppError) as caught:
                call_ollama('hello')
            self.assertEqual(caught.exception.status,503)


if __name__ == '__main__':
    unittest.main()
