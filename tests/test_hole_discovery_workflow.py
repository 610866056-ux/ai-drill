import unittest
from unittest.mock import MagicMock, patch

from packages.config.settings import Settings
from packages.delivery.brief import build_weekly_market_hole_brief
from packages.graph import hole_discovery


@unittest.skipIf(hole_discovery.StateGraph is None, "langgraph is not installed")
class HoleDiscoveryWorkflowTests(unittest.TestCase):
    def test_run_hole_discovery_generates_ranked_opportunities(self):
        settings = Settings(scout_use_live_sources=False)
        result = hole_discovery.run_hole_discovery_workflow(
            settings=settings,
            niche="local business customer-review intelligence",
            max_signals=5,
            skip_persist=True,
        )

        self.assertGreater(len(result["opportunities"]), 0)
        self.assertTrue(result["review_packet"]["approval_required"])
        self.assertIn("scout_report", result)
        self.assertIn("synthesizer_report", result)
        self.assertIn("judge_report", result)
        self.assertIn("collection_mode", result["scout_report"])
        self.assertIn("Weekly Market-Hole Brief", result["generated_brief"])
        self.assertIn("Persistence skipped by request.", result["warnings"])

    def test_run_hole_discovery_strict_live_mode_without_sources(self):
        settings = Settings(
            scout_use_live_sources=True,
            scout_strict_live_mode=True,
            scout_enable_rss_adapter=False,
            scout_enable_reddit_adapter=False,
            scout_enable_hn_api_adapter=False,
        )
        result = hole_discovery.run_hole_discovery_workflow(
            settings=settings,
            niche="local business customer-review intelligence",
            max_signals=5,
            skip_persist=True,
        )

        self.assertEqual(result["scout_report"]["collection_mode"], "live_strict_no_data")
        self.assertEqual(result["scout_report"]["signal_count"], 0)
        self.assertEqual(result["scout_report"]["adapter_failure_count"], 0)
        self.assertIn("Strict live mode is enabled and no live signals were collected; fallback disabled.", result["warnings"])

    def test_brief_builder_renders_required_sections(self):
        brief = build_weekly_market_hole_brief(
            niche="small-team competitor intelligence packs",
            opportunities=[
                {
                    "title": "Pricing and Packaging Confusion Sprint",
                    "pain_statement": "Buyers cannot map tiers to outcomes",
                    "total_score": 88.0,
                }
            ],
        )
        self.assertIn("Top Complaints", brief)
        self.assertIn("3 Recommended Actions", brief)
        self.assertIn("Ready-to-Use Execution Asset", brief)

    @patch("packages.graph.hole_discovery.OpportunityRepository")
    def test_persist_node_surfaces_24h_dedupe_warning(self, mock_repo_cls):
        repo = MagicMock()
        repo.save_discovery_run.return_value = {
            "opportunity_ids": [],
            "deduped_existing_opportunity_ids": [5, 7],
        }
        mock_repo_cls.return_value = repo

        node = hole_discovery._persist_node(settings=Settings(), skip_persist=False)
        payload = node(
            {
                "niche": "customer reviews",
                "deduped_signals": [],
                "clusters": [],
                "opportunities": [],
                "warnings": [],
            }
        )

        self.assertEqual(payload["persisted_opportunity_ids"], [])
        self.assertEqual(payload["deduped_existing_opportunity_ids"], [5, 7])
        self.assertIn("24h dedupe skipped duplicate opportunities", " ".join(payload["warnings"]))


if __name__ == "__main__":
    unittest.main()
