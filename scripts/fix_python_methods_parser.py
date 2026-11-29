"""기존 수집 스크립트의 파서만 교체하고 검사 실패 시 복원한다."""
import ast
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / 'scripts/ingest_python_methods.py'
IMPORT = 'from python_methods_parser import MethodParser'


def replace_parser(source):
    tree = ast.parse(source)
    existing = [node for node in tree.body if isinstance(node, ast.ImportFrom)
                and node.module == 'python_methods_parser'
                and any(item.name == 'MethodParser' for item in node.names)]
    classes = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'MethodParser']
    if existing and not classes:
        return source
    if len(classes) != 1 or existing:
        raise ValueError('Expected exactly one MethodParser class. No files changed.')
    node = classes[0]
    if not any(isinstance(base, ast.Name) and base.id == 'HTMLParser' for base in node.bases):
        raise ValueError('Unexpected parser base class. No files changed.')
    lines = source.splitlines(keepends=True)
    lines[node.lineno - 1:node.end_lineno] = [IMPORT + '\n']
    updated = ''.join(lines)
    compile(updated, str(TARGET), 'exec')
    # 파서 이외의 프로그램 구조가 유지되는지도 검사한다.
    expected = ast.Module(body=[item for item in tree.body if item is not node], type_ignores=[])
    new_tree = ast.parse(updated)
    actual = ast.Module(body=[item for item in new_tree.body if not (
        isinstance(item, ast.ImportFrom) and item.module == 'python_methods_parser'
    )], type_ignores=[])
    if ast.dump(expected) != ast.dump(actual):
        raise ValueError('Unexpected changes outside parser. No files changed.')
    return updated


def main():
    original = TARGET.read_text(encoding='utf-8')
    updated = replace_parser(original)
    changed = updated != original
    if changed:
        backup = TARGET.with_name(TARGET.name + '.bak_parser_' + str(time.time_ns()))
        with backup.open('x', encoding='utf-8') as stream:
            stream.write(original)
        print('BACKUP:', backup, flush=True)
    else:
        print('PARSER_PATCH_ALREADY_APPLIED', flush=True)
    try:
        if changed:
            TARGET.write_text(updated, encoding='utf-8')
        subprocess.run(
            [sys.executable, '-m', 'unittest', 'tests.test_python_methods_parser', '-v'],
            cwd=ROOT, check=True,
        )
        subprocess.run([
            sys.executable, '-c',
            "import runpy,sys; m=runpy.run_path(sys.argv[1],run_name='parser_install_check'); m['local_checks']()",
            str(TARGET),
        ], cwd=ROOT, check=True)
    except Exception:
        if changed:
            TARGET.write_text(original, encoding='utf-8')
            print('PARSER_PATCH_ROLLED_BACK', flush=True)
        raise
    print('PARSER_FIX_OK', flush=True)
    print('Next: python scripts/ingest_python_methods.py', flush=True)


if __name__ == '__main__':
    main()
