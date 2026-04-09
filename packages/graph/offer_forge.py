from typing import Any, TypedDict

from packages.agents import OfferArchitectAgent, OutreachAgent
from packages.config.settings import Settings
from packages.db.repository import DatabaseUnavailableError, OpportunityRepository
from packages.llm.router import LiteLLMRouter
from packages.observability.langfuse_tracing import WorkflowTracer, build_workflow_tracer
from packages.ops.notifications import notify_event

try:
    from langgraph.graph import END, START, StateGraph
except ImportError:  # pragma: no cover
    END = "END"
    START = "START"
    StateGraph = None


class OfferForgeState(TypedDict, total=False):
    opportunity_id: int | None
    channel: str
    skip_persist: bool
    opportunity: dict[str, Any]
    offer_draft: dict[str, Any]
    outreach_asset: dict[str, Any]
    persisted_offer_id: int | None
    persisted_campaign_id: int | None
    review_packet: dict[str, Any]
    warnings: list[str]
    tracer: WorkflowTracer


def run_offer_forge_workflow(
    settings: Settings,
    opportunity_id: int | None = None,
    channel: str | None = None,
    skip_persist: bool = False,
) -> dict[str, Any]:
    if StateGraph is None:  # pragma: no cover
        raise RuntimeError("langgraph is not installed. Add it to your environment to run workflows.")

    resolved_channel = channel or settings.offer_forge_default_channel
    input_payload = {
        "opportunity_id": opportunity_id,
        "channel": resolved_channel,
        "skip_persist": skip_persist,
    }
    tracer = build_workflow_tracer(
        settings=settings,
        workflow_name="offer_forge_workflow",
        input_payload=input_payload,
    )

    graph = _build_graph(settings=settings)
    final_state = graph.invoke(
        {
            "opportunity_id": opportunity_id,
            "channel": resolved_channel,
            "skip_persist": skip_persist,
            "warnings": [],
            "tracer": tracer,
        }
    )
    warnings = list(final_state.get("warnings", []))
    notification = None
    if settings.ops_notify_offer_forge:
        notification = notify_event(
            settings=settings,
            event_type="offer_forge.completed",
            payload={
                "opportunity_id": final_state.get("opportunity", {}).get("id"),
                "offer_name": final_state.get("offer_draft", {}).get("offer_name"),
                "channel": final_state.get("outreach_asset", {}).get("channel"),
                "persisted_offer_id": final_state.get("persisted_offer_id"),
                "persisted_campaign_id": final_state.get("persisted_campaign_id"),
                "warnings": warnings,
            },
        )
        if not notification.get("sent", False):
            warnings.append(f"Ops notification not sent: {notification.get('reason', 'unknown')}")

    tracer.finish(
        {
            "opportunity_id": final_state.get("opportunity", {}).get("id"),
            "persisted_offer_id": final_state.get("persisted_offer_id"),
            "persisted_campaign_id": final_state.get("persisted_campaign_id"),
            "warnings": warnings,
            "notification": notification,
        }
    )
    return {
        "opportunity": final_state.get("opportunity", {}),
        "offer_draft": final_state.get("offer_draft", {}),
        "outreach_asset": final_state.get("outreach_asset", {}),
        "persisted_offer_id": final_state.get("persisted_offer_id"),
        "persisted_campaign_id": final_state.get("persisted_campaign_id"),
        "review_packet": final_state.get("review_packet", {}),
        "warnings": warnings,
        "notification": notification,
    }


def _build_graph(settings: Settings):
    builder = StateGraph(OfferForgeState)
    builder.add_node("load_opportunity", _wrap_traced("load_opportunity", _load_opportunity_node(settings)))
    builder.add_node("generate_offer", _wrap_traced("generate_offer", _generate_offer_node(settings)))
    builder.add_node("generate_outreach", _wrap_traced("generate_outreach", _generate_outreach_node(settings)))
    builder.add_node("persist_assets", _wrap_traced("persist_assets", _persist_assets_node(settings)))
    builder.add_node("prepare_review", _wrap_traced("prepare_review", _prepare_review_node))

    builder.add_edge(START, "load_opportunity")
    builder.add_conditional_edges(
        "load_opportunity",
        _route_after_load,
        {"generate_offer": "generate_offer", "prepare_review": "prepare_review"},
    )
    builder.add_edge("generate_offer", "generate_outreach")
    builder.add_edge("generate_outreach", "persist_assets")
    builder.add_edge("persist_assets", "prepare_review")
    builder.add_edge("prepare_review", END)
    return builder.compile()


