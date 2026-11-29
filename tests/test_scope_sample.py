"""문서 추가·재사용·기존 자료 보존 검사. 임베딩은 모의한다."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from document_registry import list_documents
from scripts.add_scope_sample import register_sample


class ScopeSampleTests(unittest.TestCase):
    def embed(self, texts):
        return [[1.0]+[0.0]*1023 for text in texts]

    def test_register_new_document(self):
        with tempfile.TemporaryDirectory() as folder:
            ident,count,added=register_sample(folder,'가상 운영 시간: 오후 1시부터 오후 10시까지입니다.',self.embed)
            self.assertTrue(added)
            self.assertEqual(len(ident),32)
            self.assertEqual(count,1)
            self.assertEqual(len(list_documents(folder)),1)

    def test_identical_document_reused_without_embedding(self):
        with tempfile.TemporaryDirectory() as folder:
            text='가상 운영 시간은 오후 1시부터 오후 10시까지입니다.'
            ident,_,_=register_sample(folder,text,self.embed)
            path=Path(folder)/ident/'store.json'
            before=path.read_bytes()
            no_call=Mock(side_effect=AssertionError('Should reuse existing vectors'))
            repeated,_,added=register_sample(folder,text,no_call)
            self.assertEqual(repeated,ident)
            self.assertFalse(added)
            no_call.assert_not_called()
            self.assertEqual(path.read_bytes(),before)

    def test_changed_document_preserves_previous_file(self):
        with tempfile.TemporaryDirectory() as folder:
            first,_,_=register_sample(folder,'원래 가상 자료입니다.',self.embed)
            path=Path(folder)/first/'store.json';before=path.read_bytes()
            second,_,added=register_sample(folder,'새로운 가상 자료입니다.',self.embed)
            self.assertNotEqual(first,second)
            self.assertTrue(added)
            self.assertEqual(path.read_bytes(),before)
            self.assertEqual(len(list_documents(folder)),2)

    def test_embedding_failure_does_not_modify_existing_data(self):
        with tempfile.TemporaryDirectory() as folder:
            ident,_,_=register_sample(folder,'기존 가상 자료입니다.',self.embed)
            path=Path(folder)/ident/'store.json';before=path.read_bytes()
            with self.assertRaises(OSError):
                register_sample(folder,'다른 새 가상 자료입니다.',Mock(side_effect=OSError('mock')))
            self.assertEqual(path.read_bytes(),before)
            self.assertEqual(len(list_documents(folder)),1)


if __name__ == '__main__':
    unittest.main()
