"""실제 서버 검증용 공통 HTTP·저장 파일 점검 함수."""
import hashlib
import http.client
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def hashes():
    return {p.parent.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((ROOT / 'data/search_check_runs').glob('*/store.json'))}


def request(method, path, data=None):
    connection = http.client.HTTPConnection('127.0.0.1', 8000, timeout=240)
    try:
        body = json.dumps(data, ensure_ascii=False).encode('utf-8') if method == 'POST' else None
        connection.request(method, path, body, {'Content-Type': 'application/json'})
        response = connection.getresponse()
        return response.status, json.loads(response.read())
    finally:
        connection.close()


def static_check(path, markers):
    connection = http.client.HTTPConnection('127.0.0.1', 8000, timeout=10)
    try:
        connection.request('GET', path)
        response = connection.getresponse()
        source = response.read().decode('utf-8')
        return (response.status == 200 and response.getheader('Cache-Control') == 'no-store'
                and all(marker in source for marker in markers))
    finally:
        connection.close()