def _wrap_traced(step_name: str, fn):
    def _inner(state: OfferForgeState) -> dict[str, Any]:
        tracer = state.get("tracer")
        payload = {"opportunity_id": state.get("opportunity_id"), "channel": state.get("channel", "")}
        if tracer:
            return tracer.run_step(step_name=step_name, payload=payload, fn=lambda: fn(state))
        return fn(state)

    return _inner


def _load_opportunity_node(settings: Settings):
    repo = OpportunityRepository(settings)

    def _inner(state: OfferForgeState) -> dict[str, Any]:
        warnings = list(state.get("warnings", []))
        requested_id = state.get("opportunity_id")

        try:
            if requested_id:
                opportunity = repo.get_approved_opportunity(requested_id)
            else:
                candidates = repo.list_approved_opportunities(limit=1)
                opportunity = candidates[0] if candidates else None
        except DatabaseUnavailableError as exc:
            warnings.append(f"Offer forge skipped: database unavailable ({exc}).")
            return {"warnings": warnings, "opportunity": {}}

        if not opportunity:
            warnings.append("No approved opportunity found. Approve one before running offer forge.")
            return {"warnings": warnings, "opportunity": {}}

        return {"opportunity": opportunity, "warnings": warnings}

    return _inner


def _route_after_load(state: OfferForgeState) -> str:
    if state.get("opportunity", {}).get("id"):
        return "generate_offer"
    return "prepare_review"


def _generate_offer_node(settings: Settings):
    router = LiteLLMRouter(settings) if settings.model_route_offer_architect else None
    architect = OfferArchitectAgent(router=router)

    def _inner(state: OfferForgeState) -> dict[str, Any]:
        opportunity = state.get("opportunity", {})
        niche = opportunity.get("niche", "general market intelligence")
        offer_draft = architect.generate(opportunity=opportunity, niche=niche)
        return {"offer_draft": offer_draft}

    return _inner


def _generate_outreach_node(settings: Settings):
    router = LiteLLMRouter(settings) if settings.model_route_outreach else None
    outreach_agent = OutreachAgent(router=router)

    def _inner(state: OfferForgeState) -> dict[str, Any]:
        channel = state.get("channel", "email")
        offer_draft = state.get("offer_draft", {})
        outreach = outreach_agent.generate(offer_draft=offer_draft, channel=channel)
        return {"outreach_asset": outreach}

    return _inner


def _persist_assets_node(settings: Settings):
    repo = OpportunityRepository(settings)

    def _inner(state: OfferForgeState) -> dict[str, Any]:
        warnings = list(state.get("warnings", []))
        if state.get("skip_persist", False):
            warnings.append("Offer forge persistence skipped by request.")
            return {"warnings": warnings, "persisted_offer_id": None, "persisted_campaign_id": None}

        opportunity = state.get("opportunity", {})
        if not opportunity.get("id"):
            warnings.append("Offer forge persistence skipped: missing approved opportunity.")
            return {"warnings": warnings, "persisted_offer_id": None, "persisted_campaign_id": None}

        try:
            saved = repo.save_offer_forge_assets(
                opportunity_id=int(opportunity["id"]),
                offer_draft=state.get("offer_draft", {}),
                outreach_asset=state.get("outreach_asset", {}),
            )
            return {
                "warnings": warnings,
                "persisted_offer_id": saved["offer_id"],
                "persisted_campaign_id": saved["campaign_id"],
            }
        except DatabaseUnavailableError as exc:
            warnings.append(f"Offer forge persistence skipped: {exc}")
            return {"warnings": warnings, "persisted_offer_id": None, "persisted_campaign_id": None}

    return _inner


def _prepare_review_node(state: OfferForgeState) -> dict[str, Any]:
    opportunity = state.get("opportunity", {})
    offer = state.get("offer_draft", {})
    outreach = state.get("outreach_asset", {})

    if not opportunity:
        review_packet = {
            "approval_required": True,
            "checkpoint": "publish opportunity to pipeline",
            "note": "No approved opportunity available for Offer Forge.",
        }
        return {"review_packet": review_packet}

    review_packet = {
        "approval_required": True,
        "checkpoint": "finalize pricing and send outbound at scale",
        "opportunity": {
            "id": opportunity.get("id"),
            "title": opportunity.get("title"),
            "score_total": opportunity.get("score_total"),
        },
        "offer_summary": {
            "offer_name": offer.get("offer_name"),
            "icp": offer.get("icp"),
            "narrow_use_case": offer.get("narrow_use_case"),
            "cta": offer.get("cta"),
        },
        "outreach_summary": {
            "channel": outreach.get("channel"),
            "message_count": len(outreach.get("messages", [])),
            "cadence": outreach.get("follow_up_cadence", []),
        },
    }
    return {"review_packet": review_packet}
