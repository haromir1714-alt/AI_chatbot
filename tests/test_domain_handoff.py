"""허용 도메인 문서의 이전과 이전 형식 호환·다른 자료 제외를 검사한다."""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from domain_ingestion import register_page
from knowledge_store import make_store, split_text, save_new_store
from scripts.project_handoff import KNOWN, snapshot, check, restore
from tests.test_domain_ingestion import html, HOST, URL


class DomainHandoffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data = self.root / 'data/search_check_runs'
        self.ident, self.source = next(iter(KNOWN.items()))
        text = '기존 자료 보존을 확인하는 가상 문장입니다.'
        target = self.data / self.ident / 'store.json'
        target.parent.mkdir(parents=True)
        save_new_store(target, make_store(text, '기존 자료', self.source, split_text(text), [[1.] + [0.] * 1023]))
        self.embed = lambda texts: [[1.] + [0.] * 1023 for _ in texts]
        (self.root / 'allowed_domains.json').write_text(json.dumps({'version': 1, 'domains': [HOST]}))

    def test_allowed_page_roundtrip_and_existing_snapshot_format(self):
        self.assertEqual(snapshot(self.root)['version'], 1)
        added = register_page(html(), URL, self.data, [HOST], self.embed)['document']['id']
        manifest = snapshot(self.root)
        self.assertEqual(manifest['version'], 2)
        self.assertEqual({item['id'] for item in manifest['stores']}, {self.ident, added})
        expected = {p.parent.name: p.read_bytes() for p in self.data.glob('*/store.json')}
        with tempfile.TemporaryDirectory() as other:
            target = Path(other)
            shutil.copytree(self.root / 'handoff', target / 'handoff')
            self.assertEqual(restore(target), (2, 2))
            self.assertEqual(restore(target), (0, 2))
            self.assertEqual({p.parent.name: p.read_bytes() for p in (target / 'data/search_check_runs').glob('*/store.json')}, expected)

    def test_unapproved_domain_pages_are_not_added_to_snapshot(self):
        register_page(html(), 'https://example.org/lesson', self.data, ['example.org'], self.embed)
        manifest = snapshot(self.root)
        self.assertEqual(len(manifest['stores']), 1)
        self.assertEqual(manifest['stores'][0]['id'], self.ident)

    def test_invalid_domain_policy_and_forged_provenance_are_rejected(self):
        added = register_page(html(), URL, self.data, [HOST], self.embed)['document']['id']
        manifest = snapshot(self.root)
        path = self.root / 'handoff/manifest.json'
        original = path.read_bytes()
        manifest['allowed_domains'] = ['*.javascript.info']
        path.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):
            check(self.root)
        path.write_bytes(original)
        manifest = json.loads(original)
        entry = next(item for item in manifest['stores'] if item['id'] == added)
        store_path = self.root / entry['path']
        store = json.loads(store_path.read_text(encoding='utf-8'))
        store['document']['ingestion_kind'] = 'unreviewed-input'
        raw = json.dumps(store, ensure_ascii=False).encode()
        store_path.write_bytes(raw)
        entry['sha256'] = hashlib.sha256(raw).hexdigest()
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, 'Unexpected document source'):
            check(self.root)


if __name__ == '__main__':
    unittest.main()
