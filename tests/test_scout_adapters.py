import unittest
from unittest.mock import MagicMock, patch

from packages.agents.scout import ScoutAgent
from packages.ingestion.scout_adapters import HackerNewsApiAdapter, RSSFeedAdapter, RedditForumAdapter


def _mock_urlopen_with_text(payload: str):
    mocked_response = MagicMock()
    mocked_response.read.return_value = payload.encode("utf-8")
    mocked_context = MagicMock()
    mocked_context.__enter__.return_value = mocked_response
    mocked_context.__exit__.return_value = False
    return mocked_context


class RSSFeedAdapterTests(unittest.TestCase):
    @patch("packages.ingestion.scout_adapters.urllib.request.urlopen")
    def test_fetch_rss_items(self, mock_urlopen):
        mock_urlopen.return_value = _mock_urlopen_with_text(
            """<?xml version="1.0"?>
            <rss><channel>
              <item><title>Pain One</title><link>https://example.com/1</link><description>Desc one</description></item>
              <item><title>Pain Two</title><link>https://example.com/2</link><description>Desc two</description></item>
            </channel></rss>"""
        )
        adapter = RSSFeedAdapter(feed_urls=["https://example.com/feed.xml"])
        items = adapter.fetch(niche="test niche", limit=2, timeout_seconds=1.0)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["source_type"], "rss")


class RedditForumAdapterTests(unittest.TestCase):
    @patch("packages.ingestion.scout_adapters.urllib.request.urlopen")
    def test_fetch_reddit_posts(self, mock_urlopen):
        mock_urlopen.return_value = _mock_urlopen_with_text(
            """{
              "data": {
                "children": [
                  {"data": {"id": "abc1", "title": "Post one", "selftext": "body", "permalink": "/r/test/comments/abc1/post_one/"}}
                ]
              }
            }"""
        )
        adapter = RedditForumAdapter(subreddits=["test"])
        items = adapter.fetch(niche="test niche", limit=3, timeout_seconds=1.0)
        self.assertEqual(len(items), 1)
        self.assertIn("reddit:r/test", items[0]["source"])


class HackerNewsApiAdapterTests(unittest.TestCase):
    @patch("packages.ingestion.scout_adapters.urllib.request.urlopen")
    def test_fetch_hn_hits(self, mock_urlopen):
        mock_urlopen.return_value = _mock_urlopen_with_text(
            """{
              "hits": [
                {"objectID": "123", "title": "HN post", "story_text": "pain text", "url": "https://example.com/hn"}
              ]
            }"""
        )
        adapter = HackerNewsApiAdapter()
        items = adapter.fetch(niche="test niche", limit=2, timeout_seconds=1.0)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["external_id"], "123")


class ScoutLiveCollectionTests(unittest.TestCase):
    def test_collect_uses_adapters_when_live_enabled(self):
        class FakeAdapter:
            name = "fake"
            source_type = "public_api"

            def fetch(self, niche: str, limit: int, timeout_seconds: float):
                return [
                    {
                        "external_id": "fake-1",
                        "source": "fake:api",
                        "source_url": "https://example.com/api",
                        "source_type": "public_api",
                        "title": f"{niche} signal",
                        "text": "Live signal from adapter",
                        "url": "https://example.com/item",
                    }
                ]

        scout = ScoutAgent(use_live_sources=True, adapters=[FakeAdapter()])
        signals = scout.collect(niche="demo niche", max_signals=5)
        self.assertEqual(len(signals), 1)
        self.assertEqual(signals[0]["source"], "fake:api")
        self.assertEqual(signals[0]["source_metadata"]["collection_mode"], "live")

    def test_collect_falls_back_when_adapters_empty(self):
        class EmptyAdapter:
            name = "empty"
            source_type = "public_api"

            def fetch(self, niche: str, limit: int, timeout_seconds: float):
                return []

        scout = ScoutAgent(use_live_sources=True, adapters=[EmptyAdapter()])
        signals = scout.collect(niche="demo niche", max_signals=3)
        self.assertEqual(len(signals), 3)
        self.assertEqual(signals[0]["source_metadata"]["collection_mode"], "fixture_fallback")


if __name__ == "__main__":
    unittest.main()
