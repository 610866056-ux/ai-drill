from typing import Any, TypedDict

from packages.config.settings import Settings
from packages.db.repository import DatabaseUnavailableError, OpportunityRepository
from packages.improvement.prompt_promotion import PromptPromotionPolicy
from packages.llm.router import LiteLLMRouter
from packages.observability.langfuse_tracing import WorkflowTracer, build_workflow_tracer
from packages.ops.notifications import notify_event

try:
    from langgraph.graph import END, START, StateGraph
except ImportError:  # pragma: no cover
    END = "END"
    START = "START"
    StateGraph = None


class ImprovementLoopState(TypedDict, total=False):
    window_days: int
    skip_persist: bool
    auto_rollback: bool
    dashboard_snapshot: dict[str, Any]
    eval_summary: list[dict[str, Any]]
    promotion_candidates: list[dict[str, Any]]
    promotion_recommendations: list[dict[str, Any]]
    rejected_promotions: list[dict[str, Any]]
    applied_promotions: list[dict[str, Any]]
    rollback_candidates: list[dict[str, Any]]
    applied_rollbacks: list[dict[str, Any]]
    model_summary: str
    warnings: list[str]
    review_packet: dict[str, Any]
    tracer: WorkflowTracer


def run_improvement_loop_workflow(
    settings: Settings,
    window_days: int | None = None,
    skip_persist: bool = False,
    auto_rollback: bool | None = None,
) -> dict[str, Any]:
    if StateGraph is None:  # pragma: no cover
        raise RuntimeError("langgraph is not installed. Add it to your environment to run workflows.")

    resolved_window_days = window_days or settings.improvement_window_days
    resolved_window_days = max(1, min(resolved_window_days, 90))

    resolved_auto_rollback = settings.improvement_auto_rollback_enabled if auto_rollback is None else bool(auto_rollback)

    input_payload = {
        "window_days": resolved_window_days,
        "skip_persist": skip_persist,
        "auto_rollback": resolved_auto_rollback,
    }
    tracer = build_workflow_tracer(
        settings=settings,
        workflow_name="improvement_loop_workflow",
        input_payload=input_payload,
    )

    graph = _build_graph(settings=settings)
    final_state = graph.invoke(
        {
            "window_days": resolved_window_days,
            "skip_persist": skip_persist,
            "auto_rollback": resolved_auto_rollback,
            "warnings": [],
            "tracer": tracer,
        }
    )

    warnings = list(final_state.get("warnings", []))
    notification = None
    if settings.ops_notify_improvement:
        notification = notify_event(
            settings=settings,
            event_type="improvement_loop.completed",
            payload={
                "window_days": resolved_window_days,
                "recommendation_count": len(final_state.get("promotion_recommendations", [])),
                "rejected_count": len(final_state.get("rejected_promotions", [])),
                "applied_count": len(final_state.get("applied_promotions", [])),
                "rollback_candidate_count": len(final_state.get("rollback_candidates", [])),
                "rollback_applied_count": len(final_state.get("applied_rollbacks", [])),
                "warnings": warnings,
            },
        )
        if not notification.get("sent", False):
            warnings.append(f"Ops notification not sent: {notification.get('reason', 'unknown')}")

    tracer.finish(
        {
            "window_days": resolved_window_days,
            "recommendation_count": len(final_state.get("promotion_recommendations", [])),
            "rejected_count": len(final_state.get("rejected_promotions", [])),
            "applied_count": len(final_state.get("applied_promotions", [])),
            "rollback_candidate_count": len(final_state.get("rollback_candidates", [])),
            "rollback_applied_count": len(final_state.get("applied_rollbacks", [])),
            "warnings": warnings,
            "notification": notification,
        }
    )

    return {
        "window_days": resolved_window_days,
        "dashboard_snapshot": final_state.get("dashboard_snapshot", {}),
        "eval_summary": final_state.get("eval_summary", []),
        "promotion_candidates": final_state.get("promotion_candidates", []),
        "promotion_recommendations": final_state.get("promotion_recommendations", []),
        "rejected_promotions": final_state.get("rejected_promotions", []),
        "applied_promotions": final_state.get("applied_promotions", []),
        "rollback_candidates": final_state.get("rollback_candidates", []),
        "applied_rollbacks": final_state.get("applied_rollbacks", []),
        "model_summary": final_state.get("model_summary", ""),
        "review_packet": final_state.get("review_packet", {}),
        "warnings": warnings,
        "notification": notification,
    }


