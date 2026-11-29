"""근거 형식·원문 인용·답변 조립 검사. 실제 LLM 판단은 모의한다."""
import copy
import json
import unittest
from unittest.mock import MagicMock, patch

from knowledge_store import make_store, split_text
from rag import LLM_MODEL, SCHEMA, generate_selection, validate_selection, answer_question


class RagTests(unittest.TestCase):
    def setUp(self):
        self.text='운영 시간\n이 가상 도서관은 평일 오전 9시에 문을 열고 오후 6시에 문을 닫습니다.'
        self.quote='이 가상 도서관은 평일 오전 9시에 문을 열고 오후 6시에 문을 닫습니다.'
        self.store=make_store(self.text,'가상 도서관','sample://test',split_text(self.text),[[1,0]])
        self.retrieved=self.store['chunks']
        self.good={'insufficient':False,'quotes':[{'chunk_id':1,'quote':self.quote}]}

    def validate(self, selection):
        return validate_selection(selection,self.retrieved,self.store['document'])

    def test_valid_citation_and_positions(self):
        result=self.validate(self.good)
        self.assertEqual(result['status'],'grounded')
        source=result['sources'][0]
        self.assertEqual(self.text[source['start']:source['end']],self.quote)
        self.assertEqual(result['answer'],self.quote+' [1]')
        self.assertEqual(source['source'],'sample://test')

    def test_insufficient_has_no_citation(self):
        result=self.validate({'insufficient':True,'quotes':[]})
        self.assertEqual(result['status'],'insufficient')
        self.assertEqual(result['sources'],[])

    def test_unknown_chunk_rejected(self):
        data=copy.deepcopy(self.good); data['quotes'][0]['chunk_id']=999
        with self.assertRaises(ValueError): self.validate(data)

    def test_invented_quote_rejected(self):
        data=copy.deepcopy(self.good); data['quotes'][0]['quote']='도서관은 24시간 운영합니다.'
        with self.assertRaises(ValueError): self.validate(data)

    def test_boolean_chunk_id_rejected(self):
        data=copy.deepcopy(self.good); data['quotes'][0]['chunk_id']=True
        with self.assertRaises(ValueError): self.validate(data)

    def test_missing_or_extra_fields_rejected(self):
        for data in [{},dict(self.good,answer='invented'),{'insufficient':'false','quotes':[]}]:
            with self.assertRaises(ValueError): self.validate(data)

    def test_contradictory_insufficient_rejected(self):
        data=copy.deepcopy(self.good); data['insufficient']=True
        with self.assertRaises(ValueError): self.validate(data)

    def test_empty_evidence_rejected(self):
        with self.assertRaises(ValueError): self.validate({'insufficient':False,'quotes':[]})

    def test_duplicate_and_too_many_quotes_rejected(self):
        for count in [2,3]:
            data=copy.deepcopy(self.good); data['quotes']*=count
            with self.assertRaises(ValueError): self.validate(data)

    def test_wrong_source_offset_rejected(self):
        self.retrieved[0]['start']=10
        with self.assertRaises(ValueError): self.validate(self.good)

    def test_bad_selection_blocks_output(self):
        result=answer_question(self.store,'운영 시간?',[1,0],selector=lambda question,chunks:{})
        self.assertEqual(result['status'],'blocked')
        self.assertEqual(result['sources'],[])

    def test_prompt_and_schema_request(self):
        connection = MagicMock()
        response = connection.getresponse.return_value
        response.status = 200
        selection = {"insufficient": False, "chunk_ids": [1]}
        response.read.return_value = json.dumps(
            {"response": json.dumps(selection)}
        ).encode()

        with patch("rag.http.client.HTTPConnection", return_value=connection):
            result = generate_selection("hours?", self.retrieved)

        self.assertEqual(result, {
            "insufficient": False,
            "quotes": [{"chunk_id": 1, "quote": self.retrieved[0]["text"]}],
        })
        args, kwargs = connection.request.call_args
        self.assertEqual(args, ("POST", "/api/generate"))
        body = json.loads(kwargs["body"])
        self.assertEqual(body["model"], LLM_MODEL)
        self.assertEqual(body["format"], SCHEMA)
        self.assertIn("Select chunk IDs", body["system"])
        self.assertIs(body["stream"], False)
        connection.close.assert_called_once()

        bad_selections = [
            {"insufficient": False, "chunk_ids": [999]},
            {"insufficient": False, "chunk_ids": [True]},
            {"insufficient": False, "chunk_ids": [1, 1]},
            {"insufficient": False, "chunk_ids": []},
            {"insufficient": True, "chunk_ids": [1]},
        ]
        for bad in bad_selections:
            response.read.return_value = json.dumps(
                {"response": json.dumps(bad)}
            ).encode()
            with patch("rag.http.client.HTTPConnection", return_value=connection):
                with self.assertRaises(ValueError):
                    generate_selection("hours?", self.retrieved)


if __name__=='__main__':
    unittest.main()
