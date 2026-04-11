from hashlib import sha1
from typing import Any, TypedDict

from packages.agents.hole_discovery import (
    build_scout_agent,
    build_judge_with_weights,
    cluster_signal_items,
    scout_source_breakdown,
)
from packages.config.settings import Settings
from packages.db.repository import DatabaseUnavailableError, OpportunityRepository
from packages.delivery.brief import build_weekly_market_hole_brief
from packages.observability.langfuse_tracing import WorkflowTracer, build_workflow_tracer
from packages.ops.notifications import notify_event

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
    scout_report: dict[str, Any]
    synthesizer_report: dict[str, Any]
    judge_report: dict[str, Any]
    persisted_opportunity_ids: list[int]
    deduped_existing_opportunity_ids: list[int]
    warnings: list[str]
    review_packet: dict[str, Any]
    generated_brief: str
    tracer: WorkflowTracer


def run_hole_discovery_workflow(
    settings: Settings,
    niche: str | None = None,
    max_signals: int | None = None,
    seed_signals: list[dict[str, Any]] | None = None,
    strict_live_mode: bool | None = None,
    skip_persist: bool = False,
) -> dict[str, Any]:
    if StateGraph is None:  # pragma: no cover
        raise RuntimeError("langgraph is not installed. Add it to your environment to run workflows.")

    resolved_niche = niche or settings.default_niche
    resolved_max_signals = max_signals or settings.discovery_max_signals
    input_payload = {
        "niche": resolved_niche,
        "max_signals": resolved_max_signals,
        "strict_live_mode": strict_live_mode,
        "skip_persist": skip_persist,
    }
    tracer = build_workflow_tracer(
        settings=settings,
        workflow_name="hole_discovery_workflow",
        input_payload=input_payload,
    )

    graph = _build_graph(
        settings=settings,
        skip_persist=skip_persist,
        strict_live_mode=strict_live_mode,
    )
    final_state = graph.invoke(
        {
            "niche": resolved_niche,
            "max_signals": resolved_max_signals,
            "seed_signals": seed_signals or [],
            "warnings": [],
            "tracer": tracer,
        }
    )
    warnings = list(final_state.get("warnings", []))
    notification = None
    if settings.ops_notify_discovery:
        notification = notify_event(
            settings=settings,
            event_type="hole_discovery.completed",
            payload={
                "niche": final_state.get("niche", resolved_niche),
                "opportunity_count": len(final_state.get("opportunities", [])),
                "persisted_opportunity_ids": final_state.get("persisted_opportunity_ids", []),
                "collection_mode": final_state.get("scout_report", {}).get("collection_mode"),
                "warnings": warnings,
            },
        )
        if not notification.get("sent", False):
            warnings.append(f"Ops notification not sent: {notification.get('reason', 'unknown')}")

    tracer.finish(
        {
            "persisted_opportunity_ids": final_state.get("persisted_opportunity_ids", []),
            "opportunity_count": len(final_state.get("opportunities", [])),
            "warnings": warnings,
            "notification": notification,
        }
    )

    return {
        "niche": final_state.get("niche", resolved_niche),
        "opportunities": final_state.get("opportunities", []),
        "scout_report": final_state.get("scout_report", {}),
        "synthesizer_report": final_state.get("synthesizer_report", {}),
        "judge_report": final_state.get("judge_report", {}),
        "persisted_opportunity_ids": final_state.get("persisted_opportunity_ids", []),
        "deduped_existing_opportunity_ids": final_state.get("deduped_existing_opportunity_ids", []),
        "review_packet": final_state.get("review_packet", {}),
        "generated_brief": final_state.get("generated_brief", ""),
        "warnings": warnings,
        "notification": notification,
    }


def _build_graph(
    settings: Settings,
    skip_persist: bool,
    strict_live_mode: bool | None,
):
    builder = StateGraph(HoleDiscoveryState)
    builder.add_node(
        "collect_signals",
        _wrap_traced(
            "collect_signals",
            _collect_signals_node(settings=settings, strict_live_mode=strict_live_mode),
        ),
    )
    builder.add_node("dedupe_and_embed", _wrap_traced("dedupe_and_embed", _dedupe_node))
    builder.add_node("cluster_pains", _wrap_traced("cluster_pains", _cluster_node))
    builder.add_node(
        "score_opportunities",
        _wrap_traced("score_opportunities", _score_node(settings=settings)),
    )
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


