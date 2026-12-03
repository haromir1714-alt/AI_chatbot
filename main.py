"""로컬 연결 확인 서버. Python 기본 모듈만 사용한다.

실행: 가상환경의 python.exe main.py
"""
import http.client
import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from document_registry import get_document, list_documents
from knowledge_store import embed_texts
from rag import answer_question
from scripts.ingest_python_methods import download as download_python, register_document as register_python
from official_sources import SOURCES, ingest_url, validate_url
from domain_network import load_domains, validate_page_url, add_domain, DEFAULT_POLICY
from domain_ingestion import ingest_page, PageExtractionError

BASE = Path(__file__).resolve().parent
MODEL = "qwen3:4b-instruct-2507-q4_K_M"
MAX_BODY = 16384
MAX_RESPONSE = 1024 * 1024


def call_rag(store, message):
    vector = embed_texts([message])[0]
    return answer_question(store, message, vector)


def call_python_ingestion(data_root):
    """대상 URL은 수집기에 고정되어 있다. 브라우저 입력으로 변경하지 않는다."""
    raw = download_python()
    ident, _, added = register_python(raw, data_root)
    store = get_document(data_root, ident)
    return {
        'status': 'registered' if added else 'reused',
        'document': {'id': ident, 'title': store['document']['title'],
                     'source': store['document']['source'], 'chunk_count': len(store['chunks'])},
    }


class AppError(Exception):
    def __init__(self, status, detail):
        self.status = status
        self.detail = detail
        super().__init__(detail)


def call_ollama(message):
    """로컬 Ollama에만 요청한다. 프록시와 리다이렉트를 사용하지 않는다."""
    connection = http.client.HTTPConnection("127.0.0.1", 11434, timeout=120)
    payload = json.dumps({
        "model": MODEL, "prompt": message, "stream": False,
        "options": {"num_predict": 512},
    }, ensure_ascii=False).encode("utf-8")
    try:
        connection.request("POST", "/api/generate", body=payload,
                           headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status == 404:
            raise AppError(503, "필요한 모델이 없습니다. ollama list 결과를 확인해 주세요.")
        if response.status != 200:
            raise AppError(502, "Ollama가 요청을 처리하지 못했습니다.")
        raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise AppError(502, "Ollama 응답 크기가 허용 범위를 초과했습니다.")
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeError):
            raise AppError(502, "Ollama 응답 형식을 확인할 수 없습니다.")
        if not isinstance(data, dict) or not isinstance(data.get("response"), str) or not data["response"].strip():
            raise AppError(502, "Ollama에서 비어 있거나 잘못된 응답을 받았습니다.")
        return data["response"]
    except (TimeoutError, socket.timeout):
        raise AppError(504, "AI 응답 대기 시간이 초과되었습니다. 잠시 후 다시 시도해 주세요.")
    except (OSError, http.client.HTTPException):
        raise AppError(503, "Ollama에 연결하지 못했습니다. Ollama 실행 상태를 확인해 주세요.")
    finally:
        connection.close()


class LocalServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, address, model_call=None, data_root=None, rag_call=None, ingest_call=None, url_ingest_call=None,
                 domain_ingest_call=None, allowed_domains=None, domain_policy_path=None):
        super().__init__(address, Handler)
        self.model_call = call_ollama if model_call is None else model_call
        self.model_lock = threading.Lock()
        self.data_root = BASE / 'data/search_check_runs' if data_root is None else Path(data_root)
        self.rag_call = call_rag if rag_call is None else rag_call
        self.ingest_call = call_python_ingestion if ingest_call is None else ingest_call
        self.url_ingest_call = ingest_url if url_ingest_call is None else url_ingest_call
        self.domain_policy_path = DEFAULT_POLICY if domain_policy_path is None else Path(domain_policy_path)
        self.allowed_domains = load_domains(self.domain_policy_path) if allowed_domains is None else tuple(allowed_domains)
        self.domain_ingest_call = ingest_page if domain_ingest_call is None else domain_ingest_call


