"""실제 HTML과 같은 구조의 합성 회귀 검사. 네트워크·모델 호출 없음."""
import unittest
from python_methods_parser import MethodParser


class PythonMethodParserTests(unittest.TestCase):
    def parse(self, text):
        parser = MethodParser()
        parser.feed(text)
        parser.close()
        return parser.methods

    def block(self, signature='list.append(x)', description='Append sample evidence.', ident=''):
        attr = f' id="{ident}"' if ident else ''
        return f'<dl class="py method"><dt{attr}>{signature}</dt><dd><p>{description}</p></dd></dl>'

    def test_missing_id_with_inline_spans(self):
        text = self.block('<span>list.</span><span>append</span>(<em>x</em>)')
        self.assertEqual(self.parse(text)['list.append'], 'list.append(x)\nAppend sample evidence.')

    def test_existing_id_supported(self):
        self.assertIn('list.append', self.parse(self.block(ident='list.append')))

    def test_signature_whitespace(self):
        self.assertIn('list.extend', self.parse(self.block(' list.\n extend (items) ')))

    def test_no_cross_method_description(self):
        text = self.block(description='Append evidence.') + self.block('list.clear()', 'Clear evidence.')
        data = self.parse(text)
        self.assertNotIn('Clear evidence', data['list.append'])
        self.assertNotIn('Append evidence', data['list.clear'])

    def test_header_links_removed_and_entities_decoded(self):
        data = self.parse(self.block('list.append(x)<a>¶</a>', 'a &lt; b &amp; c'))
        self.assertEqual(data['list.append'], 'list.append(x)\na < b & c')

    def test_ignored_elements_not_in_description(self):
        text = self.block(description='Safe.<script>bad()</script><style>secret</style><p>More.</p>')
        value = self.parse(text)['list.append']
        self.assertIn('More.', value)
        self.assertNotIn('bad()', value)
        self.assertNotIn('secret', value)

    def test_other_types_ignored(self):
        self.assertEqual(self.parse(self.block('tuple.count(x)')), {})

    def test_nested_definition_list_preserves_outer_method(self):
        text = self.block(description='Outer.<dl><dt>term</dt><dd>note</dd></dl>Tail.')
        value = self.parse(text)['list.append']
        self.assertIn('Outer.', value)
        self.assertIn('Tail.', value)
        self.assertEqual(len(self.parse(text)), 1)

    def test_conflicting_id_rejected(self):
        with self.assertRaises(ValueError):
            self.parse(self.block(ident='list.clear'))

    def test_conflicting_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            self.parse(self.block() + self.block(description='Different evidence.'))

    def test_incremental_feed(self):
        parser = MethodParser()
        for char in self.block():
            parser.feed(char)
        parser.close()
        self.assertIn('list.append', parser.methods)

    def test_empty_description_not_accepted(self):
        self.assertEqual(self.parse(self.block(description='')), {})


if __name__ == '__main__':
    unittest.main()
