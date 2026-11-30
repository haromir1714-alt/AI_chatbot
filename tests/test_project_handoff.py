"""자료 이전 시 해시 검증·충돌 보존과 Git 원격 보존을 확인한다."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from knowledge_store import make_store, split_text, save_new_store
from scripts.project_handoff import KNOWN, MODELS, REMOTE, snapshot, restore, check, check_models, setup_git


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for ident, source in KNOWN.items():
            text = '공식 또는 가상 시험용 문장입니다. 원문 위치를 보존합니다.'
            chunks = split_text(text)
            store = make_store(text, 'test', source, chunks, [[1.0] + [0.0] * 1023])
            target = self.root / 'data/search_check_runs' / ident / 'store.json'
            target.parent.mkdir(parents=True)
            save_new_store(target, store)

    def test_roundtrip_original_ids_vectors_and_idempotent_restore(self):
        before = {p.relative_to(self.root / 'data'): p.read_bytes()
                  for p in (self.root / 'data').rglob('store.json')}
        snapshot(self.root)
        shutil.rmtree(self.root / 'data')
        self.assertEqual(restore(self.root), (8, 8))
        self.assertEqual(restore(self.root), (0, 8))
        self.assertEqual(before, {p.relative_to(self.root / 'data'): p.read_bytes()
                         for p in (self.root / 'data').rglob('store.json')})

    def test_corrupt_snapshot_rejected_before_restore(self):
        manifest = snapshot(self.root)
        path = self.root / manifest['stores'][0]['path']
        path.write_bytes(path.read_bytes() + b' ')
        shutil.rmtree(self.root / 'data')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            restore(self.root)
        self.assertFalse((self.root / 'data').exists())

    def test_conflict_preserves_existing_and_writes_nothing(self):
        manifest = snapshot(self.root)
        shutil.rmtree(self.root / 'data')
        ident = manifest['stores'][-1]['id']
        target = self.root / 'data/search_check_runs' / ident / 'store.json'
        target.parent.mkdir(parents=True)
        target.write_bytes(b'existing user file')
        with self.assertRaisesRegex(ValueError, 'Existing store differs'):
            restore(self.root)
        self.assertEqual(target.read_bytes(), b'existing user file')
        self.assertEqual(len(list((self.root / 'data').rglob('store.json'))), 1)

    def test_manifest_path_escape_rejected(self):
        manifest = snapshot(self.root)
        manifest['stores'][0]['path'] = '../outside.json'
        (self.root / 'handoff/manifest.json').write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, 'Unexpected snapshot path'):
            check(self.root)

    def test_snapshot_only_known_stores_and_preserves_ignore_rules(self):
        (self.root / '.gitignore').write_text('private/\n')
        unknown = self.root / 'data/search_check_runs' / ('a' * 32)
        unknown.mkdir()
        (unknown / 'store.json').write_text('private data')
        self.assertEqual(len(snapshot(self.root)['stores']), 8)
        first = (self.root / '.gitignore').read_bytes()
        snapshot(self.root)
        self.assertEqual((self.root / '.gitignore').read_bytes(), first)
        self.assertTrue(first.startswith(b'private/\n'))
        self.assertEqual(len(list((self.root / 'handoff/stores').glob('*.json'))), 8)

    def test_older_three_document_checkpoint_still_restores(self):
        for ident, source in KNOWN.items():
            if source.endswith(('#using-lists-as-stacks', '#using-lists-as-queues')) or 'controlflow.html' in source:
                (self.root / 'data/search_check_runs' / ident / 'store.json').unlink()
        self.assertEqual(len(snapshot(self.root)['stores']), 3)
        shutil.rmtree(self.root / 'data')
        self.assertEqual(restore(self.root), (3, 3))

    def test_older_five_document_checkpoint_still_restores(self):
        for ident, source in KNOWN.items():
            if 'controlflow.html' in source:
                (self.root / 'data/search_check_runs' / ident / 'store.json').unlink()
        self.assertEqual(len(snapshot(self.root)['stores']), 5)
        shutil.rmtree(self.root / 'data')
        self.assertEqual(restore(self.root), (5, 5))

    def test_no_stores_preserves_previous_snapshot(self):
        snapshot(self.root)
        before = (self.root / 'handoff/manifest.json').read_bytes()
        shutil.rmtree(self.root / 'data')
        with self.assertRaisesRegex(ValueError, 'No known stores'):
            snapshot(self.root)
        self.assertEqual((self.root / 'handoff/manifest.json').read_bytes(), before)

    def test_changed_and_missing_models_rejected(self):
        digests = {name: 'old' for name in MODELS}
        snapshot(self.root, digests)
        check_models(self.root, digests)
        with self.assertRaisesRegex(ValueError, 'digest changed'):
            check_models(self.root, {name: 'new' for name in MODELS})
        with self.assertRaisesRegex(ValueError, 'unavailable'):
            check_models(self.root, {})

    @unittest.skipUnless(shutil.which('git'), 'git unavailable')
    def test_git_setup_and_existing_remote_preserved(self):
        setup_git(self.root)
        setup_git(self.root)
        def git(*args):
            return subprocess.run(['git', '-C', str(self.root), *args],
                                  check=True, capture_output=True, text=True)
        self.assertEqual(git('remote', 'get-url', 'origin').stdout.strip(), REMOTE)
        git('remote', 'set-url', 'origin', 'https://example.com/other.git')
        with self.assertRaisesRegex(ValueError, 'Existing origin differs'):
            setup_git(self.root)
        self.assertEqual(git('remote', 'get-url', 'origin').stdout.strip(),
                         'https://example.com/other.git')


if __name__ == '__main__':
    unittest.main()
