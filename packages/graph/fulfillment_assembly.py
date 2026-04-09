from pathlib import Path
from typing import Any, TypedDict

from packages.agents import DeliveryAgent, LearningAgent
from packages.config.settings import Settings
from packages.db.repository import DatabaseUnavailableError, OpportunityRepository
from packages.evals import ModelEvaluator
from packages.llm.router import LiteLLMRouter
from packages.observability.langfuse_tracing import WorkflowTracer, build_workflow_tracer
from packages.ops.notifications import notify_event

try:
    from langgraph.graph import END, START, StateGraph
except ImportError:  # pragma: no cover
    END = "END"
    START = "START"
    StateGraph = None


class FulfillmentAssemblyState(TypedDict, total=False):
    order_id: int | None
    artifact_type: str
    skip_persist: bool
    order: dict[str, Any]
    intake_summary: dict[str, Any]
    task_graph: list[dict[str, Any]]
    retrieved_assets: dict[str, Any]
    delivery_artifact: dict[str, Any]
    delivery_eval: dict[str, Any]
    learning_asset: dict[str, Any]
    persisted_deliverable_id: int | None
    persisted_delivery_eval_result_id: int | None
    persisted_prompt_version_id: int | None
    persisted_eval_result_id: int | None
    warnings: list[str]
    review_packet: dict[str, Any]
    tracer: WorkflowTracer


def run_fulfillment_assembly_workflow(
    settings: Settings,
    order_id: int | None = None,
    artifact_type: str | None = None,
    skip_persist: bool = False,
) -> dict[str, Any]:
    if StateGraph is None:  # pragma: no cover
        raise RuntimeError("langgraph is not installed. Add it to your environment to run workflows.")

    resolved_artifact_type = artifact_type or settings.fulfillment_default_artifact_type
    input_payload = {
        "order_id": order_id,
        "artifact_type": resolved_artifact_type,
        "skip_persist": skip_persist,
    }
    tracer = build_workflow_tracer(
        settings=settings,
        workflow_name="fulfillment_assembly_workflow",
        input_payload=input_payload,
    )

    graph = _build_graph(settings=settings)
    final_state = graph.invoke(
        {
            "order_id": order_id,
            "artifact_type": resolved_artifact_type,
            "skip_persist": skip_persist,
            "warnings": [],
            "tracer": tracer,
        }
    )

    warnings = list(final_state.get("warnings", []))
    notification = None
    if settings.ops_notify_fulfillment:
        notification = notify_event(
            settings=settings,
            event_type="fulfillment_assembly.completed",
            payload={
                "order_id": final_state.get("order", {}).get("id"),
                "client_name": final_state.get("order", {}).get("client_name"),
                "artifact_type": final_state.get("delivery_artifact", {}).get("artifact_type"),
                "delivery_eval_score": final_state.get("delivery_eval", {}).get("score"),
                "persisted_deliverable_id": final_state.get("persisted_deliverable_id"),
                "persisted_delivery_eval_result_id": final_state.get("persisted_delivery_eval_result_id"),
                "persisted_prompt_version_id": final_state.get("persisted_prompt_version_id"),
                "persisted_eval_result_id": final_state.get("persisted_eval_result_id"),
                "warnings": warnings,
            },
        )
        if not notification.get("sent", False):
            warnings.append(f"Ops notification not sent: {notification.get('reason', 'unknown')}")

    tracer.finish(
        {
            "order_id": final_state.get("order", {}).get("id"),
            "persisted_deliverable_id": final_state.get("persisted_deliverable_id"),
            "persisted_delivery_eval_result_id": final_state.get("persisted_delivery_eval_result_id"),
            "persisted_prompt_version_id": final_state.get("persisted_prompt_version_id"),
            "persisted_eval_result_id": final_state.get("persisted_eval_result_id"),
            "warnings": warnings,
            "notification": notification,
        }
    )

    return {
        "order": final_state.get("order", {}),
        "intake_summary": final_state.get("intake_summary", {}),
        "task_graph": final_state.get("task_graph", []),
        "delivery_artifact": final_state.get("delivery_artifact", {}),
        "delivery_eval": final_state.get("delivery_eval", {}),
        "learning_asset": final_state.get("learning_asset", {}),
        "persisted_deliverable_id": final_state.get("persisted_deliverable_id"),
        "persisted_delivery_eval_result_id": final_state.get("persisted_delivery_eval_result_id"),
        "persisted_prompt_version_id": final_state.get("persisted_prompt_version_id"),
        "persisted_eval_result_id": final_state.get("persisted_eval_result_id"),
        "review_packet": final_state.get("review_packet", {}),
        "warnings": warnings,
        "notification": notification,
    }


