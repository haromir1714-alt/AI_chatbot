"""공식 문서 재등록·변경·실패 시 기존 저장 자료 보존. 임베딩은 모의한다."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from document_registry import list_documents
from scripts.ingest_python_methods import METHODS, register_document


def html_document(append_description='Add an item to the end of the list.', missing=None):
    sections = []
    for method in METHODS:
        if method == missing:
            continue
        name = method.split('.')[1]
        description = append_description if method == 'list.append' else f'Description of {method} for testing.'
        sections.append(f'<dl class="py method"><dt><span>list.</span><span>{name}</span>(x)</dt><dd><p>{description}</p></dd></dl>')
    return ''.join(sections).encode('utf-8')


class OfficialIngestionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.embed = Mock(side_effect=lambda texts: [[1.0] + [0.0] * 1023 for _ in texts])

    def hashes(self):
        return {str(p.relative_to(self.root)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in self.root.glob('*/store.json')}

    def test_new_registration_reopens_with_expected_model(self):
        ident, count, added = register_document(html_document(), self.root, self.embed)
        self.assertTrue(added)
        self.assertGreater(count, 0)
        docs = list_documents(self.root)
        self.assertEqual(len(docs), 1)
        self.assertEqual(docs[0]['id'], ident)

    def test_repeat_reuses_id_without_embedding_or_file_changes(self):
        ident, count, _ = register_document(html_document(), self.root, self.embed)
        before = self.hashes()
        no_call = Mock(side_effect=AssertionError('Existing vectors must be reused'))
        self.assertEqual(register_document(html_document(), self.root, no_call), (ident, count, False))
        self.assertEqual(register_document(html_document(), self.root, no_call), (ident, count, False))
        no_call.assert_not_called()
        self.assertEqual(self.hashes(), before)

    def test_normalized_equivalent_html_reuses_store(self):
        ident, _, _ = register_document(html_document(), self.root, self.embed)
        before = self.hashes()
        changed_html = html_document().replace(b'<p>', b'<p>\n  ').replace(b'</p>', b'  \n</p>')
        no_call = Mock(side_effect=AssertionError('Normalized duplicate must be reused'))
        repeated, _, added = register_document(changed_html, self.root, no_call)
        self.assertEqual(repeated, ident)
        self.assertFalse(added)
        self.assertEqual(self.hashes(), before)

    def test_changed_text_keeps_original(self):
        first, _, _ = register_document(html_document(), self.root, self.embed)
        before = self.hashes()
        second, _, added = register_document(html_document('Changed official-style fixture text.'), self.root, self.embed)
        self.assertTrue(added)
        self.assertNotEqual(second, first)
        self.assertEqual(len(list_documents(self.root)), 2)
        for path, digest in before.items():
            self.assertEqual(self.hashes()[path], digest)

    def test_missing_method_fails_before_embedding_and_preserves_data(self):
        register_document(html_document(), self.root, self.embed)
        before = self.hashes()
        no_call = Mock(side_effect=AssertionError('Invalid HTML must not be embedded'))
        with self.assertRaisesRegex(ValueError, 'list.copy'):
            register_document(html_document(missing='list.copy'), self.root, no_call)
        no_call.assert_not_called()
        self.assertEqual(self.hashes(), before)

    def test_empty_html_creates_no_store(self):
        with self.assertRaisesRegex(ValueError, 'Expected method definitions'):
            register_document(b'<html></html>', self.root, self.embed)
        self.embed.assert_not_called()
        self.assertEqual(self.hashes(), {})

    def test_embedding_failure_preserves_existing_data(self):
        register_document(html_document(), self.root, self.embed)
        before = self.hashes()
        fail = Mock(side_effect=OSError('simulated provider failure'))
        with self.assertRaises(OSError):
            register_document(html_document('Changed text requiring new vectors.'), self.root, fail)
        self.assertEqual(self.hashes(), before)

    def test_invalid_vector_dimension_creates_no_store(self):
        bad = Mock(side_effect=lambda texts: [[1.0, 0.0] for _ in texts])
        with self.assertRaises(ValueError):
            register_document(html_document(), self.root, bad)
        self.assertEqual(self.hashes(), {})


if __name__ == '__main__':
    unittest.main()
