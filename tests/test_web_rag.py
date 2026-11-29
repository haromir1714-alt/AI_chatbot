"""실제 HTTP 요청과 모의 모델로 웹 자료 범위·응답·오류 처리를 확인한다."""
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from knowledge_store import make_store, split_text, save_new_store
from main import Handler, LocalServer


class WebRagTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.temp.name)
        cls.ids=['a'*32,'b'*32]
        for ident,hour in zip(cls.ids,[9,10]):
            text=f'운영 시간: 오전 {hour}시에 문을 엽니다.'
            store=make_store(text,f'시험 자료 {hour}','sample://'+ident,split_text(text),[[1.0]+[0.0]*1023])
            folder=cls.root/ident; folder.mkdir()
            save_new_store(folder/'store.json',store)
        cls.log_patch=patch.object(Handler,'log_message',lambda *args:None)
        cls.log_patch.start()
        cls.server=LocalServer(('127.0.0.1',0),data_root=cls.root,rag_call=cls.fake_rag)
        cls.port=cls.server.server_address[1]
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.thread.join(timeout=2)
        cls.log_patch.stop(); cls.temp.cleanup()

    @staticmethod
    def fake_rag(store,message):
        if message=='없는 정보': return {'status':'insufficient','answer':'근거 부족','sources':[]}
        if message=='형식 오류': return {'status':'blocked','answer':'근거 형식 확인 필요','sources':[]}
        if message=='연결 오류': raise ConnectionRefusedError('mock')
        quote=store['chunks'][0]['text']
        return {'status':'grounded','answer':quote+' [1]','sources':[{'number':1,'quote':quote,
            'title':store['document']['title'],'source':store['document']['source'],'chunk_id':1}]}

    def request(self,method,path,data=None,headers=None):
        connection=http.client.HTTPConnection('127.0.0.1',self.port,timeout=3)
        try:
            h={'Content-Type':'application/json'}; h.update(headers or {})
            connection.request(method,path,body=None if data is None else json.dumps(data).encode(),headers=h)
            response=connection.getresponse()
            return response.status,json.loads(response.read())
        finally: connection.close()

    def ask(self,ident=None,message='운영 시간?'):
        return self.request('POST','/api/rag',{'document_id':ident or self.ids[0],'message':message})

    def test_list_excludes_vectors_and_paths(self):
        status,data=self.request('GET','/api/documents')
        self.assertEqual(status,200)
        self.assertEqual(len(data['documents']),2)
        for item in data['documents']:
            self.assertEqual(set(item),{'id','title','source','chunk_count'})

    def test_original_excludes_vectors(self):
        status,data=self.request('GET','/api/documents/'+self.ids[0])
        self.assertEqual(status,200)
        self.assertIn('오전 9시',data['document']['text'])
        self.assertNotIn('chunks',data)

    def test_selected_document_scope(self):
        for ident,expected,other in [(self.ids[0],'9시','10시'),(self.ids[1],'10시','9시')]:
            status,data=self.ask(ident)
            self.assertEqual(status,200)
            self.assertEqual(data['document_id'],ident)
            self.assertIn(expected,data['answer'])
            self.assertNotIn(other,data['answer'])

    def test_missing_document(self):
        self.assertEqual(self.request('POST','/api/rag',{'message':'운영 시간?'})[0],404)
        self.assertEqual(self.ask('f'*32)[0],404)

    def test_path_traversal_rejected(self):
        for ident in ['../main.py','..%2fmain.py','/etc/passwd']:
            self.assertEqual(self.ask(ident)[0],404)
        self.assertEqual(self.request('GET','/api/documents/../../main.py')[0],404)

    def test_insufficient_has_no_sources(self):
        status,data=self.ask(message='없는 정보')
        self.assertEqual(status,200); self.assertEqual(data['status'],'insufficient')
        self.assertEqual(data['sources'],[])

    def test_blocked_distinct_from_insufficient(self):
        status,data=self.ask(message='형식 오류')
        self.assertEqual(status,200); self.assertEqual(data['status'],'blocked')
        self.assertEqual(data['sources'],[])

    def test_busy_rag_request(self):
        self.server.model_lock.acquire()
        try: self.assertEqual(self.ask()[0],409)
        finally: self.server.model_lock.release()

    def test_origin_check(self):
        status,_=self.request('POST','/api/rag',{'document_id':self.ids[0],'message':'질문'}, {'Origin':'https://outside.example'})
        self.assertEqual(status,403)

    def test_provider_error_releases_lock(self):
        self.assertEqual(self.ask(message='연결 오류')[0],503)
        self.assertEqual(self.ask()[0],200)


if __name__=='__main__': unittest.main()
