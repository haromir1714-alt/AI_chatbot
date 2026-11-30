import argparse
import hashlib
import http.client
import ipaddress
import json
import queue
import re
import socket
import ssl
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.robotparser import RobotFileParser

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from document_registry import list_documents, get_document
from knowledge_store import (
    split_text, embed_texts, make_store, save_new_store, load_store, validate_store,
)
from rag import answer_question

HOST = "docs.python.org"
PAGE = "/3.12/tutorial/datastructures.html"
ALLOWED_PAGES = frozenset({PAGE, '/3.12/tutorial/controlflow.html'})
URL = "https://" + HOST + PAGE
SOURCE = URL + "#more-on-lists"
TITLE = "Python 3.12 list methods (공식 문서 발췌)"
AGENT = "CustomAI-TermProject"
METHODS = [
    "list.append", "list.extend", "list.insert", "list.remove",
    "list.pop", "list.clear", "list.index", "list.count",
    "list.sort", "list.reverse", "list.copy",
]


def public_ipv4(value):
    address = ipaddress.ip_address(value)
    return (
        address.version == 4
        and address.is_global
        and not address.is_multicast
        and not address.is_reserved
    )


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, ip, context):
        super().__init__(HOST, 443, timeout=8, context=context)
        self.target_ip = ip
        self.tls_context = context

    def connect(self):
        raw = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        raw.settimeout(8)
        try:
            raw.connect((self.target_ip, 443))
            self.sock = self.tls_context.wrap_socket(
                raw, server_hostname=HOST
            )
        except Exception:
            raw.close()
            raise


def fetch(path, limit, media_types, addresses, context):
    last_error = None
    for ip in addresses:
        connection = PinnedHTTPS(ip, context)
        try:
            connection.request(
                "GET", path,
                headers={
                    "User-Agent": AGENT,
                    "Accept-Encoding": "identity",
                },
            )
            response = connection.getresponse()
            if response.status != 200:
                raise ValueError(
                    f"HTTP {response.status}; redirects are not followed."
                )
            media_type = response.getheader(
                "Content-Type", ""
            ).split(";")[0].strip().lower()
            if media_type not in media_types:
                raise ValueError("Unexpected content type: " + media_type)
            encoding = response.getheader(
                "Content-Encoding", "identity"
            ).strip().lower()
            if encoding not in ("", "identity"):
                raise ValueError("Compressed responses are not supported yet.")
            length = response.getheader("Content-Length", "")
            if length.isdecimal() and int(length) > limit:
                raise ValueError("Response exceeds the size limit.")
            body = response.read(limit + 1)
            if len(body) > limit:
                raise ValueError("Response exceeds the size limit.")
            return body
        except ssl.SSLCertVerificationError:
            raise
        except (OSError, http.client.HTTPException) as exc:
            last_error = exc
        finally:
            connection.close()
    detail = f" ({type(last_error).__name__}: {last_error})" if last_error else ""
    raise OSError("Could not connect to a validated public address." + detail) from last_error


def download():
    """기존 리스트 수집 CLI용 고정 페이지 진입점."""
    return download_page(PAGE)


def download_page(page):
    """Network worker writes no files. CLI waiting limit covers DNS too."""
    if not isinstance(page, str) or page not in ALLOWED_PAGES:
        raise ValueError('Unsupported official page path.')
    output = queue.Queue(maxsize=1)

    def worker():
        try:
            records = socket.getaddrinfo(
                HOST, 443,
                family=socket.AF_INET,
                type=socket.SOCK_STREAM,
            )
            addresses = list(dict.fromkeys(
                record[4][0] for record in records
            ))
            if not addresses or not all(public_ipv4(ip) for ip in addresses):
                raise ValueError("Non-public IPv4 DNS result rejected.")
            context = ssl.create_default_context()
            robots_bytes = fetch(
                "/robots.txt", 65536, {"text/plain"},
                addresses, context,
            )
            robots = RobotFileParser()
            robots.set_url("https://" + HOST + "/robots.txt")
            robots.parse(robots_bytes.decode("utf-8-sig").splitlines())
            if not robots.can_fetch(AGENT, 'https://' + HOST + page):
                raise ValueError("robots.txt does not allow this request.")
            delay = robots.crawl_delay(AGENT) or 0
            rate = robots.request_rate(AGENT)
            if rate and rate.requests > 0:
                delay = max(delay, rate.seconds / rate.requests)
            if delay > 10:
                raise ValueError("Site requires a longer request interval.")
            time.sleep(max(1, delay))
            body = fetch(
                page, 1024 * 1024, {"text/html"},
                addresses, context,
            )
            output.put(("ok", body))
        except Exception as exc:
            output.put(("error", type(exc).__name__ + ": " + str(exc)))

    threading.Thread(target=worker, daemon=True).start()
    try:
        status, value = output.get(timeout=45)
    except queue.Empty:
        raise TimeoutError("Network phase exceeded 45 seconds.")
    if status != "ok":
        raise RuntimeError(value)
    return value


from python_methods_parser import MethodParser


def local_checks():
    if public_ipv4("127.0.0.1") or public_ipv4("10.0.0.1"):
        raise RuntimeError("Address guard check failed.")
    if not public_ipv4("8.8.8.8"):
        raise RuntimeError("Public address check failed.")
    parser = MethodParser()
    parser.feed(
        '<dl class="py method"><dt id="list.append">'
        'list.append(x)</dt><dd><p>Add an item to the end of the list.'
        '</p></dd></dl>'
    )
    if "Add an item" not in parser.methods.get("list.append", ""):
        raise RuntimeError("HTML parser check failed.")
    print("LOCAL_GUARDS_OK", flush=True)


