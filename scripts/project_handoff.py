"""다른 환경으로 옮길 때 사용하는 자료 스냅샷과 비파괴 복원 도구."""
import argparse
from datetime import datetime, timezone, timedelta
import hashlib
import http.client
import json
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from knowledge_store import load_store, MAX_STORE_BYTES
from document_registry import list_documents, ID_PATTERN
from domain_network import load_domains, normalize_domain, validate_page_url

MODELS = ('qwen3:4b-instruct-2507-q4_K_M', 'qwen3-embedding:0.6b')
REMOTE = 'https://github.com/haromir1714-alt/AI_chatbot.git'
# 기존 자료 ID는 구형 체크포인트 호환용이다. 현재 존재하는 자료와 허용 도메인 수집 자료만 이전한다.
KNOWN = {
    '718a42b06f7e4c0ca88c3dfdce55dcec': 'sample://library_guide',
    '2a801a94f2b540bd8e0895db19f53ad4': 'sample://evening_library_guide',
    '3649a874f53a4fc6bd55d3ab81ec9d01':
        'https://docs.python.org/3.12/tutorial/datastructures.html#more-on-lists',
    '37715b8a504249a192cf722961f61a3d':
        'https://docs.python.org/3.12/tutorial/datastructures.html#using-lists-as-stacks',
    'cc9248d0bc5742368b54f9397d0512ed':
        'https://docs.python.org/3.12/tutorial/datastructures.html#using-lists-as-queues',
    '0f12dfd41fb542b4af45152dc7916285':
        'https://docs.python.org/3.12/tutorial/controlflow.html#if-statements',
    '3619ad35d5e141f19c82c97bc5d6fc6c':
        'https://docs.python.org/3.12/tutorial/controlflow.html#for-statements',
    '3e9a3235596841a19b55f7210d44b9a8':
        'https://docs.python.org/3.12/tutorial/controlflow.html#the-range-function',
}
IGNORE = '''
# Project handoff: generated environments, raw data and local backups
/.venv/
/venv/
__pycache__/
*.py[cod]
.env
.env.*
!.env.example
/data/
/models/
/.ollama/
*.log
*.bak*
*.zip
/tmp/
'''


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def path_inside(root, relative):
    root = Path(root).resolve()
    path = root / relative
    if not path.resolve().is_relative_to(root):
        raise ValueError('Path escapes project root.')
    for part in [path, *path.parents]:
        if part == root:
            break
        if part.is_symlink():
            raise ValueError('Symlink paths are not supported: ' + relative)
    return path


def atomic_write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.handoff-tmp')
    created = False
    try:
        with temp.open('xb') as stream:
            created = True
            stream.write(raw)
        temp.replace(path)
    finally:
        if created and temp.exists():
            temp.unlink()


def model_metadata():
    connection = http.client.HTTPConnection('127.0.0.1', 11434, timeout=5)
    try:
        connection.request('GET', '/api/tags')
        response = connection.getresponse()
        raw = response.read(1024 * 1024 + 1)
        if response.status != 200 or len(raw) > 1024 * 1024:
            raise ValueError('Unexpected Ollama model list response.')
        data = json.loads(raw)
        return {item['name']: item.get('digest') for item in data['models']
                if isinstance(item, dict) and item.get('name') in MODELS}
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
        return {}
    finally:
        connection.close()


