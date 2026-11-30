"""공식 페이지 선택·robots 경로·본문 범위·기존 저장 보존 검사."""
import hashlib
from pathlib import Path
import socket
import tempfile
import unittest
from unittest.mock import Mock, patch

from document_registry import get_document, list_documents
from official_sources import CONTROL_URL, PAGE_URL, ingest_url, register_section, validate_url
from scripts import ingest_python_methods as collector

IF = CONTROL_URL + '#if-statements'
FOR = CONTROL_URL + '#for-statements'
RANGE = CONTROL_URL + '#the-range-function'


def control_html(if_text='The else part is optional.', for_text='Iterate over the items of a sequence.',
                 range_text='The end point is not part of the generated sequence.'):
    return ('<html><nav><p>Outside</p></nav>'
            '<section id="if-statements"><p>' + if_text + '</p><pre>EXAMPLE_ONLY</pre></section>'
            '<section id="for-statements"><p>' + for_text + '</p><pre>EXAMPLE_ONLY</pre></section>'
            '<section id="the-range-function"><p>' + range_text + '</p><pre>EXAMPLE_ONLY</pre></section>'
            '<section id="defining-functions"><p>Other section</p></section></html>').encode()


class MultiplePageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.embed = Mock(side_effect=lambda texts: [[1.] + [0.] * 1023 for _ in texts])

    def tearDown(self):
        self.temp.cleanup()

    def hashes(self):
        return {p.parent.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in self.root.glob('*/store.json')}

    def test_new_urls_and_mismatched_page_fragments(self):
        for source in [IF, FOR, RANGE]:
            self.assertEqual(validate_url(source), source)
        with patch('official_sources.download') as old, patch('official_sources.download_page') as new:
            for source in [PAGE_URL + '#if-statements', CONTROL_URL + '#using-lists-as-stacks',
                           CONTROL_URL, CONTROL_URL + '#defining-functions',
                           CONTROL_URL.replace('controlflow.html', '../tutorial/controlflow.html') + '#if-statements']:
                with self.subTest(source=source), self.assertRaises(ValueError):
                    ingest_url(source, self.root)
            old.assert_not_called()
            new.assert_not_called()

    def test_control_page_routing_and_original_cli_entry_preserved(self):
        with patch('official_sources.download_page', return_value=control_html()) as new, \
             patch('official_sources.download') as old, \
             patch('official_sources.register_section', side_effect=lambda raw, source, root:
                   register_section(raw, source, root, self.embed)):
            for source in [IF, FOR, RANGE]:
                result = ingest_url(source, self.root)
                self.assertEqual(result['document']['source'], source)
            self.assertEqual(new.call_count, 3)
            new.assert_called_with('/3.12/tutorial/controlflow.html')
            old.assert_not_called()
        with patch.object(collector, 'download_page', return_value=b'original') as provider:
            self.assertEqual(collector.download(), b'original')
            provider.assert_called_once_with('/3.12/tutorial/datastructures.html')

    def test_each_extract_has_correct_source_fetch_url_and_offsets(self):
        for source, marker, forbidden in [(IF, 'else part', 'Iterate over'),
                                           (FOR, 'Iterate over', 'end point'),
                                           (RANGE, 'end point', 'else part')]:
            ident, _, added = register_section(control_html(), source, self.root, self.embed)
            self.assertTrue(added)
            store = get_document(self.root, ident)
            document = store['document']
            self.assertEqual(document['source'], source)
            self.assertEqual(document['fetch_url'], CONTROL_URL)
            self.assertIn(marker, document['text'])
            for excluded in [forbidden, 'EXAMPLE_ONLY', 'Outside', 'Other section']:
                self.assertNotIn(excluded, document['text'])
            for chunk in store['chunks']:
                self.assertEqual(document['text'][chunk['start']:chunk['end']], chunk['text'])
                self.assertLessEqual(len(chunk['text']), 220)

    def test_equal_text_in_distinct_sources_does_not_merge_documents(self):
        raw = control_html('Same paragraph.', 'Same paragraph.', 'Same paragraph.')
        ids = [register_section(raw, source, self.root, self.embed)[0] for source in [IF, FOR, RANGE]]
        self.assertEqual(len(set(ids)), 3)
        self.assertEqual(len(list_documents(self.root)), 3)

    def test_reuse_and_changed_page_content_preserve_other_sources(self):
        first = register_section(control_html(), IF, self.root, self.embed)
        register_section(control_html(), FOR, self.root, self.embed)
        before = self.hashes()
        self.embed.reset_mock()
        same = register_section(control_html(), IF, self.root, self.embed)
        self.assertEqual(first[:2], same[:2])
        self.assertFalse(same[2])
        self.embed.assert_not_called()
        changed = register_section(control_html(if_text='Updated if paragraph.'), IF, self.root, self.embed)
        self.assertNotEqual(changed[0], first[0])
        self.assertTrue(all(self.hashes()[ident] == value for ident, value in before.items()))

    def test_wrong_page_missing_section_and_embedding_failure_preserve_stores(self):
        register_section(control_html(), IF, self.root, self.embed)
        before = self.hashes()
        for raw in [b'<section id="using-lists-as-stacks"><p>Different page</p></section>',
                    b'<section id="for-statements"><pre>Only code</pre></section>']:
            with self.assertRaises(ValueError):
                register_section(raw, FOR, self.root, self.embed)
            self.assertEqual(self.hashes(), before)
        with self.assertRaises(OSError):
            register_section(control_html(), RANGE, self.root, Mock(side_effect=OSError('Model unavailable')))
        self.assertEqual(self.hashes(), before)


