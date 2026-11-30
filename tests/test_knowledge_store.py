"""저장·분할·검색 알고리즘 검사. 실제 모델의 의미 검색 품질 검사는 아니다."""
import copy
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from knowledge_store import MODEL, cosine_similarity, split_text, make_store, save_new_store, load_store, validate_store, search


class KnowledgeStoreTests(unittest.TestCase):
    def fixture(self):
        text='운영 시간: 평일 오전 9시부터 오후 6시까지입니다.\n\n도서 대출: 최대 3권, 14일입니다.'
        chunks=split_text(text,35)
        self.assertEqual(len(chunks),2)
        return make_store(text,'가상 자료','sample://test',chunks,[[2.0,0.0],[0.0,3.0]])

    def test_split_positions_and_content(self):
        text=('첫 번째 문단입니다. '*10)+'\n\n두 번째 문단입니다.'
        chunks=split_text(text,40)
        self.assertTrue(all(c['text']==text[c['start']:c['end']] and 0<len(c['text'])<=40 for c in chunks))
        self.assertEqual(''.join(''.join(c['text'].split()) for c in chunks),''.join(text.split()))

    def test_split_rejects_empty_or_bad_size(self):
        for text,size in [('   ',30),('내용',0)]:
            with self.assertRaises(ValueError): split_text(text,size)

    def test_cosine_uses_norms(self):
        self.assertAlmostEqual(cosine_similarity([2,0],[7,0]),1)
        self.assertAlmostEqual(cosine_similarity([1,0],[0,4]),0)
        self.assertAlmostEqual(cosine_similarity([1,0],[-1,0]),-1)

    def test_invalid_query_vectors(self):
        for vector in [[1], [0,0], [float('nan'),1]]:
            with self.assertRaises(ValueError): search(self.fixture(),vector)

    def test_save_load_roundtrip(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'store.json'
            data=self.fixture()
            save_new_store(path,data)
            self.assertEqual(load_store(path,dimension=2),data)

    def test_existing_files_and_temps_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'store.json'
            path.write_text('keep',encoding='utf-8')
            with self.assertRaises(FileExistsError): save_new_store(path,self.fixture())
            self.assertEqual(path.read_text(),'keep')
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'store.json'
            temp=path.with_suffix('.tmp')
            temp.write_text('keep temp',encoding='utf-8')
            with self.assertRaises(FileExistsError): save_new_store(path,self.fixture())
            self.assertEqual(temp.read_text(),'keep temp')

    def test_model_dimension_mismatch(self):
        data=self.fixture()
        for model,dimension in [('different',2),(MODEL,3)]:
            with self.assertRaises(ValueError): validate_store(data,model,dimension)

    def test_corrupted_metadata(self):
        data=self.fixture()
        for field,value in [('start',9999),('text','unrelated')]:
            broken=copy.deepcopy(data)
            broken['chunks'][0][field]=value
            with self.assertRaises(ValueError): validate_store(broken,dimension=2)
        data['document']['text']='changed'
        with self.assertRaises(ValueError): validate_store(data,dimension=2)

    def test_failed_commit_leaves_no_partial_store(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'store.json'
            with patch('knowledge_store._publish_new_file',side_effect=OSError('simulated write failure')):
                with self.assertRaises(OSError): save_new_store(path,self.fixture())
            self.assertFalse(path.exists())
            self.assertFalse(path.with_suffix('.tmp').exists())

    def test_ranking(self):
        store=self.fixture()
        found=search(store,[0,1],top_k=1)
        self.assertEqual(found[0]['id'],2)
        self.assertIn('최대 3권',found[0]['text'])


if __name__=='__main__':
    unittest.main()
