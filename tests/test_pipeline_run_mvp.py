import unittest
from unittest.mock import patch

from pipeline import run_mvp_pipeline


class DummyRepo:
    def __init__(self):
        self._approved: list[int] = []

    def list_pending_opportunities(self, limit: int = 1):
        return [{"id": 101}]

    def approve_opportunity(self, opportunity_id: int):
        self._approved.append(opportunity_id)
        return {"id": opportunity_id, "status": "approved"}

    def create_order(self, offer_id: int, client_name: str, intake_payload: dict, status: str = "new"):
        return {"id": 202, "offer_id": offer_id, "client_name": client_name, "status": status}


class PipelineRunnerTests(unittest.TestCase):
    @patch("pipeline.run_mvp_pipeline.OpportunityRepository")
    @patch("pipeline.run_mvp_pipeline.run_improvement_loop_workflow")
    @patch("pipeline.run_mvp_pipeline.run_fulfillment_assembly_workflow")
    @patch("pipeline.run_mvp_pipeline.run_offer_forge_workflow")
    @patch("pipeline.run_mvp_pipeline.run_hole_discovery_workflow")
    @patch("pipeline.run_mvp_pipeline.get_settings")
    def test_run_pipeline_handles_empty_discovery_opportunities(
        self,
        mock_get_settings,
        mock_discovery,
        mock_offer,
        mock_fulfillment,
        mock_improvement,
        mock_repo_cls,
    ):
        mock_get_settings.return_value = object()
        mock_discovery.return_value = {
            "opportunities": [],
            "persisted_opportunity_ids": [],
            "scout_report": {"collection_mode": "live_strict_no_data"},
            "warnings": ["Strict live mode is enabled and no live signals were collected; fallback disabled."],
        }
        mock_offer.return_value = {
            "persisted_offer_id": 303,
            "persisted_campaign_id": 404,
            "offer_draft": {"offer_name": "Demo Offer"},
            "outreach_asset": {"channel": "email"},
            "offer_eval": {"score": 80.0, "source": "heuristic"},
            "warnings": [],
        }
        mock_fulfillment.return_value = {
            "persisted_deliverable_id": 505,
            "persisted_prompt_version_id": 606,
            "persisted_eval_result_id": 707,
            "delivery_artifact": {"artifact_type": "weekly_market_hole_brief", "title": "Demo Artifact"},
            "delivery_eval": {"score": 85.0, "source": "heuristic"},
            "warnings": [],
        }
        mock_improvement.return_value = {
            "promotion_recommendations": [],
            "applied_promotions": [],
            "rollback_candidates": [],
            "applied_rollbacks": [],
            "warnings": [],
        }
        mock_repo_cls.return_value = DummyRepo()

        result = run_mvp_pipeline.run_pipeline(
            niche="demo niche",
            max_signals=10,
            strict_live_mode=True,
            channel="email",
            client_name="Demo Client",
            window_days=14,
            auto_rollback=True,
        )

        self.assertEqual(result["stage_summaries"]["discovery"]["ranked_count"], 0)
        self.assertIsNone(result["stage_summaries"]["discovery"]["top_title"])
        self.assertEqual(result["pipeline_ids"]["opportunity_id"], 101)

    @patch("pipeline.run_mvp_pipeline.OpportunityRepository")
    @patch("pipeline.run_mvp_pipeline.run_improvement_loop_workflow")
    @patch("pipeline.run_mvp_pipeline.run_fulfillment_assembly_workflow")
    @patch("pipeline.run_mvp_pipeline.run_offer_forge_workflow")
    @patch("pipeline.run_mvp_pipeline.run_hole_discovery_workflow")
    @patch("pipeline.run_mvp_pipeline.get_settings")
    def test_run_pipeline_uses_deduped_existing_opportunity_when_no_new_insert(
        self,
        mock_get_settings,
        mock_discovery,
        mock_offer,
        mock_fulfillment,
        mock_improvement,
        mock_repo_cls,
    ):
        mock_get_settings.return_value = object()
        mock_discovery.return_value = {
            "opportunities": [],
            "persisted_opportunity_ids": [],
            "deduped_existing_opportunity_ids": [909],
            "scout_report": {"collection_mode": "live"},
            "warnings": [],
        }
        mock_offer.return_value = {
            "persisted_offer_id": 303,
            "persisted_campaign_id": 404,
            "offer_draft": {"offer_name": "Demo Offer"},
            "outreach_asset": {"channel": "email"},
            "offer_eval": {"score": 80.0, "source": "heuristic"},
            "warnings": [],
        }
        mock_fulfillment.return_value = {
            "persisted_deliverable_id": 505,
            "persisted_prompt_version_id": 606,
            "persisted_eval_result_id": 707,
            "delivery_artifact": {"artifact_type": "weekly_market_hole_brief", "title": "Demo Artifact"},
            "delivery_eval": {"score": 85.0, "source": "heuristic"},
            "warnings": [],
        }
        mock_improvement.return_value = {
            "promotion_recommendations": [],
            "applied_promotions": [],
            "rollback_candidates": [],
            "applied_rollbacks": [],
            "warnings": [],
        }
        mock_repo = DummyRepo()
        mock_repo_cls.return_value = mock_repo

        result = run_mvp_pipeline.run_pipeline(
            niche="demo niche",
            max_signals=10,
            strict_live_mode=True,
            channel="email",
            client_name="Demo Client",
            window_days=14,
            auto_rollback=True,
        )

        self.assertEqual(result["pipeline_ids"]["opportunity_id"], 909)
        self.assertEqual(mock_repo._approved[-1], 909)


if __name__ == "__main__":
    unittest.main()
