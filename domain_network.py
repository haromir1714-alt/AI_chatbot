"""허용한 호스트의 HTTPS 페이지 한 개를 공개 IP에 고정하여 읽는다."""
import http.client
import ipaddress
import json
import os
from pathlib import Path
import queue
import re
import socket
import ssl
import threading
import time
import uuid
from urllib.parse import urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

AGENT = 'CustomAI-TermProject'
DEFAULT_POLICY = Path(__file__).resolve().parent / 'allowed_domains.json'


def normalize_domain(value):
    if not isinstance(value, str):
        raise ValueError('도메인은 문자열이어야 합니다.')
    host = value.strip().lower()
    labels = host.split('.')
    if (not host.isascii() or len(host) > 253 or len(labels) < 2
            or not re.fullmatch(r'[a-z][a-z0-9-]{1,62}', labels[-1])
            or any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', part) for part in labels)):
        raise ValueError('정확한 호스트 이름만 지정해 주세요. URL·IP·와일드카드는 사용할 수 없습니다.')
    return host


def load_domains(path=DEFAULT_POLICY):
    path = Path(path)
    if not path.exists():
        return ()
    if path.stat().st_size > 16384:
        raise ValueError('도메인 설정이 너무 큽니다.')
    data = json.loads(path.read_text(encoding='utf-8'))
    if (not isinstance(data, dict) or set(data) != {'version', 'domains'} or type(data['version']) is not int or data['version'] != 1
            or not isinstance(data['domains'], list) or len(data['domains']) > 20):
        raise ValueError('도메인 설정 형식을 확인해 주세요.')
    hosts = tuple(normalize_domain(item) for item in data['domains'])
    if len(hosts) != len(set(hosts)):
        raise ValueError('도메인 설정에 중복이 있습니다.')
    return hosts


def add_domain(value, path=DEFAULT_POLICY):
    """도메인 목록을 원자적으로 갱신한다. 실제 페이지 수집은 수행하지 않는다."""
    host = normalize_domain(value)
    path = Path(path)
    if path.is_symlink():
        raise ValueError('도메인 설정 경로를 확인해 주세요.')
    hosts = load_domains(path)
    if host in hosts:
        return hosts, False
    if len(hosts) >= 20:
        raise ValueError('도메인은 최대20개까지 등록할 수 있습니다.')
    updated = (*hosts, host)
    raw = json.dumps({'version': 1, 'domains': list(updated)}, ensure_ascii=False, indent=2) + '\n'
    temp = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
    try:
        with temp.open('x', encoding='utf-8') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()
    return updated, True


def validate_page_url(value, allowed_domains):
    if not isinstance(value, str) or len(value) > 2048:
        raise ValueError('허용 도메인의 HTTPS 페이지 URL을 입력해 주세요.')
    value = value.strip()
    if (not value.isascii() or any(ord(c) < 33 or ord(c) == 127 for c in value)
            or '\\' in value or '%' in value):
        raise ValueError('일반 영문 경로의 페이지 URL을 입력해 주세요.')
    try:
        parts = urlsplit(value)
        host = normalize_domain(parts.netloc)
        if parts.scheme.lower() != 'https' or host not in allowed_domains or parts.query or parts.fragment:
            raise ValueError()
        path = parts.path or '/'
        if not path.startswith('/') or path.startswith('//') or any(p in {'.', '..'} for p in path.split('/')):
            raise ValueError()
    except (ValueError, TypeError):
        raise ValueError('허용 목록의 정확한 HTTPS 호스트와 페이지 경로를 입력해 주세요. 포트·쿼리·#구간은 지원하지 않습니다.') from None
    return urlunsplit(('https', host, path, '', ''))


def public_address(value):
    address = ipaddress.ip_address(value)
    return (address.is_global and not address.is_multicast and not address.is_reserved
            and not getattr(address, 'is_site_local', False)
            and getattr(address, 'ipv4_mapped', None) is None)


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, address, context, timeout):
        super().__init__(host, 443, timeout=timeout, context=context)
        self.address = address
        self.tls_context = context

    def connect(self):
        family = socket.AF_INET6 if ipaddress.ip_address(self.address).version == 6 else socket.AF_INET
        raw = socket.socket(family, socket.SOCK_STREAM)
        raw.settimeout(self.timeout)
        try:
            target = (self.address, 443, 0, 0) if family == socket.AF_INET6 else (self.address, 443)
            raw.connect(target)
            self.sock = self.tls_context.wrap_socket(raw, server_hostname=self.host)
        except BaseException:
            raw.close()
            raise


