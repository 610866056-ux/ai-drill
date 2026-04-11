import unittest

from packages.agents import (
    OpportunityJudgeAgent,
    ScoutAgent,
    SynthesizerAgent,
    cluster_signal_items,
    collect_market_signals,
    score_clusters_for_opportunities,
)


class ScoutAgentTests(unittest.TestCase):
    def test_collect_returns_typed_signals_with_tags(self):
        scout = ScoutAgent(use_live_sources=False)
        signals = scout.collect(
            niche="local business customer-review intelligence",
            max_signals=3,
        )
        self.assertEqual(len(signals), 3)
        self.assertIn("external_id", signals[0])
        self.assertIn("tags", signals[0])
        self.assertIn("relevance_score", signals[0])
        self.assertGreaterEqual(len(signals[0]["tags"]), 1)

    def test_source_breakdown(self):
        scout = ScoutAgent(use_live_sources=False)
        signals = scout.collect(niche="local business customer-review intelligence", max_signals=5)
        breakdown = scout.source_breakdown(signals)
        self.assertGreaterEqual(sum(breakdown.values()), 5)

    def test_chinese_niche_tokenization(self):
        scout = ScoutAgent(use_live_sources=False)
        tokens = scout._tokenize_niche("本地商家客户评价")
        self.assertIn("客户", tokens)
        self.assertIn("评价", tokens)


class SynthesizerAgentTests(unittest.TestCase):
    def test_cluster_contains_decision_bottlenecks(self):
        signals = collect_market_signals(
            niche="local business customer-review intelligence",
            max_signals=5,
            use_live_sources=False,
        )
        clusters = cluster_signal_items(signals)
        self.assertGreater(len(clusters), 0)
        self.assertIn("decision_bottlenecks", clusters[0])
        self.assertGreater(len(clusters[0]["decision_bottlenecks"]), 0)


class OpportunityJudgeTests(unittest.TestCase):
    def test_score_outputs_ranked_opportunities(self):
        signals = collect_market_signals(
            niche="local business customer-review intelligence",
            max_signals=5,
            use_live_sources=False,
        )
        clusters = cluster_signal_items(signals)
        opportunities = score_clusters_for_opportunities(
            niche="local business customer-review intelligence",
            clusters=clusters,
        )
        self.assertGreater(len(opportunities), 0)
        self.assertIn("rationale", opportunities[0])
        self.assertGreaterEqual(opportunities[0]["total_score"], opportunities[-1]["total_score"])

    def test_custom_weights(self):
        judge = OpportunityJudgeAgent()
        self.assertAlmostEqual(judge.weights.frequency, 0.24)


if __name__ == "__main__":
    unittest.main()
