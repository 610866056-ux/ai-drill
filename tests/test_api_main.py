import unittest
from unittest.mock import patch

from apps.api.src import main
from apps.api.src.main import (
    FulfillmentAssemblyRequest,
    HoleDiscoveryRequest,
    ImprovementLoopRequest,
    OfferForgeRequest,
    OpsNotificationTestRequest,
    PromptRollbackRequest,
)
from fastapi.responses import FileResponse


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

    @patch("apps.api.src.main.run_improvement_loop_workflow")
    def test_run_improvement_loop_endpoint(self, mock_run):
        mock_run.return_value = {
            "window_days": 14,
            "promotion_recommendations": [{"prompt_key": "x"}],
            "rejected_promotions": [{"prompt_key": "y"}],
            "applied_promotions": [{"prompt_key": "x"}],
            "rollback_candidates": [],
            "applied_rollbacks": [],
            "model_summary": "summary",
            "warnings": [],
        }
        payload = main.run_improvement_loop(ImprovementLoopRequest(window_days=14, skip_persist=True, auto_rollback=True))
        self.assertEqual(payload["window_days"], 14)
        self.assertEqual(len(payload["promotion_recommendations"]), 1)
        self.assertEqual(len(payload["rejected_promotions"]), 1)

    @patch.object(main.repo, "rollback_prompt_promotion")
    def test_rollback_prompt_promotion_endpoint(self, mock_rollback):
        mock_rollback.return_value = {"id": 3, "prompt_key": "offer_architect.draft", "version": "v1"}
        payload = main.rollback_prompt_promotion(
            PromptRollbackRequest(prompt_key="offer_architect.draft", to_prompt_version_id=3)
        )
        self.assertEqual(payload["item"]["id"], 3)
        self.assertEqual(payload["item"]["prompt_key"], "offer_architect.draft")

    @patch.object(main.repo, "list_prompt_promotion_events")
    def test_list_prompt_promotion_events_endpoint(self, mock_list):
        mock_list.return_value = [{"id": 1, "decision": "promoted"}]
        payload = main.list_prompt_promotion_events(prompt_key="offer_architect.draft", limit=10)
        self.assertEqual(len(payload["items"]), 1)
        self.assertEqual(payload["items"][0]["decision"], "promoted")

    @patch("apps.api.src.main.build_dashboard_snapshot")
    def test_dashboard_overview_endpoint(self, mock_dashboard):
        mock_dashboard.return_value = {
            "window_days": 7,
            "pipeline": {"opportunities": {"pending_opportunities": 3}},
            "weekly_kpis": {"opportunities_found": 5},
            "conversion_proxies": {"opportunity_approval_rate": 60.0},
            "data_gaps": [],
        }
        payload = main.dashboard_overview(window_days=7)
        self.assertEqual(payload["window_days"], 7)
        self.assertIn("weekly_kpis", payload)

    @patch("apps.api.src.main.notify_event")
    def test_ops_notify_test_endpoint(self, mock_notify):
        mock_notify.return_value = {"sent": True, "status_code": 200, "event_type": "ops.manual_test"}
        payload = main.ops_notify_test(OpsNotificationTestRequest())
        self.assertTrue(payload["notification"]["sent"])
        self.assertEqual(payload["notification"]["event_type"], "ops.manual_test")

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

    def test_operator_console_endpoint(self):
        payload = main.operator_console()
        self.assertIsInstance(payload, FileResponse)

    @patch.object(main.repo, "list_approved_opportunities")
    def test_list_approved_opportunities_endpoint(self, mock_list):
        mock_list.return_value = [{"id": 2, "status": "approved"}]
        payload = main.list_approved_opportunities(limit=5)
        self.assertEqual(len(payload["items"]), 1)
        self.assertEqual(payload["items"][0]["id"], 2)

    @patch.object(main.repo, "list_offers")
    def test_list_offers_endpoint(self, mock_list):
        mock_list.return_value = [{"id": 7, "name": "Offer A"}]
        payload = main.list_offers(limit=5)
        self.assertEqual(len(payload["items"]), 1)
        self.assertEqual(payload["items"][0]["name"], "Offer A")

    @patch.object(main.repo, "list_orders")
    def test_list_orders_endpoint(self, mock_list):
        mock_list.return_value = [{"id": 9, "client_name": "Demo"}]
        payload = main.list_orders(limit=5)
        self.assertEqual(len(payload["items"]), 1)
        self.assertEqual(payload["items"][0]["id"], 9)

    @patch.object(main.repo, "list_signal_items")
    def test_list_recent_signals_endpoint(self, mock_list):
        mock_list.return_value = [{"id": 31, "title": "signal", "relevance_score": 46.0}]
        payload = main.list_recent_signals(limit=5, niche="customer reviews")
        self.assertEqual(len(payload["items"]), 1)
        self.assertEqual(payload["items"][0]["id"], 31)

    @patch.object(main.repo, "create_order")
    def test_create_order_endpoint(self, mock_create):
        mock_create.return_value = {"id": 12, "offer_id": 3, "client_name": "Demo", "status": "new"}
        payload = main.create_order(
            main.CreateOrderRequest(
                offer_id=3,
                client_name="Demo",
                status="new",
                intake_payload={"notes": "hello"},
            )
        )
        self.assertEqual(payload["item"]["id"], 12)
        self.assertEqual(payload["item"]["offer_id"], 3)

    @patch.object(main.repo, "update_lead_status")
    def test_update_lead_status_endpoint(self, mock_update):
        mock_update.return_value = {"id": 1, "status": "contacted"}
        payload = main.update_lead_status(lead_id=1, payload=main.StatusUpdateRequest(status="contacted"))
        self.assertEqual(payload["item"]["status"], "contacted")

    @patch.object(main.repo, "update_campaign_status")
    def test_update_campaign_status_endpoint(self, mock_update):
        mock_update.return_value = {"id": 2, "status": "active"}
        payload = main.update_campaign_status(campaign_id=2, payload=main.StatusUpdateRequest(status="active"))
        self.assertEqual(payload["item"]["status"], "active")

    @patch.object(main.repo, "update_order_status")
    def test_update_order_status_endpoint(self, mock_update):
        mock_update.return_value = {"id": 3, "status": "in_review"}
        payload = main.update_order_status(order_id=3, payload=main.StatusUpdateRequest(status="in_review"))
        self.assertEqual(payload["item"]["status"], "in_review")

    @patch("apps.api.src.main.build_weekly_sellable_pack")
    def test_weekly_sellable_pack_endpoint(self, mock_pack):
        mock_pack.return_value = {
            "generated_at": "2026-04-11T00:00:00+00:00",
            "window_days": 7,
            "niche": "customer reviews",
            "top_opportunities": [{"opportunity_id": 1}],
            "markdown": "# Weekly Pack",
        }
        payload = main.weekly_sellable_pack(window_days=7, niche="customer reviews", top_n=3)
        self.assertEqual(payload["window_days"], 7)
        self.assertEqual(len(payload["top_opportunities"]), 1)


if __name__ == "__main__":
    unittest.main()