def _build_graph(settings: Settings):
    builder = StateGraph(FulfillmentAssemblyState)
    builder.add_node("load_order", _wrap_traced("load_order", _load_order_node(settings)))
    builder.add_node("parse_intake", _wrap_traced("parse_intake", _parse_intake_node))
    builder.add_node("plan_tasks", _wrap_traced("plan_tasks", _plan_tasks_node))
    builder.add_node("retrieve_assets", _wrap_traced("retrieve_assets", _retrieve_assets_node(settings)))
    builder.add_node("draft_delivery", _wrap_traced("draft_delivery", _draft_delivery_node(settings)))
    builder.add_node("evaluate_delivery", _wrap_traced("evaluate_delivery", _evaluate_delivery_node(settings)))
    builder.add_node("persist_delivery", _wrap_traced("persist_delivery", _persist_delivery_node(settings)))
    builder.add_node("learn", _wrap_traced("learn", _learn_node(settings)))
    builder.add_node("prepare_review", _wrap_traced("prepare_review", _prepare_review_node))

    builder.add_edge(START, "load_order")
    builder.add_conditional_edges(
        "load_order",
        _route_after_load,
        {"parse_intake": "parse_intake", "prepare_review": "prepare_review"},
    )
    builder.add_edge("parse_intake", "plan_tasks")
    builder.add_edge("plan_tasks", "retrieve_assets")
    builder.add_edge("retrieve_assets", "draft_delivery")
    builder.add_edge("draft_delivery", "evaluate_delivery")
    builder.add_edge("evaluate_delivery", "persist_delivery")
    builder.add_edge("persist_delivery", "learn")
    builder.add_edge("learn", "prepare_review")
    builder.add_edge("prepare_review", END)
    return builder.compile()


def _wrap_traced(step_name: str, fn):
    def _inner(state: FulfillmentAssemblyState) -> dict[str, Any]:
        tracer = state.get("tracer")
        payload = {
            "order_id": state.get("order_id"),
            "artifact_type": state.get("artifact_type", ""),
        }
        if tracer:
            return tracer.run_step(step_name=step_name, payload=payload, fn=lambda: fn(state))
        return fn(state)

    return _inner


def _load_order_node(settings: Settings):
    repo = OpportunityRepository(settings)

    def _inner(state: FulfillmentAssemblyState) -> dict[str, Any]:
        warnings = list(state.get("warnings", []))
        requested_id = state.get("order_id")

        try:
            if requested_id:
                order = repo.get_order(requested_id)
            else:
                candidates = repo.list_orders(limit=1, statuses=["new", "in_progress"])
                order = candidates[0] if candidates else None
        except DatabaseUnavailableError as exc:
            warnings.append(f"Fulfillment assembly skipped: database unavailable ({exc}).")
            return {"warnings": warnings, "order": {}}

        if not order:
            warnings.append("No active order found. Create a paid order before running fulfillment.")
            return {"warnings": warnings, "order": {}}

        return {"order": order, "warnings": warnings}

    return _inner


def _route_after_load(state: FulfillmentAssemblyState) -> str:
    if state.get("order", {}).get("id"):
        return "parse_intake"
    return "prepare_review"


def _parse_intake_node(state: FulfillmentAssemblyState) -> dict[str, Any]:
    order = state.get("order", {})
    intake_payload = order.get("intake_payload") or {}
    if not isinstance(intake_payload, dict):
        intake_payload = {}

    priority_signals = intake_payload.get("priority_signals")
    if not isinstance(priority_signals, list):
        priority_signals = []

    constraints = intake_payload.get("constraints")
    if not isinstance(constraints, list):
        constraints = []

    intake_summary = {
        "primary_decision": intake_payload.get("primary_decision")
        or intake_payload.get("blocked_decision")
        or "Prioritize next-week decisions with clear owners",
        "desired_outcome": intake_payload.get("desired_outcome")
        or "Operator-ready recommendation packet with one executable asset",
        "urgency": intake_payload.get("urgency", "medium"),
        "priority_signals": priority_signals,
        "constraints": constraints,
        "notes": intake_payload.get("notes", ""),
    }
    return {"intake_summary": intake_summary}


