"""허용 도메인 한 페이지의 수집 확인 또는 등록. --probe-only는 임베딩·등록을 하지 않는다."""
import argparse
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from domain_network import load_domains, validate_page_url, download_page
from domain_ingestion import extract_page, ingest_page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='https://ko.javascript.info/intro')
    parser.add_argument('--probe-only', action='store_true')
    args = parser.parse_args()
    domains = load_domains()
    source = validate_page_url(args.url, domains)
    if args.probe_only:
        raw = download_page(source, domains)
        folder = ROOT / 'data/domain_probe'
        folder.mkdir(parents=True, exist_ok=True)
        output = folder / (hashlib.sha256(raw).hexdigest() + '.html')
        if output.exists():
            if output.read_bytes() != raw:
                raise ValueError('기존 확인 파일과 내용이 다릅니다.')
        else:
            with output.open('xb') as stream:
                stream.write(raw)
        print('PROBE_HTML:', output.relative_to(ROOT), flush=True)
        title, text, region = extract_page(raw)
        print('TITLE:', title, flush=True)
        print('REGION:', region, flush=True)
        print('TEXT_CHARS:', len(text), flush=True)
        print('DOMAIN_PROBE_OK', flush=True)
        print('No embedding or document registration was performed.', flush=True)
    else:
        result = ingest_page(source, ROOT / 'data/search_check_runs', domains)
        print('DOMAIN_PAGE_' + result['status'].upper(), flush=True)
        for key, value in result['document'].items():
            print(key.upper() + ':', value, flush=True)


if __name__ == '__main__':
    main()