def _build_graph(settings: Settings):
    builder = StateGraph(ImprovementLoopState)
    builder.add_node("collect_metrics", _wrap_traced("collect_metrics", _collect_metrics_node(settings)))
    builder.add_node("load_candidates", _wrap_traced("load_candidates", _load_candidates_node(settings)))
    builder.add_node("evaluate", _wrap_traced("evaluate", _evaluate_node(settings)))
    builder.add_node("apply_promotions", _wrap_traced("apply_promotions", _apply_promotions_node(settings)))
    builder.add_node("evaluate_rollbacks", _wrap_traced("evaluate_rollbacks", _evaluate_rollbacks_node(settings)))
    builder.add_node("prepare_review", _wrap_traced("prepare_review", _prepare_review_node))

    builder.add_edge(START, "collect_metrics")
    builder.add_edge("collect_metrics", "load_candidates")
    builder.add_edge("load_candidates", "evaluate")
    builder.add_edge("evaluate", "apply_promotions")
    builder.add_edge("apply_promotions", "evaluate_rollbacks")
    builder.add_edge("evaluate_rollbacks", "prepare_review")
    builder.add_edge("prepare_review", END)
    return builder.compile()


def _wrap_traced(step_name: str, fn):
    def _inner(state: ImprovementLoopState) -> dict[str, Any]:
        tracer = state.get("tracer")
        payload = {"window_days": state.get("window_days", 0)}
        if tracer:
            return tracer.run_step(step_name=step_name, payload=payload, fn=lambda: fn(state))
        return fn(state)

    return _inner


def _collect_metrics_node(settings: Settings):
    repo = OpportunityRepository(settings)

    def _inner(state: ImprovementLoopState) -> dict[str, Any]:
        warnings = list(state.get("warnings", []))
        window_days = int(state.get("window_days", settings.improvement_window_days))
        try:
            dashboard_snapshot = repo.get_dashboard_snapshot(window_days=window_days)
            eval_summary = repo.get_recent_eval_summary(window_days=window_days)
        except DatabaseUnavailableError as exc:
            warnings.append(f"Improvement loop metrics unavailable: {exc}")
            return {
                "dashboard_snapshot": {},
                "eval_summary": [],
                "warnings": warnings,
            }

        return {
            "dashboard_snapshot": dashboard_snapshot,
            "eval_summary": eval_summary,
            "warnings": warnings,
        }

    return _inner


def _load_candidates_node(settings: Settings):
    repo = OpportunityRepository(settings)

    def _inner(state: ImprovementLoopState) -> dict[str, Any]:
        warnings = list(state.get("warnings", []))
        window_days = int(state.get("window_days", settings.improvement_window_days))
        try:
            candidates = repo.get_prompt_promotion_candidates(window_days=window_days)
            return {"promotion_candidates": candidates, "warnings": warnings}
        except DatabaseUnavailableError as exc:
            warnings.append(f"Prompt candidates unavailable: {exc}")
            return {"promotion_candidates": [], "warnings": warnings}

    return _inner


