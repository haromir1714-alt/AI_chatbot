"""파서 설치 도구의 변경 범위·재실행·실패 복원 검사."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import fix_python_methods_parser as installer

SOURCE = '''from html.parser import HTMLParser
SENTINEL = "preserve this setting"
class MethodParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.methods = {}
def local_checks():
    return SENTINEL
if __name__ == "__main__":
    raise RuntimeError("must not run network work in installation check")
'''


class ParserPatchTests(unittest.TestCase):
    def test_only_parser_definition_replaced(self):
        updated = installer.replace_parser(SOURCE)
        self.assertIn('from python_methods_parser import MethodParser', updated)
        self.assertNotIn('class MethodParser', updated)
        scope = {'__name__': 'patch_test'}
        exec(compile(updated,'<fixture>','exec'),scope)
        self.assertEqual(scope['local_checks'](),'preserve this setting')

    def test_second_install_is_idempotent(self):
        updated = installer.replace_parser(SOURCE)
        self.assertEqual(installer.replace_parser(updated),updated)

    def test_unexpected_source_rejected(self):
        with self.assertRaises(ValueError):
            installer.replace_parser('VALUE = 1\n')
        with self.assertRaises(ValueError):
            installer.replace_parser(SOURCE.replace('MethodParser(HTMLParser)','MethodParser(object)'))

    def test_failed_test_run_restores_target(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/'ingest_python_methods.py'
            target.write_text(SOURCE,encoding='utf-8')
            with patch.object(installer,'TARGET',target), patch.object(
                installer.subprocess,'run',side_effect=subprocess.CalledProcessError(1,['mock'])
            ):
                with self.assertRaises(subprocess.CalledProcessError):
                    installer.main()
            self.assertEqual(target.read_text(),SOURCE)
            self.assertEqual(len(list(Path(folder).glob('*.bak_parser_*'))),1)


if __name__ == '__main__':
    unittest.main()