def snapshot(root=ROOT, digests=None):
    root = Path(root)
    prepared = []
    for ident, source in KNOWN.items():
        origin = path_inside(root, 'data/search_check_runs/' + ident + '/store.json')
        if not origin.exists():
            continue
        store = load_store(origin)
        if store['document']['source'] != source:
            raise ValueError('Source does not match known document: ' + ident)
        raw = origin.read_bytes()
        relative = 'handoff/stores/' + ident + '.json'
        prepared.append((path_inside(root, relative), raw, {
            'id': ident, 'path': relative, 'sha256': sha(raw),
            'source': source, 'title': store['document']['title'],
            'chunks': len(store['chunks']),
        }))
    domains = load_domains(root / 'allowed_domains.json')
    extra = []
    for item in list_documents(root / 'data/search_check_runs'):
        if item['id'] in KNOWN:
            continue
        origin = path_inside(root, 'data/search_check_runs/' + item['id'] + '/store.json')
        store = load_store(origin)
        if store['document'].get('ingestion_kind') != 'allowed-domain-page-v1':
            continue
        try:
            source = validate_page_url(item['source'], domains)
        except ValueError:
            print('SNAPSHOT_DOMAIN_SOURCE_SKIPPED:', item['id'])
            continue
        raw = origin.read_bytes()
        relative = 'handoff/stores/' + item['id'] + '.json'
        extra.append((path_inside(root, relative), raw, {'id': item['id'], 'path': relative,
            'sha256': sha(raw), 'source': source, 'title': item['title'], 'chunks': item['chunk_count']}))
    prepared.extend(extra)
    if len(prepared) > 200:
        raise ValueError('Snapshot document limit exceeded.')
    if not prepared:
        raise ValueError('No known stores found. Existing snapshot was preserved.')
    manifest = {
        'version': 2 if extra else 1,
        'created_kst': datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds'),
        'python': platform.python_version(),
        'models': list(MODELS), 'model_digests': digests or {},
        'embedding_dimension': 1024,
        'stores': [item[2] for item in prepared],
    }
    if extra:
        manifest['allowed_domains'] = list(domains)
    for path, raw, _ in prepared:
        atomic_write(path, raw)
    manifest_path = path_inside(root, 'handoff/manifest.json')
    atomic_write(manifest_path, json.dumps(manifest, ensure_ascii=False, indent=2).encode('utf-8'))
    ignore_path = path_inside(root, '.gitignore')
    existing = ignore_path.read_text(encoding='utf-8') if ignore_path.exists() else ''
    if '# Project handoff:' not in existing:
        atomic_write(ignore_path, (existing.rstrip() + '\n' + IGNORE).encode('utf-8'))
    return manifest


def check(root=ROOT):
    root = Path(root)
    path = path_inside(root, 'handoff/manifest.json')
    if path.stat().st_size > 1024 * 1024:
        raise ValueError('Manifest is too large.')
    manifest = json.loads(path.read_text(encoding='utf-8'))
    if (not isinstance(manifest, dict) or type(manifest.get('version')) is not int
            or manifest.get('version') not in {1, 2} or manifest.get('models') != list(MODELS)
            or manifest.get('embedding_dimension') != 1024):
        raise ValueError('Unsupported snapshot settings.')
    entries = manifest.get('stores')
    version = manifest['version']
    domains = manifest.get('allowed_domains', []) if version == 2 else []
    if (not isinstance(domains, list) or len(domains) > 20
            or any(not isinstance(host, str) or normalize_domain(host) != host for host in domains)
            or len(set(domains)) != len(domains)):
        raise ValueError('Invalid snapshot domain policy.')
    if not isinstance(entries, list) or not 1 <= len(entries) <= (200 if version == 2 else len(KNOWN)):
        raise ValueError('Invalid snapshot document count.')
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError('Invalid manifest entry.')
        ident = entry.get('id')
        if (not isinstance(ident, str) or ID_PATTERN.fullmatch(ident) is None or ident in seen
                or (version == 1 and ident not in KNOWN)):
            raise ValueError('Unknown or duplicate document ID.')
        seen.add(ident)
        expected_path = 'handoff/stores/' + ident + '.json'
        if entry.get('path') != expected_path:
            raise ValueError('Unexpected snapshot path.')
        source_path = path_inside(root, expected_path)
        if source_path.stat().st_size > MAX_STORE_BYTES:
            raise ValueError('Snapshot store is too large.')
        raw = source_path.read_bytes()
        if sha(raw) != entry.get('sha256'):
            raise ValueError('Snapshot hash mismatch: ' + ident)
        store = load_store(source_path)
        source = store['document']['source']
        if ident in KNOWN:
            valid_source = source == KNOWN[ident]
        else:
            valid_source = (store['document'].get('ingestion_kind') == 'allowed-domain-page-v1'
                            and validate_page_url(source, domains) == source)
        if not valid_source or entry.get('source') != source:
            raise ValueError('Unexpected document source.')
    return manifest


