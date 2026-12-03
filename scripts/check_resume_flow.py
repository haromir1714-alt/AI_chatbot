"""저장된 자료로 다섯 실제 질문과 화면 전환을 검사한다. URL 재수집은 하지 않는다."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.check_evidence_navigation import main

CASES = [
    ('0daf8c3575ea439eb24678afa36d5184', '자바스크립트는 무엇을 하기 위해 만들어진 언어인가요?', 'grounded', '생동감'),
    ('3649a874f53a4fc6bd55d3ab81ec9d01', 'list.append(x)는 무엇을 하나요?', 'grounded', 'end of the list'),
    ('718a42b06f7e4c0ca88c3dfdce55dcec', '평일 도서관은 몇 시에 열고 몇 시에 닫나요?', 'grounded', '오전 9시'),
    ('3649a874f53a4fc6bd55d3ab81ec9d01', 'list.extend(iterable)는 무엇을 하나요?', 'grounded', 'from the iterable'),
    ('0daf8c3575ea439eb24678afa36d5184', '도서관의 평일 운영 시간은 어떻게 되나요?', 'insufficient', '')
]


if __name__ == '__main__':
    raise SystemExit(main(cases=CASES, record_prefix='resume_flow', replay_script='check_resume_dom.cjs',
                         success_label='RESUME_FLOW_CHECK_OK', static_markers=['requestJSON', '웹 서버에 연결하지 못했습니다.']))