def _plan_tasks_node(state: FulfillmentAssemblyState) -> dict[str, Any]:
    artifact_type = state.get("artifact_type", "weekly_market_hole_brief")
    task_graph = [
        {
            "task_id": "T1",
            "title": "Parse intake and define delivery scope",
            "owner": "agent",
            "expected_output": "Normalized intake summary",
        },
        {
            "task_id": "T2",
            "title": "Retrieve relevant offer/opportunity references",
            "owner": "agent",
            "expected_output": "Context bundle with prior examples",
        },
        {
            "task_id": "T3",
            "title": f"Draft first-pass artifact ({artifact_type})",
            "owner": "agent",
            "expected_output": "External-facing markdown draft",
        },
        {
            "task_id": "T4",
            "title": "Run operator quality gates",
            "owner": "agent",
            "expected_output": "Checklist-backed review packet",
        },
        {
            "task_id": "T5",
            "title": "Extract reusable learning assets",
            "owner": "agent",
            "expected_output": "Prompt update + template snippet + eval score",
        },
    ]
    return {"task_graph": task_graph}


def _retrieve_assets_node(settings: Settings):
    repo = OpportunityRepository(settings)

    def _inner(state: FulfillmentAssemblyState) -> dict[str, Any]:
        warnings = list(state.get("warnings", []))
        order = state.get("order", {})
        niche = order.get("opportunity_niche") or settings.default_niche

        try:
            recent_examples = repo.get_recent_deliverables_for_niche(niche=niche, limit=3)
        except DatabaseUnavailableError as exc:
            warnings.append(f"Retrieval fallback: unable to query previous deliverables ({exc}).")
            recent_examples = []

        template_hint = ""
        if state.get("artifact_type") == "weekly_market_hole_brief":
            template_path = Path(__file__).resolve().parents[1] / "delivery" / "templates" / "weekly_market_hole_brief.md"
            if template_path.exists():
                template_hint = template_path.read_text(encoding="utf-8")

        retrieved_assets = {
            "niche": niche,
            "offer_name": order.get("offer_name", ""),
            "offer_scope": order.get("offer_scope", ""),
            "offer_cta": order.get("offer_cta", ""),
            "template_hint": template_hint,
            "recent_examples": [
                {
                    "id": row.get("id"),
                    "artifact_type": row.get("artifact_type"),
                    "status": row.get("status"),
                }
                for row in recent_examples
            ],
        }

        return {"retrieved_assets": retrieved_assets, "warnings": warnings}

    return _inner


def _draft_delivery_node(settings: Settings):
    router = LiteLLMRouter(settings) if settings.model_route_delivery else None
    agent = DeliveryAgent(router=router)

    def _inner(state: FulfillmentAssemblyState) -> dict[str, Any]:
        artifact = agent.generate(
            order=state.get("order", {}),
            intake_summary=state.get("intake_summary", {}),
            task_graph=state.get("task_graph", []),
            retrieved_assets=state.get("retrieved_assets", {}),
            artifact_type=state.get("artifact_type", "weekly_market_hole_brief"),
        )
        return {"delivery_artifact": artifact}

    return _inner


def _evaluate_delivery_node(settings: Settings):
    router = LiteLLMRouter(settings) if settings.model_route_delivery else None
    evaluator = ModelEvaluator(router=router)

    def _inner(state: FulfillmentAssemblyState) -> dict[str, Any]:
        delivery_eval = evaluator.evaluate_delivery(
            order=state.get("order", {}),
            intake_summary=state.get("intake_summary", {}),
            delivery_artifact=state.get("delivery_artifact", {}),
        )
        return {"delivery_eval": delivery_eval}

    return _inner


def _persist_delivery_node(settings: Settings):
    repo = OpportunityRepository(settings)

    def _inner(state: FulfillmentAssemblyState) -> dict[str, Any]:
        warnings = list(state.get("warnings", []))

        if state.get("skip_persist", False):
            warnings.append("Fulfillment persistence skipped by request.")
            return {
                "warnings": warnings,
                "persisted_deliverable_id": None,
                "persisted_delivery_eval_result_id": None,
            }

        order = state.get("order", {})
        artifact = state.get("delivery_artifact", {})
        if not order.get("id") or not artifact.get("content_markdown"):
            warnings.append("Fulfillment persistence skipped: missing order or artifact content.")
            return {
                "warnings": warnings,
                "persisted_deliverable_id": None,
                "persisted_delivery_eval_result_id": None,
            }

        try:
            deliverable_id = repo.save_deliverable(
                order_id=int(order["id"]),
                artifact_type=artifact.get("artifact_type", "delivery_artifact"),
                content_markdown=artifact.get("content_markdown", ""),
                status="draft",
                order_status="in_review",
            )
            persisted_delivery_eval_result_id = None
            delivery_eval = state.get("delivery_eval", {})
            if delivery_eval:
                eval_saved = repo.save_eval_result(
                    workflow_name="fulfillment_assembly_workflow",
                    prompt_version_id=None,
                    score=float(delivery_eval.get("score", 0.0)),
                    notes=str(delivery_eval.get("notes", "")),
                    metadata={
                        "order_id": order.get("id"),
                        "deliverable_id": deliverable_id,
                        "artifact_type": artifact.get("artifact_type"),
                        "eval_source": delivery_eval.get("source", "unknown"),
                        "eval_gates": delivery_eval.get("gates", {}),
                    },
                )
                persisted_delivery_eval_result_id = eval_saved["eval_result_id"]
            return {
                "warnings": warnings,
                "persisted_deliverable_id": deliverable_id,
                "persisted_delivery_eval_result_id": persisted_delivery_eval_result_id,
            }
        except DatabaseUnavailableError as exc:
            warnings.append(f"Fulfillment persistence skipped: {exc}")
            return {
                "warnings": warnings,
                "persisted_deliverable_id": None,
                "persisted_delivery_eval_result_id": None,
            }

    return _inner