def _evaluate_node(settings: Settings):
    policy = PromptPromotionPolicy(
        min_eval_score=settings.improvement_min_eval_score,
        min_samples=settings.improvement_min_samples,
        min_score_lift=settings.improvement_min_score_lift,
        min_sample_coverage=settings.improvement_min_sample_coverage,
    )
    router = LiteLLMRouter(settings)

    def _inner(state: ImprovementLoopState) -> dict[str, Any]:
        warnings = list(state.get("warnings", []))
        candidates = state.get("promotion_candidates", [])
        decisions = policy.evaluate(candidates)
        recommendations = decisions["recommended"]
        recommendations = recommendations[: settings.improvement_max_promotions_per_run]
        rejected = decisions["rejected"]

        fallback_summary = _build_fallback_summary(
            recommendations=recommendations,
            eval_summary=state.get("eval_summary", []),
            rejected_count=len(rejected),
        )
        model_summary = fallback_summary

        if router.enabled:
            response = router.generate_text(
                system_prompt=(
                    "You are an operations strategist. Summarize prompt-promotion recommendations "
                    "in concise bullet points for an internal operator."
                ),
                user_prompt=(
                    "Eval summary:\n"
                    f"{state.get('eval_summary', [])}\n\n"
                    "Promotion recommendations:\n"
                    f"{recommendations}\n\n"
                    "Rejected promotions:\n"
                    f"{rejected}\n"
                ),
                max_tokens=280,
                temperature=0.1,
            )
            if response.get("ok") and response.get("text"):
                model_summary = response["text"].strip()
            else:
                warnings.append(f"Model summary fallback used: {response.get('reason', 'unknown')}")

        return {
            "promotion_recommendations": recommendations,
            "rejected_promotions": rejected,
            "model_summary": model_summary,
            "warnings": warnings,
        }

    return _inner


def _apply_promotions_node(settings: Settings):
    repo = OpportunityRepository(settings)

    def _inner(state: ImprovementLoopState) -> dict[str, Any]:
        warnings = list(state.get("warnings", []))
        if state.get("skip_persist", False):
            warnings.append("Improvement loop persistence skipped by request.")
            return {"applied_promotions": [], "warnings": warnings}

        applied: list[dict[str, Any]] = []
        for rec in state.get("promotion_recommendations", []):
            before_active_id = rec.get("active_prompt_version_id")
            try:
                promoted = repo.promote_prompt_version(
                    prompt_version_id=int(rec["prompt_version_id"]),
                    reason=f"improvement_loop: {rec.get('reason', '')}",
                )
            except DatabaseUnavailableError as exc:
                warnings.append(f"Promotion skipped due to database error: {exc}")
                continue

            if promoted:
                try:
                    repo.log_prompt_promotion_event(
                        prompt_key=str(rec.get("prompt_key", "")),
                        decision="promoted",
                        from_prompt_version_id=int(before_active_id) if before_active_id else None,
                        to_prompt_version_id=int(promoted.get("id")),
                        reason=str(rec.get("reason", "")),
                        metadata={
                            "score_lift": rec.get("score_lift"),
                            "avg_score": rec.get("avg_score"),
                            "eval_count": rec.get("eval_count"),
                            "active_avg_score": rec.get("active_avg_score"),
                            "active_eval_count": rec.get("active_eval_count"),
                        },
                    )
                except DatabaseUnavailableError as exc:
                    warnings.append(f"Promotion event log skipped due to database error: {exc}")

                applied.append(
                    {
                        "prompt_version_id": promoted.get("id"),
                        "prompt_key": promoted.get("prompt_key"),
                        "version": promoted.get("version"),
                        "reason": rec.get("reason", ""),
                    }
                )

        if not applied and state.get("promotion_recommendations"):
            warnings.append("No prompt promotions were applied.")

        return {"applied_promotions": applied, "warnings": warnings}

    return _inner


