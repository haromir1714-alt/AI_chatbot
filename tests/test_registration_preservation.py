"""실제 임시 파일에 실패를 주입하여 기존 자료·충돌 파일 보존을 확인한다."""
import hashlib
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

import knowledge_store
from document_registry import get_document, list_documents
from knowledge_store import save_new_store, save_document_store
from main import Handler, LocalServer
from official_sources import register_section, SOURCES, LIST_SOURCE
from tests.test_official_ingestion import html_document
from tests.test_official_sources import STACK, section_html


class RegistrationPreservationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.embed = Mock(side_effect=lambda texts: [[1.] + [0.] * 1023 for _ in texts])
        self.ident, _, _ = register_section(section_html(), STACK, self.root, self.embed)
        self.store = get_document(self.root, self.ident)

    def tree(self):
        return {p.relative_to(self.root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.root.rglob('*') if p.is_file()}

    def assert_existing_usable(self, before):
        self.assertEqual(self.tree(), before)
        self.assertEqual(get_document(self.root, self.ident), self.store)
        self.assertEqual([doc['id'] for doc in list_documents(self.root)], [self.ident])
        self.assertEqual({p.name for p in self.root.iterdir()}, {self.ident})

    def test_destination_created_during_commit_is_preserved(self):
        path = self.root / 'conflict.json'
        publish = knowledge_store._publish_new_file

        def race(temp, destination):
            destination.write_bytes(b'file created by another writer')
            publish(temp, destination)

        with patch('knowledge_store._publish_new_file', side_effect=race):
            with self.assertRaises(FileExistsError):
                save_new_store(path, self.store)
        self.assertEqual(path.read_bytes(), b'file created by another writer')
        self.assertFalse(path.with_suffix('.tmp').exists())

    def test_fsync_failure_removes_own_temporary_file_and_empty_folder(self):
        before = self.tree()
        with patch('knowledge_store.os.fsync', side_effect=OSError('simulated disk failure')):
            with self.assertRaisesRegex(OSError, 'disk failure'):
                save_document_store(self.root, self.store)
        self.assert_existing_usable(before)

    def test_both_extractors_preserve_data_when_final_publish_fails(self):
        before = self.tree()
        cases = [(section_html('Changed stack text.'), STACK), (html_document(), LIST_SOURCE)]
        for raw, source in cases:
            with self.subTest(source=source), patch(
                    'knowledge_store._publish_new_file', side_effect=OSError('simulated publish failure')):
                with self.assertRaisesRegex(OSError, 'publish failure'):
                    register_section(raw, source, self.root, self.embed)
            self.assert_existing_usable(before)

    def test_existing_uuid_folder_is_never_removed(self):
        class ExistingID:
            hex = 'a' * 32
        folder = self.root / ExistingID.hex
        folder.mkdir()
        (folder / 'keep.txt').write_bytes(b'foreign file')
        before = self.tree()
        with patch('knowledge_store.uuid.uuid4', return_value=ExistingID()):
            with self.assertRaises(FileExistsError):
                save_document_store(self.root, self.store)
        self.assertEqual(self.tree(), before)

    def test_nonempty_failed_folder_preserved_without_masking_original_error(self):
        def fail(path, store):
            (path.parent / 'keep.txt').write_bytes(b'unexpected file; do not delete')
            raise OSError('original write failure')

        with patch('knowledge_store.save_new_store', side_effect=fail):
            with self.assertRaisesRegex(OSError, 'original write failure'):
                save_document_store(self.root, self.store)
        kept = list(self.root.glob('*/keep.txt'))
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0].read_bytes(), b'unexpected file; do not delete')
        self.assertEqual(get_document(self.root, self.ident), self.store)

    def test_second_embedding_batch_failure_creates_no_document(self):
        before = self.tree()
        embed = Mock(side_effect=[[[1.] + [0.] * 1023 for _ in range(8)],
                                  OSError('second batch unavailable')])
        with self.assertRaisesRegex(OSError, 'second batch'):
            register_section(html_document('A long fixture sentence. ' * 60), LIST_SOURCE, self.root, embed)
        self.assertEqual(embed.call_count, 2)
        self.assert_existing_usable(before)

    def test_changed_version_success_and_repeat_keep_prior_version(self):
        before = self.tree()
        raw = section_html('Changed stack text with a new version.')
        second, count, added = register_section(raw, STACK, self.root, self.embed)
        self.assertTrue(added)
        self.assertNotEqual(second, self.ident)
        no_embed = Mock(side_effect=AssertionError('Duplicate should reuse vectors'))
        self.assertEqual(register_section(raw, STACK, self.root, no_embed), (second, count, False))
        self.assertEqual(len(list_documents(self.root)), 2)
        for name, digest in before.items():
            self.assertEqual(self.tree()[name], digest)
        no_embed.assert_not_called()

    def test_http_failure_keeps_original_readable_unlocks_and_retry_succeeds(self):
        before = self.tree()
        changed = section_html('A changed description for the HTTP retry fixture.')

        def provider(source, root):
            ident, count, added = register_section(changed, source, root, self.embed)
            return {'status': 'registered' if added else 'reused',
                    'document': {'id': ident, 'title': SOURCES[source][0], 'source': source,
                                 'chunk_count': count}}

        with patch.object(Handler, 'log_message', lambda *args: None):
            server = LocalServer(('127.0.0.1', 0), data_root=self.root, url_ingest_call=provider)
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                def request(method, path, body=None):
                    conn = http.client.HTTPConnection('127.0.0.1', server.server_address[1], timeout=5)
                    try:
                        conn.request(method, path, body=json.dumps(body) if body is not None else None,
                                     headers={'Content-Type': 'application/json'})
                        response = conn.getresponse()
                        return response.status, json.loads(response.read())
                    finally:
                        conn.close()

                with patch('knowledge_store._publish_new_file', side_effect=OSError('private failure detail')):
                    status, data = request('POST', '/api/documents/import-url', {'url': STACK})
                self.assertEqual(status, 503)
                self.assertNotIn('private failure detail', str(data))
                self.assertFalse(server.model_lock.locked())
                self.assert_existing_usable(before)
                status, original = request('GET', '/api/documents/' + self.ident)
                self.assertEqual(status, 200)
                self.assertEqual(original['document'], self.store['document'])
                status, result = request('POST', '/api/documents/import-url', {'url': STACK})
                self.assertEqual(status, 201)
                self.assertNotEqual(result['document']['id'], self.ident)
                self.assertEqual(len(list_documents(self.root)), 2)
                for name, digest in before.items():
                    self.assertEqual(self.tree()[name], digest)
            finally:
                server.shutdown()
                server.server_close()
                worker.join(timeout=2)


if __name__ == '__main__':
    unittest.main()