def _collect_signals_node(settings: Settings, strict_live_mode: bool | None):
    resolved_strict_live_mode = (
        settings.scout_strict_live_mode
        if strict_live_mode is None
        else strict_live_mode
    )
    scout = build_scout_agent(
        use_live_sources=settings.scout_use_live_sources,
        strict_live_mode=resolved_strict_live_mode,
        timeout_seconds=settings.scout_http_timeout_seconds,
        adapter_config=settings.scout_adapter_config,
    )

    def _inner(state: HoleDiscoveryState) -> dict[str, Any]:
        warnings = list(state.get("warnings", []))
        signals = scout.collect(
            niche=state["niche"],
            max_signals=state["max_signals"],
            seed_signals=state.get("seed_signals"),
        )
        collection_report = scout.last_collection_report
        collection_mode = collection_report.get("collection_mode")
        adapter_count = int(collection_report.get("adapter_count", 0))
        adapter_failures = int(collection_report.get("adapter_failure_count", 0))
        if settings.scout_use_live_sources and collection_mode == "fixture_fallback":
            warnings.append("Live adapters returned no data; fixture fallback was used.")
        if resolved_strict_live_mode and collection_mode == "live_strict_no_data":
            warnings.append("Strict live mode is enabled and no live signals were collected; fallback disabled.")
        if settings.scout_use_live_sources and adapter_count > 0 and adapter_failures == adapter_count:
            warnings.append("All enabled scout adapters failed in this run. Check DNS/network timeout and source accessibility.")
        filtered_out_count = int(collection_report.get("filtered_out_count", 0))
        candidate_signal_count = int(collection_report.get("candidate_signal_count", 0))
        if candidate_signal_count > 0 and filtered_out_count == candidate_signal_count:
            warnings.append("Scout quality filter removed all candidate signals; try broader niche keywords or lower SCOUT_MIN_RELEVANCE_SCORE.")

        scout_report = {
            "signal_count": len(signals),
            "source_type_breakdown": scout_source_breakdown(signals),
            "live_sources_enabled": settings.scout_use_live_sources,
            "strict_live_mode": resolved_strict_live_mode,
            "collection_mode": (
                collection_mode
                or (signals[0].get("source_metadata", {}).get("collection_mode") if signals else "none")
            ),
            "adapter_retries": collection_report.get("adapter_retries", 0),
            "retry_backoff_seconds": collection_report.get("retry_backoff_seconds", 0.0),
            "retry_on_empty": collection_report.get("retry_on_empty", False),
            "adapter_diagnostics": collection_report.get("adapter_diagnostics", []),
            "adapter_success_count": collection_report.get("adapter_success_count", 0),
            "adapter_failure_count": collection_report.get("adapter_failure_count", 0),
            "adapter_empty_count": collection_report.get("adapter_empty_count", 0),
            "min_relevance_score": collection_report.get("min_relevance_score", 0.0),
            "candidate_signal_count": collection_report.get("candidate_signal_count", 0),
            "filtered_out_count": collection_report.get("filtered_out_count", 0),
            "kept_signal_count": collection_report.get("kept_signal_count", len(signals)),
            "avg_relevance_score": collection_report.get("avg_relevance_score", 0.0),
            "top_relevance_score": collection_report.get("top_relevance_score", 0.0),
            "filtered_examples": collection_report.get("filtered_examples", []),
        }
        return {"raw_signals": signals, "scout_report": scout_report, "warnings": warnings}

    return _inner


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
    synthesizer_report = {
        "cluster_count": len(clusters),
        "top_cluster_key": clusters[0]["cluster_key"] if clusters else None,
    }
    return {"clusters": clusters, "synthesizer_report": synthesizer_report}


def _score_node(settings: Settings):
    judge = build_judge_with_weights(settings.judge_weights)

    def _inner(state: HoleDiscoveryState) -> dict[str, Any]:
        opportunities = judge.score(
            niche=state["niche"],
            clusters=state.get("clusters", []),
        )
        judge_report = {
            "weights": settings.judge_weights,
            "opportunities_ranked": len(opportunities),
            "top_score": opportunities[0]["total_score"] if opportunities else 0,
        }
        return {"opportunities": opportunities, "judge_report": judge_report}

    return _inner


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
            deduped_existing_ids = result.get("deduped_existing_opportunity_ids", [])
            if deduped_existing_ids:
                warnings.append(
                    "24h dedupe skipped duplicate opportunities for existing niche+cluster_key entries."
                )
            return {
                "persisted_opportunity_ids": result["opportunity_ids"],
                "deduped_existing_opportunity_ids": deduped_existing_ids,
                "warnings": warnings,
            }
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
            "rationale": opportunity.get("rationale", ""),
        }
        for idx, opportunity in enumerate(opportunities)
    ]

    review_packet = {
        "approval_required": True,
        "checkpoint": "publish opportunity to pipeline",
        "reports": {
            "scout": state.get("scout_report", {}),
            "synthesizer": state.get("synthesizer_report", {}),
            "judge": state.get("judge_report", {}),
        },
        "top_ranked": ranked[:5],
    }
    generated_brief = build_weekly_market_hole_brief(
        niche=state["niche"],
        opportunities=opportunities,
    )
    return {"review_packet": review_packet, "generated_brief": generated_brief}
