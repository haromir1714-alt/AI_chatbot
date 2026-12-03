"""도메인 설정의 저장·권한·실패 보존과 등록 API 연결을 확인한다."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from domain_network import add_domain, load_domains
from domain_ingestion import PageExtractionError
from main import Handler, LocalServer


class DomainSettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.policy = self.root / 'allowed_domains.json'
        self.policy.write_text(json.dumps({'version': 1, 'domains': ['ko.javascript.info']}))
        self.ingest = Mock(return_value={'status': 'registered', 'document': {
            'id': 'a' * 32, 'title': 'lesson', 'source': 'https://example.org/lesson', 'chunk_count': 1}})
        self.server = LocalServer(('127.0.0.1', 0), data_root=self.root / 'data',
                                  domain_policy_path=self.policy, domain_ingest_call=self.ingest)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop)
        self.logging = patch.object(Handler, 'log_message', lambda *args: None)
        self.logging.start()
        self.addCleanup(self.logging.stop)

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def request(self, method, route='/api/allowed-domains', data=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.server.server_address[1], timeout=3)
        try:
            connection.request(method, route, None if data is None else json.dumps(data),
                               {'Content-Type': 'application/json', **(headers or {})})
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def test_add_persists_and_is_immediately_used_for_page_registration(self):
        self.assertEqual(self.request('POST', '/api/documents/import-domain-url',
                                      {'url': 'https://example.org/lesson'})[0], 422)
        self.assertEqual(self.request('POST', data={'domain': 'example.org'})[0], 201)
        self.assertEqual(load_domains(self.policy), ('ko.javascript.info', 'example.org'))
        code, policy = self.request('GET')
        self.assertTrue(policy['can_add_domains'])
        self.assertEqual(code, 200)
        self.assertEqual(self.request('POST', '/api/documents/import-domain-url',
                                      {'url': 'https://example.org/lesson'})[0], 201)
        self.ingest.assert_called_once_with('https://example.org/lesson', self.root / 'data',
                                            ('ko.javascript.info', 'example.org'))

    def test_duplicate_normalizes_without_rewriting_or_fetching(self):
        before = self.policy.read_bytes()
        code, result = self.request('POST', data={'domain': ' KO.JAVASCRIPT.INFO '})
        with patch('domain_network.socket.getaddrinfo') as dns:
            domains, added = add_domain('ko.javascript.info', self.policy)
            dns.assert_not_called()
        self.assertFalse(added)
        self.assertEqual(code, 200)
        self.assertEqual(result['status'], 'exists')
        self.assertEqual(result['domain'], 'ko.javascript.info')
        self.assertEqual(self.policy.read_bytes(), before)
        self.ingest.assert_not_called()

    def test_invalid_names_and_payloads_preserve_configuration(self):
        before = self.policy.read_bytes()
        for domain in ['', None, 123, 'https://example.org/', '*.example.org',
                       '127.0.0.1', 'localhost', 'example.org:443', 'example.org/path']:
            self.assertEqual(self.request('POST', data={'domain': domain})[0], 422)
        for payload in [[], {}, {'domain': 'example.org', 'extra': True}]:
            self.assertEqual(self.request('POST', data=payload)[0], 422)
        self.assertEqual(self.request('POST', '/api/allowed-domains?x=1', {'domain': 'example.org'})[0], 422)
        self.assertEqual(self.policy.read_bytes(), before)

    def test_origin_and_busy_checks_prevent_mutation(self):
        before = self.policy.read_bytes()
        self.assertEqual(self.request('POST', data={'domain': 'example.org'},
                                      headers={'Origin': 'https://evil.example'})[0], 403)
        self.server.model_lock.acquire()
        try:
            self.assertEqual(self.request('POST', data={'domain': 'example.org'})[0], 409)
        finally:
            self.server.model_lock.release()
        self.assertEqual(self.policy.read_bytes(), before)

    def test_write_failure_keeps_file_and_in_memory_policy(self):
        before = self.policy.read_bytes()
        with patch('domain_network.os.replace', side_effect=OSError('disk failure')):
            self.assertEqual(self.request('POST', data={'domain': 'example.org'})[0], 500)
        self.assertEqual(self.policy.read_bytes(), before)
        self.assertEqual(self.server.allowed_domains, ('ko.javascript.info',))
        self.assertEqual(list(self.root.glob('*.tmp')), [])

    def test_domain_limit_preserves_previous_configuration(self):
        domains = [f'site{i}.example' for i in range(20)]
        self.policy.write_text(json.dumps({'version': 1, 'domains': domains}))
        before = self.policy.read_bytes()
        with self.assertRaisesRegex(ValueError, '최대20'):
            add_domain('new.example', self.policy)
        self.assertEqual(self.policy.read_bytes(), before)

    def test_first_domain_can_be_added_to_missing_configuration(self):
        self.policy.unlink()
        domains, added = add_domain('example.org', self.policy)
        self.assertTrue(added)
        self.assertEqual(domains, ('example.org',))
        self.assertEqual(load_domains(self.policy), domains)

    def test_extraction_failure_returns_a_specific_actionable_reason(self):
        self.ingest.side_effect = PageExtractionError('하나의 완성된 본문 영역을 확인하지 못했습니다.')
        status, result = self.request('POST', '/api/documents/import-domain-url',
                                      {'url': 'https://ko.javascript.info/intro'})
        self.assertEqual(status, 422)
        self.assertIn('페이지 본문을 추출하지 못했습니다', result['detail'])
        self.assertIn('본문 영역', result['detail'])
        self.assertFalse(self.server.model_lock.locked())


if __name__ == '__main__':
    unittest.main()
