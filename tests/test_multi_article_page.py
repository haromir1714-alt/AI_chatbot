"""여러 소개글을 포함한 한 페이지의 공통 main 추출을 검사한다."""
from pathlib import Path
import tempfile
import unittest

from domain_ingestion import extract_page, register_page, PageExtractionError
from document_registry import get_document

TEXT = '카드 형태의 소개 문장과 공통 본문을 함께 수집하는 합성 시험 자료입니다. ' * 3


def page():
    return ('<html><head><title>다중 소개글 시험</title></head><body><nav>제외 탐색</nav>'
            '<main id="content"><h1>공통 제목</h1><p>공통 소개</p>'
            '<article class="featured-articles__article"><p>첫 카드 ' + TEXT + '</p></article>'
            '<article class="latest-news__item"><p>둘째 카드 ' + TEXT + '</p><pre>제외 코드</pre></article>'
            '</main><footer>제외 바닥글</footer></body></html>').encode()


class MultiArticlePageTests(unittest.TestCase):
    def test_unique_common_main_preserves_both_articles_and_excludes_navigation(self):
        title, text, region = extract_page(page())
        self.assertEqual(region, 'main')
        self.assertEqual(title, '다중 소개글 시험')
        for value in ['공통 제목', '공통 소개', '첫 카드', '둘째 카드']:
            self.assertIn(value, text)
        for value in ['제외 탐색', '제외 바닥글', '제외 코드']:
            self.assertNotIn(value, text)

    def test_multiple_mains_and_articles_outside_the_common_main_are_rejected(self):
        article = '<article><p>' + TEXT + '</p></article>'
        for raw in ['<body>' + article * 2 + '</body>',
                    '<body><main>' + article + '</main><main>' + article + '</main></body>',
                    '<body><main>' + article + '</main>' + article + '</body>']:
            with self.subTest(raw=raw[:60]), self.assertRaises(PageExtractionError):
                extract_page(raw.encode())

    def test_fallback_preserves_the_original_length_limit(self):
        raw = '<body><main><p>' + ('가' * 20001) + '</p><article>first</article><article>second</article></main></body>'
        with self.assertRaisesRegex(PageExtractionError, '20000'):
            extract_page(raw.encode())

    def test_main_page_roundtrip_and_reuse_preserve_original_offsets(self):
        with tempfile.TemporaryDirectory() as folder:
            calls = []
            def embed(texts):
                calls.append(len(texts))
                return [[1.] + [0.] * 1023 for _ in texts]
            result = register_page(page(), 'https://developer.mozilla.org/ko/', Path(folder),
                                   ['developer.mozilla.org'], embed)
            store = get_document(folder, result['document']['id'])
            self.assertEqual(store['document']['content_region'], 'main')
            for chunk in store['chunks']:
                self.assertEqual(store['document']['text'][chunk['start']:chunk['end']], chunk['text'])
            old_calls = len(calls)
            reused = register_page(page(), 'https://developer.mozilla.org/ko/', Path(folder),
                                   ['developer.mozilla.org'], embed)
            self.assertEqual(reused['status'], 'reused')
            self.assertEqual(result['document']['id'], reused['document']['id'])
            self.assertEqual(len(calls), old_calls)


if __name__ == '__main__':
    unittest.main()
