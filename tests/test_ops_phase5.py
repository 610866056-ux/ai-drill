import unittest
from unittest.mock import patch

from packages.config.settings import Settings
from packages.ops.dashboard import build_dashboard_snapshot
from packages.ops.notifications import notify_event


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


if __name__ == "__main__":
    unittest.main()