def restore(root=ROOT):
    root = Path(root)
    manifest = check(root)
    pending = []
    # 전체 충돌 검사를 먼저 수행하므로 기존 자료와 다르면 아무것도 쓰지 않는다.
    for entry in manifest['stores']:
        target = path_inside(root, 'data/search_check_runs/' + entry['id'] + '/store.json')
        if target.exists():
            if sha(target.read_bytes()) != entry['sha256']:
                raise ValueError('Existing store differs; preserved: ' + entry['id'])
            continue
        raw = path_inside(root, entry['path']).read_bytes()
        pending.append((target, raw))
    for target, raw in pending:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(raw)
    return len(pending), len(manifest['stores'])


def setup_git(root=ROOT):
    root = Path(root).resolve()
    def git(*args, required=True):
        return subprocess.run(['git', '-C', str(root), *args], check=required,
                              capture_output=True, text=True, encoding='utf-8')
    if not (root / '.git').exists():
        git('init', '-b', 'main')
    actual = Path(git('rev-parse', '--show-toplevel').stdout.strip()).resolve()
    if actual != root:
        raise ValueError('Git root differs from project folder.')
    origin = git('remote', 'get-url', 'origin', required=False)
    if origin.returncode == 0:
        if origin.stdout.strip().removesuffix('.git') != REMOTE.removesuffix('.git'):
            raise ValueError('Existing origin differs. Existing remote was preserved.')
    else:
        git('remote', 'add', 'origin', REMOTE)
    print('GIT_SETUP_OK')
    print('ORIGIN:', REMOTE)
    print('BRANCH:', git('branch', '--show-current').stdout.strip())
    print('No commit or push was performed.')


def check_models(root=ROOT, installed=None):
    manifest = check(root)
    installed = model_metadata() if installed is None else installed
    for name in MODELS:
        if not installed.get(name):
            raise ValueError('Model unavailable: ' + name)
        previous = manifest.get('model_digests', {}).get(name)
        if previous and previous != installed[name]:
            raise ValueError('Model digest changed; revalidation required: ' + name)
        if not previous:
            print('MODEL_DIGEST_BASELINE_MISSING:', name)
    print('MODEL_CHECK_OK')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['snapshot', 'check', 'restore', 'git-setup', 'models'])
    args = parser.parse_args()
    try:
        if args.action == 'snapshot':
            manifest = snapshot(digests=model_metadata())
            print('HANDOFF_SNAPSHOT_OK')
            print('DOCUMENT_COUNT:', len(manifest['stores']))
            print('MODEL_DIGEST_COUNT:', len(manifest['model_digests']))
            print('Review docs/HANDOFF.md and git status before committing.')
        elif args.action == 'check':
            manifest = check()
            print('HANDOFF_CHECK_OK')
            print('DOCUMENT_COUNT:', len(manifest['stores']))
        elif args.action == 'restore':
            added, total = restore()
            print('HANDOFF_RESTORE_OK')
            print('RESTORED:', added, 'TOTAL:', total)
        elif args.action == 'git-setup':
            setup_git()
        else:
            check_models()
    except (OSError, ValueError, TypeError, KeyError, subprocess.CalledProcessError) as exc:
        print('HANDOFF_FAILED:', exc)
        raise SystemExit(1)


if __name__ == '__main__':
    main()