def register_document(raw, data_root, embedder=embed_texts):
    """공식 문서 추출·등록. 같은 출처와 본문이면 기존 원문·벡터를 재사용한다."""
    parser = MethodParser()
    parser.feed(raw.decode("utf-8-sig"))
    parser.close()
    missing = [name for name in METHODS if name not in parser.methods]
    if missing:
        raise ValueError("Expected method definitions not found: " + ", ".join(missing))
    text = "\n\n".join(parser.methods[name] for name in METHODS)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    data_root = Path(data_root)
    print("METHOD_COUNT:", len(METHODS), flush=True)

    ident = None
    for item in list_documents(data_root):
        if item["source"] != SOURCE:
            continue
        existing = get_document(data_root, item["id"])
        if existing["document"]["sha256"] == digest:
            ident = item["id"]
            break

    if ident is None:
        chunks = split_text(text, max_chars=180)
        if len(chunks) > 64:
            raise ValueError("Initial extract exceeds the 64-chunk limit.")
        vectors = []
        for start in range(0, len(chunks), 8):
            print(
                f"EMBED_BATCH: {start // 8 + 1}/{(len(chunks) + 7) // 8}",
                flush=True,
            )
            vectors.extend(embedder(
                [chunk["text"] for chunk in chunks[start:start + 8]]
            ))
        store = make_store(text, TITLE, SOURCE, chunks, vectors)
        store["document"].update({
            "fetch_url": URL,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "html_sha256": hashlib.sha256(raw).hexdigest(),
            "extraction_scope": "Eleven list method definitions only",
            "normalization": "HTML whitespace normalized; offsets refer to extracted text",
        })
        validate_store(store)
        ident = uuid.uuid4().hex
        folder = data_root / ident
        folder.mkdir(parents=True, exist_ok=False)
        save_new_store(folder / "store.json", store)
        return ident, len(chunks), True
    else:
        return ident, len(existing["chunks"]), False



def main():
    cli = argparse.ArgumentParser(description="Fixed official Python list-methods collector")
    cli.add_argument("--ingest-only", action="store_true", help="Register or reuse the document without running LLM questions")
    args = cli.parse_args()
    local_checks()
    print("Fetching robots policy and the fixed official page...", flush=True)
    raw = download()
    print("NETWORK_POLICY_OK", flush=True)

    data_root = ROOT / "data/search_check_runs"
    ident, _, added = register_document(raw, data_root)
    print("PYTHON_DOC_REGISTERED" if added else "PYTHON_DOC_ALREADY_EXISTS", flush=True)

    path = data_root / ident / "store.json"
    store = load_store(path)
    print("DOCUMENT:", store["document"]["title"], flush=True)
    print("DOCUMENT_ID:", ident, flush=True)
    print("CHUNK_COUNT:", len(store["chunks"]), flush=True)
    print("DATA_FILE:", path.relative_to(ROOT), flush=True)
    print("SOURCE_URL:", SOURCE, flush=True)
    if args.ingest_only:
        print("INGEST_ONLY_OK", flush=True)
        return

    cases = [
        ("list.append(x)는 무엇을 하나요?", "grounded", ["end of the list"]),
        ("list.extend(iterable)는 무엇을 하나요?", "grounded", ["from the iterable"]),
        ("이 문서에서 파이썬을 만든 사람은 누구라고 설명하나요?", "insufficient", []),
    ]
    question_vectors = embed_texts([case[0] for case in cases])
    passed = 0
    for index, (question, expected, markers) in enumerate(cases):
        print("\nQUESTION:", question, flush=True)
        result = answer_question(store, question, question_vectors[index])
        ok = result["status"] == expected
        if expected == "grounded":
            ok = ok and bool(result["sources"]) and all(
                marker in result["answer"] for marker in markers
            )
        else:
            ok = ok and not result["sources"]
        passed += int(ok)
        print("STATUS:", result["status"], flush=True)
        print("ANSWER:", result["answer"], flush=True)
        if "validation_error" in result:
            print("VALIDATION_ERROR:", result["validation_error"], flush=True)
        print("CASE_CHECK:", "PASS" if ok else "REVIEW", flush=True)

    print(f"\nPYTHON_RAG_CASES_PASSED={passed}/3")
    print("PYTHON_RAG_CHECK_OK" if passed == 3 else "PYTHON_RAG_CHECK_REVIEW")

    log = ROOT / "docs/ai_log.md"
    log.parent.mkdir(exist_ok=True)
    with log.open("a", encoding="utf-8") as stream:
        stream.write(
            "\n\n## OFFICIAL_PYTHON_INGEST_"
            + datetime.now(timezone.utc).isoformat()
            + "\n- Source: " + SOURCE
            + "\n- Document ID: " + ident
            + "\n- Method definitions: 11"
            + "\n- Actual CLI RAG cases: " + str(passed) + "/3"
            + "\n- Fixed official HTTPS target; public IPv4 pinning, TLS,"
            " robots, no redirects, identity encoding and size limits."
            + "\n- This does not implement arbitrary URL collection."
            + "\n- Quotes and offsets refer to normalized extracted text."
            + "\n- Web display remains to be checked.\n"
        )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("INGEST_FAILED:", type(exc).__name__, str(exc), flush=True)
        raise
