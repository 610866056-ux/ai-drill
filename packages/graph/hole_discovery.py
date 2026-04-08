from hashlib import sha1
from typing import Any, TypedDict

from packages.agents.hole_discovery import (
    cluster_signal_items,
    collect_market_signals,
    score_clusters_for_opportunities,
)
from packages.config.settings import Settings
from packages.db.repository import DatabaseUnavailableError, OpportunityRepository
from packages.delivery.brief import build_weekly_market_hole_brief
from packages.observability.langfuse_tracing import WorkflowTracer, build_workflow_tracer

try:
    from langgraph.graph import END, START, StateGraph
except ImportError:  # pragma: no cover
    END = "END"
    START = "START"
    StateGraph = None


class HoleDiscoveryState(TypedDict, total=False):
    niche: str
    max_signals: int
    seed_signals: list[dict[str, Any]]
    raw_signals: list[dict[str, Any]]
    deduped_signals: list[dict[str, Any]]
    clusters: list[dict[str, Any]]
    opportunities: list[dict[str, Any]]
    persisted_opportunity_ids: list[int]
    warnings: list[str]
    review_packet: dict[str, Any]
    generated_brief: str
    tracer: WorkflowTracer


def run_hole_discovery_workflow(
    settings: Settings,
    niche: str | None = None,
    max_signals: int | None = None,
    seed_signals: list[dict[str, Any]] | None = None,
    skip_persist: bool = False,
) -> dict[str, Any]:
    if StateGraph is None:  # pragma: no cover
        raise RuntimeError("langgraph is not installed. Add it to your environment to run workflows.")

    resolved_niche = niche or settings.default_niche
    resolved_max_signals = max_signals or settings.discovery_max_signals
    input_payload = {
        "niche": resolved_niche,
        "max_signals": resolved_max_signals,
        "skip_persist": skip_persist,
    }
    tracer = build_workflow_tracer(
        settings=settings,
        workflow_name="hole_discovery_workflow",
        input_payload=input_payload,
    )

    graph = _build_graph(settings=settings, skip_persist=skip_persist)
    final_state = graph.invoke(
        {
            "niche": resolved_niche,
            "max_signals": resolved_max_signals,
            "seed_signals": seed_signals or [],
            "warnings": [],
            "tracer": tracer,
        }
    )
    tracer.finish(
        {
            "persisted_opportunity_ids": final_state.get("persisted_opportunity_ids", []),
            "opportunity_count": len(final_state.get("opportunities", [])),
            "warnings": final_state.get("warnings", []),
        }
    )
    return {
        "niche": final_state.get("niche", resolved_niche),
        "opportunities": final_state.get("opportunities", []),
        "persisted_opportunity_ids": final_state.get("persisted_opportunity_ids", []),
        "review_packet": final_state.get("review_packet", {}),
        "generated_brief": final_state.get("generated_brief", ""),
        "warnings": final_state.get("warnings", []),
    }


def _build_graph(settings: Settings, skip_persist: bool):
    builder = StateGraph(HoleDiscoveryState)
    builder.add_node("collect_signals", _wrap_traced("collect_signals", _collect_signals_node))
    builder.add_node("dedupe_and_embed", _wrap_traced("dedupe_and_embed", _dedupe_node))
    builder.add_node("cluster_pains", _wrap_traced("cluster_pains", _cluster_node))
    builder.add_node("score_opportunities", _wrap_traced("score_opportunities", _score_node))
    builder.add_node(
        "persist_ranked",
        _wrap_traced("persist_ranked", _persist_node(settings=settings, skip_persist=skip_persist)),
    )
    builder.add_node("prepare_review", _wrap_traced("prepare_review", _review_node))

    builder.add_edge(START, "collect_signals")
    builder.add_edge("collect_signals", "dedupe_and_embed")
    builder.add_edge("dedupe_and_embed", "cluster_pains")
    builder.add_edge("cluster_pains", "score_opportunities")
    builder.add_edge("score_opportunities", "persist_ranked")
    builder.add_edge("persist_ranked", "prepare_review")
    builder.add_edge("prepare_review", END)
    return builder.compile()


def _wrap_traced(step_name: str, fn):
    def _inner(state: HoleDiscoveryState) -> dict[str, Any]:
        tracer = state.get("tracer")
        payload = {"niche": state.get("niche", ""), "max_signals": state.get("max_signals", 0)}
        if tracer:
            return tracer.run_step(step_name=step_name, payload=payload, fn=lambda: fn(state))
        return fn(state)

    return _inner


def _collect_signals_node(state: HoleDiscoveryState) -> dict[str, Any]:
    signals = collect_market_signals(
        niche=state["niche"],
        max_signals=state["max_signals"],
        seed_signals=state.get("seed_signals"),
    )
    return {"raw_signals": signals}


def _dedupe_node(state: HoleDiscoveryState) -> dict[str, Any]:
    seen: set[str] = set()
    deduped: list[dict[str, Any]] = []
    for signal in state.get("raw_signals", []):
        key = f"{signal.get('source', '')}|{signal.get('text', '').strip().lower()}"
        if key in seen:
            continue
        seen.add(key)
        deduped_signal = dict(signal)
        deduped_signal["embedding_stub"] = sha1(deduped_signal.get("text", "").encode("utf-8")).hexdigest()[:12]
        deduped.append(deduped_signal)
    return {"deduped_signals": deduped}


def _cluster_node(state: HoleDiscoveryState) -> dict[str, Any]:
    clusters = cluster_signal_items(state.get("deduped_signals", []))
    return {"clusters": clusters}


def _score_node(state: HoleDiscoveryState) -> dict[str, Any]:
    opportunities = score_clusters_for_opportunities(
        niche=state["niche"],
        clusters=state.get("clusters", []),
    )
    return {"opportunities": opportunities}


def _persist_node(settings: Settings, skip_persist: bool):
    repository = OpportunityRepository(settings)

    def _inner(state: HoleDiscoveryState) -> dict[str, Any]:
        warnings = list(state.get("warnings", []))
        if skip_persist:
            warnings.append("Persistence skipped by request.")
            return {"persisted_opportunity_ids": [], "warnings": warnings}

        try:
            result = repository.save_discovery_run(
                niche=state["niche"],
                signals=state.get("deduped_signals", []),
                clusters=state.get("clusters", []),
                opportunities=state.get("opportunities", []),
            )
            return {"persisted_opportunity_ids": result["opportunity_ids"], "warnings": warnings}
        except DatabaseUnavailableError as exc:
            warnings.append(f"Persistence skipped: {exc}")
            return {"persisted_opportunity_ids": [], "warnings": warnings}

    return _inner


def _review_node(state: HoleDiscoveryState) -> dict[str, Any]:
    opportunities = state.get("opportunities", [])
    ranked = [
        {
            "rank": idx + 1,
            "title": opportunity["title"],
            "score": opportunity["total_score"],
            "pain_statement": opportunity["pain_statement"],
            "promise": opportunity["promise"],
        }
        for idx, opportunity in enumerate(opportunities)
    ]

    review_packet = {
        "approval_required": True,
        "checkpoint": "publish opportunity to pipeline",
        "top_ranked": ranked[:5],
    }
    generated_brief = build_weekly_market_hole_brief(
        niche=state["niche"],
        opportunities=opportunities,
    )
    return {"review_packet": review_packet, "generated_brief": generated_brief}
