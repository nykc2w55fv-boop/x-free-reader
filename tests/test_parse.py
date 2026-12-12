import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

import xfetch  # noqa: E402


def fixture(name):
    with open(os.path.join(HERE, 'fixtures', name), encoding='utf-8') as f:
        return json.load(f)


class TestParseStatusId(unittest.TestCase):
    def test_plain_id(self):
        self.assertEqual(xfetch.parse_status_id('2131543712190837060'), '2131543712190837060')

    def test_share_link_with_query(self):
        url = 'https://x.com/Khazix0918/status/2131543712190837060?a=1ECe65Rm&s=20'
        self.assertEqual(xfetch.parse_status_id(url), '2131543712190837060')

    def test_i_status_link(self):
        self.assertEqual(xfetch.parse_status_id('https://x.com/i/status/123456789012345678'),
                         '123456789012345678')

    def test_garbage_raises(self):
        with self.assertRaises(SystemExit):
            xfetch.parse_status_id('not-a-link')


class TestArticle(unittest.TestCase):
    def setUp(self):
        self.data = fixture('status_long_article.json')
        self.tweet = self.data['status']

    def test_article_body_joins_blocks(self):
        body = xfetch.article_body(self.tweet['article'])
        self.assertTrue(body.startswith('大周末的'))
        self.assertIn('\n\n', body)

    def test_tweet_view_uses_article_body(self):
        v = xfetch.tweet_view(self.tweet)
        self.assertTrue(v['is_article'])
        self.assertTrue(v['title'].startswith('实测GPT'))
        self.assertGreater(len(v['text']), 50)
        self.assertEqual(v['metrics']['likes'], 1553)
        self.assertEqual(v['author'], 'Khazix0918')

    def test_empty_article_falls_back_to_text(self):
        v = xfetch.tweet_view({'id': '1', 'text': '普通一句话', 'article': {}})
        self.assertFalse(v['is_article'])
        self.assertEqual(v['text'], '普通一句话')


class TestTimeline(unittest.TestCase):
    def test_timeline_rows(self):
        rows = [xfetch.tweet_view(t) for t in fixture('timeline.json')['results']]
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r['id'] for r in rows))
        self.assertTrue(all(r['created_timestamp'] > 0 for r in rows))

    def test_hours_filter(self):
        rows = [xfetch.tweet_view(t) for t in fixture('timeline.json')['results']]
        newest = max(r['created_timestamp'] for r in rows)
        self.assertEqual(len(xfetch.apply_filters(rows, hours=1, min_likes=0)), 0)
        self.assertEqual(len(xfetch.apply_filters(rows, hours=100000, min_likes=0)), 2)
        kept = xfetch.apply_filters(rows, hours=100000, min_likes=0)
        self.assertEqual(len(kept), 2)
        self.assertGreaterEqual(newest, min(r['created_timestamp'] for r in kept))

    def test_min_likes_filter(self):
        rows = [xfetch.tweet_view(t) for t in fixture('timeline.json')['results']]
        hi = xfetch.apply_filters(rows, hours=0, min_likes=10 ** 9)
        self.assertEqual(hi, [])


class TestFakeSuccess(unittest.TestCase):
    """fxtwitter 会把失败伪装成 200：必须靠 code/results 判断，不能只看 HTTP 状态。"""

    def test_empty_results_is_not_ok(self):
        self.assertFalse(xfetch._ok({'code': 200, 'results': []}, want_results=True))
        self.assertTrue(xfetch._ok({'code': 200, 'results': [{'id': '1'}]}, want_results=True))

    def test_404_body_is_not_ok(self):
        self.assertFalse(xfetch._ok({'code': 404, 'results': []}, want_results=True))
        self.assertFalse(xfetch._ok({'code': 500, 'results': []}, want_results=True))

    def test_status_shape_ok(self):
        self.assertTrue(xfetch._ok(fixture('status_long_article.json'), want_results=False))


class TestAccounts(unittest.TestCase):
    def test_read_accounts(self):
        import tempfile
        with tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False, encoding='utf-8') as f:
            f.write('# 注释\n[认知]\n@aaa\n\n[工具]\nbbb\n')
            path = f.name
        try:
            rows = xfetch.read_accounts(path)
        finally:
            os.unlink(path)
        self.assertEqual(rows, [('认知', 'aaa'), ('工具', 'bbb')])


if __name__ == '__main__':
    unittest.main()