def fetch(host, path, addresses, context, deadline, limit, media_types, robots=False):
    last_error = None
    for address in addresses:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError('수집 제한 시간을 초과했습니다.')
        connection = PinnedHTTPS(host, address, context, min(8, remaining))
        try:
            connection.request('GET', path, headers={'User-Agent': AGENT, 'Accept-Encoding': 'identity'})
            response = connection.getresponse()
            if robots and response.status in {404, 410}:
                return b''
            if response.status != 200:
                raise ValueError('페이지 또는 robots 응답을 확인하지 못했습니다. 리다이렉트는 따라가지 않습니다.')
            if response.getheader('Content-Type', '').split(';')[0].strip().lower() not in media_types:
                raise ValueError('지원하지 않는 문서 형식입니다.')
            if response.getheader('Content-Encoding', 'identity').strip().lower() not in {'', 'identity'}:
                raise ValueError('압축된 응답은 현재 수집하지 않습니다.')
            length = response.getheader('Content-Length', '')
            if length and (not length.isdecimal() or int(length) > limit):
                raise ValueError('응답 크기 제한을 초과했거나 크기 정보가 잘못됐습니다.')
            blocks, size = [], 0
            while True:
                if time.monotonic() >= deadline:
                    raise TimeoutError('수집 제한 시간을 초과했습니다.')
                block = response.read(min(65536, limit + 1 - size))
                if not block:
                    break
                blocks.append(block)
                size += len(block)
                if size > limit:
                    raise ValueError('응답 크기 제한을 초과했습니다.')
            return b''.join(blocks)
        except ssl.SSLCertVerificationError:
            raise
        except TimeoutError:
            raise
        except (OSError, http.client.HTTPException) as exc:
            last_error = exc
        finally:
            connection.close()
    raise OSError('공개 주소에 연결하지 못했습니다.') from last_error


def download_page(url, allowed_domains):
    source = validate_page_url(url, allowed_domains)
    parts = urlsplit(source)
    output = queue.Queue(maxsize=1)
    cancelled = threading.Event()
    deadline = time.monotonic() + 45

    def worker():
        try:
            records = socket.getaddrinfo(parts.hostname, 443, family=socket.AF_UNSPEC, type=socket.SOCK_STREAM)
            addresses = list(dict.fromkeys(record[4][0] for record in records))
            if not addresses or not all(public_address(address) for address in addresses):
                raise ValueError('공개 IP만 수집할 수 있습니다.')
            if cancelled.is_set():
                return
            context = ssl.create_default_context()
            raw = fetch(parts.hostname, '/robots.txt', addresses, context, deadline, 65536, {'text/plain'}, robots=True)
            policy = RobotFileParser()
            policy.set_url('https://' + parts.hostname + '/robots.txt')
            policy.parse(raw.decode('utf-8-sig').splitlines())
            if not policy.can_fetch(AGENT, source):
                raise ValueError('사이트의 robots 정책에 따라 수집하지 않았습니다.')
            delay = max(1, policy.crawl_delay(AGENT) or 0)
            rate = policy.request_rate(AGENT)
            if rate and rate.requests > 0:
                delay = max(delay, rate.seconds / rate.requests)
            if delay > 10 or time.monotonic() + delay >= deadline:
                raise ValueError('사이트가 요구한 요청 간격을 현재 제한 안에서 지킬 수 없습니다.')
            if cancelled.wait(delay):
                return
            body = fetch(parts.hostname, parts.path, addresses, context, deadline, 1024 * 1024,
                         {'text/html', 'application/xhtml+xml'})
            output.put(('ok', body))
        except Exception as exc:
            output.put(('error', exc))

    threading.Thread(target=worker, daemon=True).start()
    try:
        status, result = output.get(timeout=45)
    except queue.Empty:
        cancelled.set()
        raise TimeoutError('수집 네트워크 단계가45초를 초과했습니다.') from None
    if status == 'error':
        raise result
    return result
