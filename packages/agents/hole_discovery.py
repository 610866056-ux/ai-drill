from typing import Any

from packages.agents.opportunity_judge import JudgeWeights, OpportunityJudgeAgent
from packages.agents.scout import ScoutAgent
from packages.agents.synthesizer import SynthesizerAgent


_synthesizer_agent = SynthesizerAgent()
_judge_agent = OpportunityJudgeAgent()


def collect_market_signals(
    niche: str,
    max_signals: int,
    seed_signals: list[dict[str, Any]] | None = None,
    use_live_sources: bool = True,
    strict_live_mode: bool = False,
    timeout_seconds: float = 1.2,
    adapter_config: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    scout = ScoutAgent(
        use_live_sources=use_live_sources,
        strict_live_mode=strict_live_mode,
        timeout_seconds=timeout_seconds,
        adapter_config=adapter_config,
    )
    return scout.collect(niche=niche, max_signals=max_signals, seed_signals=seed_signals)


def cluster_signal_items(signals: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return _synthesizer_agent.cluster(signals)


def score_clusters_for_opportunities(niche: str, clusters: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return _judge_agent.score(niche=niche, clusters=clusters)


def scout_source_breakdown(signals: list[dict[str, Any]]) -> dict[str, int]:
    return ScoutAgent(use_live_sources=False).source_breakdown(signals)


def build_judge_with_weights(weights: dict[str, float]) -> OpportunityJudgeAgent:
    return OpportunityJudgeAgent(weights=JudgeWeights(**weights))


def build_scout_agent(
    use_live_sources: bool,
    strict_live_mode: bool,
    timeout_seconds: float,
    adapter_config: dict[str, Any],
) -> ScoutAgent:
    return ScoutAgent(
        use_live_sources=use_live_sources,
        strict_live_mode=strict_live_mode,
        timeout_seconds=timeout_seconds,
        adapter_config=adapter_config,
    )