class PageDownloadTests(unittest.TestCase):
    def test_unlisted_paths_rejected_before_dns(self):
        with patch.object(collector.socket, 'getaddrinfo') as resolver:
            for page in [None, [], 'https://docs.python.org/3.12/tutorial/controlflow.html',
                         '/robots.txt', '/3.12/tutorial/controlflow.html?x=1',
                         '/3.12/tutorial/../tutorial/controlflow.html', '/3.13/tutorial/controlflow.html']:
                with self.subTest(page=page), self.assertRaises(ValueError):
                    collector.download_page(page)
            resolver.assert_not_called()

    def test_robots_policy_is_checked_for_selected_page(self):
        records = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8', 443))]
        policy = b'User-agent: *\nAllow: /3.12/tutorial/datastructures.html\nDisallow: /3.12/tutorial/controlflow.html\n'
        with patch.object(collector.socket, 'getaddrinfo', return_value=records), \
             patch.object(collector, 'fetch', return_value=policy) as fetch:
            with self.assertRaisesRegex(RuntimeError, 'robots.txt'):
                collector.download_page('/3.12/tutorial/controlflow.html')
            self.assertEqual(fetch.call_count, 1)
            self.assertEqual(fetch.call_args.args[0], '/robots.txt')

    def test_valid_page_uses_same_validated_addresses_and_tls_context(self):
        records = [(socket.AF_INET, socket.SOCK_STREAM, 6, '', ('8.8.8.8', 443))]
        with patch.object(collector.socket, 'getaddrinfo', return_value=records), \
             patch.object(collector.time, 'sleep'), \
             patch.object(collector, 'fetch', side_effect=[b'User-agent: *\nAllow: /\n', b'HTML']) as fetch:
            self.assertEqual(collector.download_page('/3.12/tutorial/controlflow.html'), b'HTML')
            robots_args, page_args = [call.args for call in fetch.call_args_list]
            self.assertEqual(page_args[:3], ('/3.12/tutorial/controlflow.html', 1024 * 1024, {'text/html'}))
            self.assertEqual(robots_args[3], page_args[3])
            self.assertIs(robots_args[4], page_args[4])


if __name__ == '__main__':
    unittest.main()
