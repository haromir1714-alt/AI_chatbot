"""실제 저장 메타데이터를 읽고 화면 재생을 검사한다. 문서·모델은 변경하지 않는다."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.check_document_identity import main


if __name__ == '__main__':
    raise SystemExit(main(replay_script='check_document_metadata_dom.cjs',
                         record_prefix='document_metadata',
                         success_label='DOCUMENT_METADATA_CHECK_OK'))
