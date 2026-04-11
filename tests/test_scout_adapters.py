import unittest
from unittest.mock import MagicMock, patch

from packages.agents.scout import ScoutAgent
from packages.ingestion.scout_adapters import HackerNewsApiAdapter, RSSFeedAdapter, RedditForumAdapter, V2EXHotAdapter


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


class V2EXHotAdapterTests(unittest.TestCase):
    @patch("packages.ingestion.scout_adapters.urllib.request.urlopen")
    def test_fetch_v2ex_hot_topics(self, mock_urlopen):
        mock_urlopen.return_value = _mock_urlopen_with_text(
            """[
              {"id": 1001, "title": "本地商家评论自动化", "content": "用户投诉回复慢"},
              {"id": 1002, "title": "第二条", "content": "测试内容"}
            ]"""
        )
        adapter = V2EXHotAdapter()
        items = adapter.fetch(niche="customer reviews", limit=1, timeout_seconds=1.0)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["source"], "v2ex:hot")
        self.assertEqual(items[0]["source_type"], "local_forum")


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
        report = scout.last_collection_report
        self.assertEqual(report["adapter_success_count"], 1)
        self.assertEqual(report["adapter_failure_count"], 0)
        self.assertEqual(report["collection_mode"], "live")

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
        report = scout.last_collection_report
        self.assertEqual(report["adapter_empty_count"], 1)
        self.assertEqual(report["collection_mode"], "fixture_fallback")

    def test_collect_strict_live_mode_disables_fixture_fallback(self):
        class EmptyAdapter:
            name = "empty"
            source_type = "public_api"

            def fetch(self, niche: str, limit: int, timeout_seconds: float):
                return []

        scout = ScoutAgent(use_live_sources=True, strict_live_mode=True, adapters=[EmptyAdapter()])
        signals = scout.collect(niche="demo niche", max_signals=3)
        self.assertEqual(len(signals), 0)
        report = scout.last_collection_report
        self.assertEqual(report["collection_mode"], "live_strict_no_data")
        self.assertFalse(report["fallback_used"])

    def test_collect_reports_adapter_errors(self):
        class ErrorAdapter:
            name = "error_adapter"
            source_type = "public_api"

            def fetch(self, niche: str, limit: int, timeout_seconds: float):
                raise RuntimeError("adapter failed")

        scout = ScoutAgent(use_live_sources=True, adapters=[ErrorAdapter()])
        signals = scout.collect(niche="demo niche", max_signals=3)
        self.assertEqual(len(signals), 3)
        report = scout.last_collection_report
        self.assertEqual(report["adapter_failure_count"], 1)
        self.assertEqual(report["adapter_diagnostics"][0]["status"], "error")
        self.assertIn("adapter failed", report["adapter_diagnostics"][0]["error"])

    def test_collect_retries_and_recovers_after_transient_error(self):
        class FlakyAdapter:
            name = "flaky_adapter"
            source_type = "public_api"

            def __init__(self):
                self.calls = 0

            def fetch(self, niche: str, limit: int, timeout_seconds: float):
                self.calls += 1
                if self.calls == 1:
                    raise RuntimeError("temporary issue")
                return [
                    {
                        "external_id": "flaky-1",
                        "source": "flaky:api",
                        "source_url": "https://example.com/api",
                        "source_type": "public_api",
                        "title": "Recovered signal",
                        "text": "Recovered after retry",
                        "url": "https://example.com/item",
                    }
                ]

        adapter = FlakyAdapter()
        scout = ScoutAgent(
            use_live_sources=True,
            timeout_seconds=0.5,
            adapter_config={"adapter_retries": 1, "retry_backoff_seconds": 0.0},
            adapters=[adapter],
        )
        signals = scout.collect(niche="demo niche", max_signals=3)
        self.assertEqual(len(signals), 1)
        report = scout.last_collection_report
        self.assertEqual(report["adapter_success_count"], 1)
        self.assertEqual(report["adapter_diagnostics"][0]["attempts"], 2)
        self.assertIn("temporary issue", " ".join(report["adapter_diagnostics"][0]["errors"]))

    def test_collect_filters_low_relevance_when_threshold_is_high(self):
        class WeakSignalAdapter:
            name = "weak_adapter"
            source_type = "public_api"

            def fetch(self, niche: str, limit: int, timeout_seconds: float):
                return [
                    {
                        "external_id": "weak-1",
                        "source": "weak:api",
                        "source_url": "https://example.com/api",
                        "source_type": "public_api",
                        "title": "hello",
                        "text": "generic text",
                        "url": "https://example.com/item",
                    }
                ]

        scout = ScoutAgent(
            use_live_sources=True,
            strict_live_mode=True,
            adapter_config={"min_relevance_score": 90},
            adapters=[WeakSignalAdapter()],
        )
        signals = scout.collect(niche="customer reviews", max_signals=3)
        self.assertEqual(len(signals), 0)
        report = scout.last_collection_report
        self.assertEqual(report["filtered_out_count"], 1)
        self.assertEqual(report["kept_signal_count"], 0)


if __name__ == "__main__":
    unittest.main()