class Handler(BaseHTTPRequestHandler):
    server_version = "CustomAI/0.7.1"
    sys_version = ""

    def setup(self):
        super().setup()
        self.connection.settimeout(10)

    def send_bytes(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (OSError, TimeoutError):
            pass  # 브라우저가 연결을 닫은 경우 재전송하지 않는다.

    def send_json(self, status, data):
        self.send_bytes(status, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                        "application/json; charset=utf-8")

    def host_ok(self):
        port = self.server.server_address[1]
        allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if self.headers.get("Host", "") not in allowed:
            self.send_json(400, {"detail": "허용되지 않은 호스트입니다."})
            return False
        return True

    def do_GET(self):
        if not self.host_ok():
            return
        path = urlsplit(self.path).path
        if path == "/api/health":
            self.send_json(200, {"status": "ok", "stage": "rag-web-preview",
                                 "model": MODEL, "server": "python-stdlib"})
            return
        if path == '/api/documents':
            try:
                self.send_json(200, {'documents': list_documents(self.server.data_root)})
            except OSError:
                self.send_json(500, {'detail': '자료 목록을 읽지 못했습니다.'})
            return
        if path == '/api/supported-sources':
            self.send_json(200, {'sources': [{'url': url, 'title': title}
                                            for url, (title, _) in SOURCES.items()]})
            return
        if path == '/api/allowed-domains':
            self.send_json(200, {'domains': list(self.server.allowed_domains), 'mode': 'single-page',
                                 'max_pages_per_request': 1, 'can_add_domains': True})
            return
        if path.startswith('/api/documents/'):
            document_id = path[len('/api/documents/'):]
            try:
                store = get_document(self.server.data_root, document_id)
                self.send_json(200, {'id': document_id, 'document': store['document'],
                                     'chunk_count': len(store['chunks'])})
            except (OSError, ValueError, KeyError, TypeError):
                self.send_json(404, {'detail': '자료를 찾을 수 없거나 읽을 수 없습니다.'})
            return
        # 사용자 입력을 파일 경로로 연결하지 않고 허용 파일만 제공한다.
        files = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/static/app.js": ("app.js", "text/javascript; charset=utf-8"),
            "/static/style.css": ("style.css", "text/css; charset=utf-8"),
        }
        if path not in files:
            self.send_json(404, {"detail": "페이지를 찾을 수 없습니다."})
            return
        name, kind = files[path]
        try:
            content = (BASE / "static" / name).read_bytes()
        except OSError:
            self.send_json(500, {"detail": "static 폴더의 화면 파일을 확인해 주세요."})
            return
        self.send_bytes(200, content, kind)

    def do_POST(self):
        if not self.host_ok():
            return
        route = urlsplit(self.path).path
        if route not in {"/api/chat", "/api/rag", "/api/allowed-domains", "/api/documents/import-python", "/api/documents/import-url", "/api/documents/import-domain-url"}:
            self.send_json(404, {"detail": "API를 찾을 수 없습니다."})
            return
        port = self.server.server_address[1]
        origin = self.headers.get("Origin")
        if origin is not None and origin not in {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}:
            self.send_json(403, {"detail": "현재 로컬 화면에서 요청해 주세요."})
            return
        try:
            if self.headers.get("Transfer-Encoding"):
                raise AppError(400, "지원하지 않는 전송 형식입니다.")
            if self.headers.get_content_type() != "application/json":
                raise AppError(415, "JSON 형식으로 질문을 보내 주세요.")
            try:
                length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                raise AppError(400, "요청 크기가 올바르지 않습니다.")
            if length < 1 or length > MAX_BODY:
                raise AppError(413, "요청 크기가 허용 범위를 벗어났습니다.")
            raw = self.rfile.read(length)
            if len(raw) != length:
                raise AppError(400, "요청을 끝까지 읽지 못했습니다.")
            try:
                data = json.loads(raw)
            except (ValueError, UnicodeError):
                raise AppError(400, "JSON 형식을 확인해 주세요.")
            if route == '/api/allowed-domains':
                if not isinstance(data, dict) or set(data) != {'domain'} or urlsplit(self.path).query:
                    raise AppError(422, 'domain 필드에 도메인 이름 하나를 입력해 주세요.')
                if not self.server.model_lock.acquire(blocking=False):
                    raise AppError(409, '이전 등록 또는 질문을 처리 중입니다. 잠시 후 다시 시도해 주세요.')
                try:
                    try:
                        hosts, added = add_domain(data['domain'], self.server.domain_policy_path)
                        self.server.allowed_domains = hosts
                    except ValueError as exc:
                        raise AppError(422, str(exc))
                    except OSError:
                        raise AppError(500, '도메인 설정을 저장하지 못했습니다. 파일 권한과 저장 공간을 확인해 주세요.')
                finally:
                    self.server.model_lock.release()
                self.send_json(201 if added else 200, {'status': 'added' if added else 'exists',
                                                      'domain': data['domain'].strip().lower(),
                                                      'domains': list(hosts)})
                return
            if route in {'/api/documents/import-python', '/api/documents/import-url', '/api/documents/import-domain-url'}:
                source = None
                domain_request = route.endswith('/import-domain-url')
                if route.endswith('/import-python'):
                    if data != {} or not isinstance(data, dict) or urlsplit(self.path).query:
                        raise AppError(422, '등록 대상은 Python 공식 문서로 고정되어 있습니다. 빈 JSON 객체로 요청해 주세요.')
                else:
                    if not isinstance(data, dict) or set(data) != {'url'} or urlsplit(self.path).query:
                        raise AppError(422, 'url 필드 하나만 입력해 주세요.')
                    try:
                        source = (validate_page_url(data['url'], self.server.allowed_domains) if domain_request
                                  else validate_url(data['url']))
                        if domain_request and urlsplit(source).hostname == 'ko.javascript.info' and urlsplit(source).path == '/':
                            raise ValueError('사이트 첫 화면은 목차입니다. https://ko.javascript.info/intro 같은 강의 페이지를 입력해 주세요.')
                    except ValueError as exc:
                        raise AppError(422, str(exc))
                if not self.server.model_lock.acquire(blocking=False):
                    raise AppError(409, '이전 등록 또는 질문을 처리 중입니다. 잠시 후 다시 시도해 주세요.')
                try:
                    try:
                        result = (self.server.domain_ingest_call(source, self.server.data_root, self.server.allowed_domains)
                                  if domain_request else self.server.url_ingest_call(source, self.server.data_root) if source
                                  else self.server.ingest_call(self.server.data_root))
                    except PageExtractionError as exc:
                        raise AppError(422, '페이지 본문을 추출하지 못했습니다. ' + str(exc))
                    except (TimeoutError, socket.timeout):
                        raise AppError(504, '공식 문서 등록 시간이 초과되었습니다. 잠시 후 다시 시도해 주세요.')
                    except (OSError, http.client.HTTPException):
                        raise AppError(503, '등록을 완료하지 못했습니다. 공식 문서 연결·Ollama 실행·저장 공간 및 파일 권한을 확인해 주세요. 기존 자료는 유지됩니다.')
                    except (ValueError, RuntimeError):
                        raise AppError(502, '공식 문서를 확인·등록하지 못했습니다. 기존 자료는 그대로 사용할 수 있습니다.')
                finally:
                    self.server.model_lock.release()
                self.send_json(201 if result['status'] == 'registered' else 200, result)
                return
            message = data.get("message") if isinstance(data, dict) else None
            if not isinstance(message, str) or not message.strip() or len(message) > 1000:
                raise AppError(422, "질문을 1~1000자 이내로 입력해 주세요.")
            store = None
            if route == '/api/rag':
                document_id = data.get('document_id')
                try:
                    store = get_document(self.server.data_root, document_id)
                except (OSError, ValueError, KeyError, TypeError):
                    raise AppError(404, '선택한 자료를 찾을 수 없거나 읽을 수 없습니다.')
            if not self.server.model_lock.acquire(blocking=False):
                raise AppError(409, "이전 등록 또는 질문을 처리 중입니다. 잠시 후 다시 시도해 주세요.")
            try:
                if route == '/api/rag':
                    try:
                        result = self.server.rag_call(store, message.strip())
                    except (TimeoutError, socket.timeout):
                        raise AppError(504, 'AI 응답 대기 시간이 초과되었습니다.')
                    except (OSError, http.client.HTTPException):
                        raise AppError(503, 'Ollama 연결·모델 실행 상태를 확인해 주세요.')
                    except ValueError:
                        raise AppError(502, '검색·모델 응답 형식을 확인하지 못했습니다.')
                    result = dict(result, document_id=document_id, model=MODEL)
                else:
                    answer = self.server.model_call(message.strip())
                    result = {"answer": answer, "model": MODEL, "grounded": False}
            finally:
                self.server.model_lock.release()
            self.send_json(200, result)
        except AppError as exc:
            self.send_json(exc.status, {"detail": exc.detail})
        except (TimeoutError, socket.timeout):
            self.send_json(408, {"detail": "질문 전송 시간이 초과되었습니다."})
        except Exception:
            self.send_json(500, {"detail": "서버 처리 중 오류가 발생했습니다."})


def main():
    try:
        server = LocalServer(("127.0.0.1", 8000))
    except OSError as exc:
        print(f"Server could not start on 127.0.0.1:8000: {exc}")
        raise SystemExit(1)
    print("Custom AI: http://127.0.0.1:8000")
    print("Python standard library server. Stop: Ctrl+C")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
