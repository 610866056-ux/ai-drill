import unittest
from unittest.mock import patch

from packages.config.settings import Settings
from packages.ops.dashboard import build_dashboard_snapshot
from packages.ops.notifications import notify_event
from packages.ops.weekly_pack import build_weekly_sellable_pack


class DashboardSnapshotTests(unittest.TestCase):
    def test_build_dashboard_snapshot_calculates_rates(self):
        class FakeRepo:
            def get_dashboard_snapshot(self, window_days: int):
                self.window_days = window_days
                return {
                    "pipeline": {
                        "opportunities": {"pending_opportunities": 2, "approved_opportunities": 5},
                        "offers": {"draft_offers": 1, "total_offers": 6},
                        "orders": {"new_orders": 1, "in_progress_orders": 1, "in_review_orders": 0, "total_orders": 4},
                    },
                    "weekly": {
                        "opportunities_found": 10,
                        "opportunities_approved": 5,
                        "offers_created": 4,
                        "orders_created": 2,
                        "deliverables_created": 1,
                        "prompt_versions_created": 1,
                        "avg_delivery_hours": 36.5,
                    },
                }

        snapshot = build_dashboard_snapshot(repository=FakeRepo(), window_days=7)

        self.assertEqual(snapshot["window_days"], 7)
        self.assertEqual(snapshot["conversion_proxies"]["opportunity_approval_rate"], 50.0)
        self.assertEqual(snapshot["conversion_proxies"]["approved_to_offer_rate"], 80.0)
        self.assertEqual(snapshot["conversion_proxies"]["order_to_deliverable_rate"], 50.0)


class NotificationTests(unittest.TestCase):
    def test_notify_event_returns_not_configured_when_missing_webhook(self):
        settings = Settings(ops_webhook_url="")
        result = notify_event(settings=settings, event_type="ops.manual_test", payload={"msg": "x"})
        self.assertFalse(result["sent"])
        self.assertEqual(result["reason"], "webhook_not_configured")

    @patch("packages.ops.notifications.urlopen")
    def test_notify_event_success(self, mock_urlopen):
        class Response:
            status = 200

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

        mock_urlopen.return_value = Response()

        settings = Settings(ops_webhook_url="https://example.com/hook", ops_notify_timeout_seconds=1.0)
        result = notify_event(settings=settings, event_type="ops.manual_test", payload={"msg": "x"})

        self.assertTrue(result["sent"])
        self.assertEqual(result["status_code"], 200)


class WeeklyPackTests(unittest.TestCase):
    def test_weekly_pack_returns_top_items_and_markdown(self):
        class FakeRepo:
            def list_weekly_pack_candidates(self, window_days: int, niche: str | None, limit: int):
                self.window_days = window_days
                self.niche = niche
                self.limit = limit
                return [
                    {
                        "id": 10,
                        "niche": "customer reviews",
                        "title": "Slow Review Response Loop Sprint",
                        "status": "approved",
                        "score_total": 48.5,
                        "pain_statement": "Responses are delayed and complaints escalate.",
                        "promise": "Deliver a response SLA playbook in 7 days.",
                        "cluster_key": "response_latency",
                        "score_components": {"urgency": 22, "willingness_to_pay": 40, "delivery_simplicity": 95},
                        "cluster_evidence": [
                            {"title": "thread-1", "url": "https://example.com/1", "snippet": "users reported long delays"}
                        ],
                    }
                ]

        payload = build_weekly_sellable_pack(repository=FakeRepo(), window_days=7, niche="customer reviews", top_n=3)

        self.assertEqual(payload["window_days"], 7)
        self.assertEqual(payload["niche"], "customer reviews")
        self.assertEqual(len(payload["top_opportunities"]), 1)
        self.assertIn("Evidence Links", payload["markdown"])
        self.assertIn("Recommended Actions", payload["markdown"])


if __name__ == "__main__":
    unittest.main()