def _learn_node(settings: Settings):
    repo = OpportunityRepository(settings)
    router = LiteLLMRouter(settings) if settings.model_route_learning else None
    learning_agent = LearningAgent(router=router)

    def _inner(state: FulfillmentAssemblyState) -> dict[str, Any]:
        warnings = list(state.get("warnings", []))
        order = state.get("order", {})
        artifact = state.get("delivery_artifact", {})

        if not order or not artifact:
            return {
                "warnings": warnings,
                "learning_asset": {},
                "persisted_prompt_version_id": None,
                "persisted_eval_result_id": None,
            }

        learning = learning_agent.extract(
            order=order,
            delivery_artifact=artifact,
            intake_summary=state.get("intake_summary", {}),
            prompt_key=settings.learning_prompt_key,
            deliverable_id=state.get("persisted_deliverable_id"),
        )
        delivery_eval = state.get("delivery_eval", {})
        if delivery_eval:
            learning["eval_score"] = float(delivery_eval.get("score", learning.get("eval_score", 0)))
            learning["eval_notes"] = (
                f"{learning.get('eval_notes', '')} | delivery_eval_source={delivery_eval.get('source', 'unknown')} "
                f"delivery_eval_notes={delivery_eval.get('notes', '')}"
            ).strip()

        if state.get("skip_persist", False):
            warnings.append("Learning persistence skipped by request.")
            return {
                "warnings": warnings,
                "learning_asset": learning,
                "persisted_prompt_version_id": None,
                "persisted_eval_result_id": None,
            }

        try:
            saved = repo.save_learning_outputs(
                workflow_name="fulfillment_assembly_workflow",
                prompt_key=learning["prompt_key"],
                version=learning["prompt_version"],
                body=learning["prompt_body"],
                eval_score=float(learning["eval_score"]),
                eval_notes=learning["eval_notes"],
                metadata={
                    "order_id": learning.get("order_id"),
                    "deliverable_id": learning.get("deliverable_id"),
                    "template_title": learning.get("reusable_template_title"),
                    "checklist": learning.get("extracted_checklist", []),
                },
            )
            return {
                "warnings": warnings,
                "learning_asset": learning,
                "persisted_prompt_version_id": saved["prompt_version_id"],
                "persisted_eval_result_id": saved["eval_result_id"],
            }
        except DatabaseUnavailableError as exc:
            warnings.append(f"Learning persistence skipped: {exc}")
            return {
                "warnings": warnings,
                "learning_asset": learning,
                "persisted_prompt_version_id": None,
                "persisted_eval_result_id": None,
            }

    return _inner


def _prepare_review_node(state: FulfillmentAssemblyState) -> dict[str, Any]:
    order = state.get("order", {})
    artifact = state.get("delivery_artifact", {})
    learning = state.get("learning_asset", {})

    if not order:
        return {
            "review_packet": {
                "approval_required": True,
                "checkpoint": "new paid order intake",
                "note": "No order available. Create one order and rerun fulfillment assembly.",
            }
        }

    return {
        "review_packet": {
            "approval_required": True,
            "checkpoint": "deliver external-facing report",
            "order": {
                "id": order.get("id"),
                "client_name": order.get("client_name"),
                "status": order.get("status"),
            },
            "delivery_summary": {
                "artifact_type": artifact.get("artifact_type"),
                "title": artifact.get("title"),
                "confidence": artifact.get("confidence"),
                "checklist_items": len(artifact.get("checklist", [])),
                "eval_score": state.get("delivery_eval", {}).get("score"),
                "eval_source": state.get("delivery_eval", {}).get("source"),
            },
            "learning_summary": {
                "prompt_key": learning.get("prompt_key"),
                "prompt_version": learning.get("prompt_version"),
                "eval_score": learning.get("eval_score"),
            },
        }
    }
