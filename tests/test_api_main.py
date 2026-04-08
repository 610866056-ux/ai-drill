import unittest
from unittest.mock import patch

from apps.api.src import main
from apps.api.src.main import FulfillmentAssemblyRequest, HoleDiscoveryRequest, OfferForgeRequest


class ApiMainTests(unittest.TestCase):
    def test_root_returns_expected_shape(self):
        payload = main.root()

        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["message"], "AI Drill backend is running")
        self.assertEqual(payload["name"], main.settings.app_name)
        self.assertEqual(payload["env"], main.settings.app_env)

    def test_health_returns_healthy(self):
        self.assertEqual(main.health(), {"status": "healthy"})

    def test_health_deps_returns_healthy_when_all_ok(self):
        with patch("apps.api.src.main.check_postgres", return_value={"ok": True, "message": "postgres reachable"}), patch(
            "apps.api.src.main.check_qdrant",
            return_value={"ok": True, "message": "qdrant reachable", "collections_count": 2},
        ):
            payload = main.health_deps()

        self.assertEqual(payload["status"], "healthy")
        self.assertTrue(payload["postgres"]["ok"])
        self.assertTrue(payload["qdrant"]["ok"])

    def test_health_deps_returns_degraded_when_any_dependency_fails(self):
        with patch("apps.api.src.main.check_postgres", return_value={"ok": False, "message": "db down"}), patch(
            "apps.api.src.main.check_qdrant",
            return_value={"ok": True, "message": "qdrant reachable", "collections_count": 1},
        ):
            payload = main.health_deps()

        self.assertEqual(payload["status"], "degraded")
        self.assertFalse(payload["postgres"]["ok"])
        self.assertTrue(payload["qdrant"]["ok"])

    @patch("apps.api.src.main.run_hole_discovery_workflow")
    def test_run_hole_discovery_endpoint(self, mock_run):
        mock_run.return_value = {
            "niche": "local business customer-review intelligence",
            "opportunities": [{"title": "x", "total_score": 80.0}],
            "persisted_opportunity_ids": [1],
            "review_packet": {"approval_required": True},
            "generated_brief": "# brief",
            "warnings": [],
        }

        payload = main.run_hole_discovery(HoleDiscoveryRequest(skip_persist=True))

        self.assertEqual(payload["niche"], "local business customer-review intelligence")
        self.assertEqual(len(payload["opportunities"]), 1)
        self.assertEqual(payload["persisted_opportunity_ids"], [1])

    @patch("apps.api.src.main.run_offer_forge_workflow")
    def test_run_offer_forge_endpoint(self, mock_run):
        mock_run.return_value = {
            "opportunity": {"id": 1, "title": "op"},
            "offer_draft": {"offer_name": "Decision Clarity Sprint"},
            "outreach_asset": {"channel": "email"},
            "persisted_offer_id": 7,
            "persisted_campaign_id": 9,
            "review_packet": {"approval_required": True},
            "warnings": [],
        }

        payload = main.run_offer_forge(OfferForgeRequest(opportunity_id=1, skip_persist=True))

        self.assertEqual(payload["opportunity"]["id"], 1)
        self.assertEqual(payload["offer_draft"]["offer_name"], "Decision Clarity Sprint")
        self.assertEqual(payload["outreach_asset"]["channel"], "email")

    @patch("apps.api.src.main.run_fulfillment_assembly_workflow")
    def test_run_fulfillment_assembly_endpoint(self, mock_run):
        mock_run.return_value = {
            "order": {"id": 5, "client_name": "Northwind"},
            "intake_summary": {"primary_decision": "x"},
            "task_graph": [{"task_id": "T1"}],
            "delivery_artifact": {"artifact_type": "weekly_market_hole_brief", "title": "pack"},
            "learning_asset": {"prompt_key": "delivery_agent.fulfillment_markdown"},
            "persisted_deliverable_id": 11,
            "persisted_prompt_version_id": 13,
            "persisted_eval_result_id": 21,
            "review_packet": {"approval_required": True},
            "warnings": [],
        }

        payload = main.run_fulfillment_assembly(FulfillmentAssemblyRequest(order_id=5, skip_persist=True))

        self.assertEqual(payload["order"]["id"], 5)
        self.assertEqual(payload["delivery_artifact"]["artifact_type"], "weekly_market_hole_brief")
        self.assertEqual(payload["learning_asset"]["prompt_key"], "delivery_agent.fulfillment_markdown")

    @patch.object(main.repo, "list_pending_opportunities")
    def test_list_pending_opportunities(self, mock_list):
        mock_list.return_value = [{"id": 1, "title": "demo"}]
        payload = main.list_pending_opportunities(limit=5)
        self.assertEqual(len(payload["items"]), 1)
        self.assertEqual(payload["items"][0]["id"], 1)

    @patch.object(main.repo, "approve_opportunity")
    def test_approve_opportunity(self, mock_approve):
        mock_approve.return_value = {"id": 1, "status": "approved"}
        payload = main.approve_opportunity(opportunity_id=1)
        self.assertEqual(payload["item"]["status"], "approved")


if __name__ == "__main__":
    unittest.main()