def _evaluate_rollbacks_node(settings: Settings):
    repo = OpportunityRepository(settings)

    def _inner(state: ImprovementLoopState) -> dict[str, Any]:
        warnings = list(state.get("warnings", []))
        if not state.get("auto_rollback", settings.improvement_auto_rollback_enabled):
            return {"rollback_candidates": [], "applied_rollbacks": [], "warnings": warnings}

        window_days = int(state.get("window_days", settings.improvement_window_days))
        try:
            candidates = repo.get_auto_rollback_candidates(
                window_days=window_days,
                max_allowed_score_drop=settings.improvement_max_allowed_score_drop,
                min_eval_samples=settings.improvement_auto_rollback_min_samples,
            )
        except DatabaseUnavailableError as exc:
            warnings.append(f"Rollback candidates unavailable: {exc}")
            return {"rollback_candidates": [], "applied_rollbacks": [], "warnings": warnings}

        if state.get("skip_persist", False):
            warnings.append("Auto rollback evaluation completed (persistence skipped by request).")
            return {"rollback_candidates": candidates, "applied_rollbacks": [], "warnings": warnings}

        applied: list[dict[str, Any]] = []
        for candidate in candidates:
            prompt_key = str(candidate.get("prompt_key", ""))
            target_version = candidate.get("previous_prompt_version_id")
            if not prompt_key or not target_version:
                continue
            try:
                restored = repo.rollback_prompt_promotion(
                    prompt_key=prompt_key,
                    to_prompt_version_id=int(target_version),
                    reason=(
                        "auto rollback: score_drop "
                        f"{candidate.get('score_drop')} exceeds threshold "
                        f"{settings.improvement_max_allowed_score_drop}"
                    ),
                )
            except DatabaseUnavailableError as exc:
                warnings.append(f"Auto rollback skipped due to database error: {exc}")
                continue
            if restored:
                applied.append(
                    {
                        "prompt_key": restored.get("prompt_key"),
                        "restored_prompt_version_id": restored.get("id"),
                        "previous_active_prompt_version_id": restored.get("previous_active_prompt_version_id"),
                        "score_drop": candidate.get("score_drop"),
                    }
                )

        if candidates and not applied:
            warnings.append("Rollback candidates detected but no auto rollback was applied.")

        return {
            "rollback_candidates": candidates,
            "applied_rollbacks": applied,
            "warnings": warnings,
        }

    return _inner


def _prepare_review_node(state: ImprovementLoopState) -> dict[str, Any]:
    recommendations = state.get("promotion_recommendations", [])
    rejected = state.get("rejected_promotions", [])
    applied = state.get("applied_promotions", [])
    rollback_candidates = state.get("rollback_candidates", [])
    applied_rollbacks = state.get("applied_rollbacks", [])
    review_packet = {
        "approval_required": True,
        "checkpoint": "update scoring weights and prompts",
        "recommendation_count": len(recommendations),
        "rejected_count": len(rejected),
        "applied_count": len(applied),
        "rollback_candidate_count": len(rollback_candidates),
        "rollback_applied_count": len(applied_rollbacks),
        "top_recommendations": recommendations[:5],
        "rejected_candidates": rejected[:5],
        "top_rollback_candidates": rollback_candidates[:5],
        "applied_rollbacks": applied_rollbacks[:5],
        "model_summary": state.get("model_summary", ""),
    }
    return {"review_packet": review_packet}


def _build_fallback_summary(
    recommendations: list[dict[str, Any]],
    eval_summary: list[dict[str, Any]],
    rejected_count: int = 0,
) -> str:
    if not recommendations:
        return f"No prompt promotions recommended in this window. Rejected candidates: {rejected_count}."

    top_workflow = eval_summary[0]["workflow_name"] if eval_summary else "unknown"
    lines = [
        f"Top evaluated workflow: {top_workflow}",
        "Recommended prompt promotions:",
    ]
    for item in recommendations[:3]:
        lines.append(
            f"- {item.get('prompt_key')}::{item.get('version')} "
            f"(avg {item.get('avg_score')}, samples {item.get('eval_count')}, lift {item.get('score_lift')})"
        )
    lines.append(f"Rejected candidate count: {rejected_count}")
    return "\n".join(lines)
