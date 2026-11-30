"""자료 점검의 읽기 전용 동작과 손상·미완성 자료 탐지를 확인한다."""
from pathlib import Path
import tempfile
import unittest

from knowledge_store import make_store, split_text, save_new_store
from scripts.check_saved_documents import inspect_documents


class SavedDocumentsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def store(self, ident, text='첫 번째 시험 원문입니다.'):
        folder = self.root / ident
        folder.mkdir()
        data = make_store(text, '시험 자료', 'sample://audit', split_text(text), [[1.] + [0.] * 1023])
        save_new_store(folder / 'store.json', data)

    def tree(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in self.root.rglob('*') if p.is_file()}

    def test_versions_are_allowed_and_identical_content_is_reported_without_writes(self):
        self.store('a' * 32)
        self.store('b' * 32, '두 번째 버전의 원문입니다.')
        before = self.tree()
        report = inspect_documents(self.root)
        self.assertEqual(len(report['documents']), 2)
        self.assertEqual(report['issues'], [])
        self.assertEqual(report['repeated_content'], [])
        self.assertEqual(self.tree(), before)
        self.store('c' * 32)
        before = self.tree()
        report = inspect_documents(self.root)
        self.assertEqual(report['repeated_content'][0]['ids'], ['a' * 32, 'c' * 32])
        self.assertEqual(self.tree(), before)

    def test_invalid_incomplete_and_extra_files_are_reported_and_preserved(self):
        self.store('a' * 32)
        (self.root / ('a' * 32) / 'store.tmp').write_bytes(b'pending data')
        (self.root / ('b' * 32)).mkdir()
        bad = self.root / ('c' * 32)
        bad.mkdir()
        (bad / 'store.json').write_bytes(b'broken JSON')
        before = self.tree()
        report = inspect_documents(self.root)
        self.assertEqual(len(report['documents']), 1)
        self.assertEqual({x['problem'] for x in report['issues']},
                         {'additional_files_present', 'incomplete_document', 'invalid_store'})
        self.assertEqual(self.tree(), before)
        self.assertTrue((self.root / ('b' * 32)).is_dir())

    def test_missing_data_folder_is_reported_without_creating_it(self):
        missing = self.root / 'not-created'
        report = inspect_documents(missing)
        self.assertEqual(report['issues'][0]['problem'], 'data_folder_missing')
        self.assertFalse(missing.exists())


if __name__ == '__main__':
    unittest.main()
