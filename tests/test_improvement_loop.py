import unittest
from unittest.mock import MagicMock, patch

from packages.config.settings import Settings
from packages.graph import improvement_loop
from packages.improvement.prompt_promotion import PromptPromotionPolicy


class PromptPromotionPolicyTests(unittest.TestCase):
    def test_policy_recommends_high_score_candidates(self):
        policy = PromptPromotionPolicy(min_eval_score=80, min_samples=2)
        recommendations = policy.recommend(
            [
                {
                    "prompt_version_id": 1,
                    "prompt_key": "delivery",
                    "version": "v1",
                    "status": "candidate",
                    "avg_score": 85,
                    "eval_count": 3,
                },
                {
                    "prompt_version_id": 2,
                    "prompt_key": "delivery",
                    "version": "v2",
                    "status": "candidate",
                    "avg_score": 78,
                    "eval_count": 5,
                },
                {
                    "prompt_version_id": 3,
                    "prompt_key": "offer",
                    "version": "v1",
                    "status": "active",
                    "avg_score": 95,
                    "eval_count": 4,
                },
            ]
        )
        self.assertEqual(len(recommendations), 1)
        self.assertEqual(recommendations[0]["prompt_key"], "delivery")

    def test_policy_rejects_when_score_lift_below_threshold(self):
        policy = PromptPromotionPolicy(
            min_eval_score=80,
            min_samples=2,
            min_score_lift=2.0,
            min_sample_coverage=0.5,
        )
        decisions = policy.evaluate(
            [
                {
                    "prompt_version_id": 11,
                    "prompt_key": "offer_architect.draft",
                    "version": "v2",
                    "status": "candidate",
                    "avg_score": 88,
                    "eval_count": 4,
                    "active_prompt_version_id": 10,
                    "active_avg_score": 87,
                    "active_eval_count": 6,
                }
            ]
        )
        self.assertEqual(len(decisions["recommended"]), 0)
        self.assertEqual(len(decisions["rejected"]), 1)
        self.assertIn("score_lift", decisions["rejected"][0]["reason"])


@unittest.skipIf(improvement_loop.StateGraph is None, "langgraph is not installed")
class ImprovementLoopWorkflowTests(unittest.TestCase):
    @patch("packages.graph.improvement_loop.OpportunityRepository")
    def test_run_improvement_skip_persist(self, mock_repo_cls):
        repo = MagicMock()
        repo.get_dashboard_snapshot.return_value = {"pipeline": {}, "weekly": {}}
        repo.get_recent_eval_summary.return_value = [{"workflow_name": "fulfillment_assembly_workflow", "avg_score": 84}]
        repo.get_prompt_promotion_candidates.return_value = [
            {
                "prompt_version_id": 5,
                "prompt_key": "delivery_agent.fulfillment_markdown",
                "version": "v20260409110000",
                "status": "candidate",
                "avg_score": 86,
                "eval_count": 3,
            }
        ]
        mock_repo_cls.return_value = repo

        result = improvement_loop.run_improvement_loop_workflow(
            settings=Settings(enable_model_routing=False),
            window_days=14,
            skip_persist=True,
        )

        self.assertEqual(result["window_days"], 14)
        self.assertEqual(len(result["promotion_recommendations"]), 1)
        self.assertIn("rejected_promotions", result)
        self.assertEqual(len(result["applied_promotions"]), 0)
        self.assertIn("Improvement loop persistence skipped by request.", result["warnings"])
        repo.promote_prompt_version.assert_not_called()

    @patch("packages.graph.improvement_loop.OpportunityRepository")
    def test_run_improvement_applies_promotions(self, mock_repo_cls):
        repo = MagicMock()
        repo.get_dashboard_snapshot.return_value = {"pipeline": {}, "weekly": {}}
        repo.get_recent_eval_summary.return_value = [{"workflow_name": "offer_forge_workflow", "avg_score": 88}]
        repo.get_prompt_promotion_candidates.return_value = [
            {
                "prompt_version_id": 9,
                "prompt_key": "offer_architect.draft",
                "version": "v20260409120000",
                "status": "candidate",
                "avg_score": 90,
                "eval_count": 4,
            }
        ]
        repo.promote_prompt_version.return_value = {
            "id": 9,
            "prompt_key": "offer_architect.draft",
            "version": "v20260409120000",
        }
        mock_repo_cls.return_value = repo

        result = improvement_loop.run_improvement_loop_workflow(
            settings=Settings(enable_model_routing=False),
            window_days=14,
            skip_persist=False,
        )

        self.assertEqual(len(result["promotion_recommendations"]), 1)
        self.assertEqual(len(result["applied_promotions"]), 1)
        repo.promote_prompt_version.assert_called_once()


if __name__ == "__main__":
    unittest.main()
