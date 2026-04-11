from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from packages.config.settings import get_settings
from packages.db.repository import DatabaseUnavailableError, OpportunityRepository
from packages.graph.fulfillment_assembly import run_fulfillment_assembly_workflow
from packages.graph.hole_discovery import run_hole_discovery_workflow
from packages.graph.improvement_loop import run_improvement_loop_workflow
from packages.graph.offer_forge import run_offer_forge_workflow
from packages.health.checks import check_postgres, check_qdrant
from packages.ops.dashboard import build_dashboard_snapshot
from packages.ops.notifications import notify_event
from packages.ops.weekly_pack import build_weekly_sellable_pack

settings = get_settings()
repo = OpportunityRepository(settings)

app = FastAPI(title="AI Drill API", version="0.7.0")
STATIC_DIR = Path(__file__).resolve().parent / "static"
OPERATOR_CONSOLE_HTML = STATIC_DIR / "operator-console.html"


class HoleDiscoveryRequest(BaseModel):
    niche: str | None = Field(default=None)
    max_signals: int | None = Field(default=None, ge=1, le=500)
    skip_persist: bool = Field(default=False)
    seed_signals: list[dict] | None = Field(default=None)


class OfferForgeRequest(BaseModel):
    opportunity_id: int | None = Field(default=None, ge=1)
    channel: str | None = Field(default=None)
    skip_persist: bool = Field(default=False)


class FulfillmentAssemblyRequest(BaseModel):
    order_id: int | None = Field(default=None, ge=1)
    artifact_type: str | None = Field(default=None)
    skip_persist: bool = Field(default=False)


class ImprovementLoopRequest(BaseModel):
    window_days: int | None = Field(default=None, ge=1, le=90)
    skip_persist: bool = Field(default=False)
    auto_rollback: bool | None = Field(default=None)


class PromptRollbackRequest(BaseModel):
    prompt_key: str = Field(min_length=1)
    to_prompt_version_id: int | None = Field(default=None, ge=1)
    reason: str = Field(default="manual rollback from API")


class OpsNotificationTestRequest(BaseModel):
    event_type: str = Field(default="ops.manual_test")
    message: str = Field(default="Manual test notification from AI Drill")


class CreateOrderRequest(BaseModel):
    offer_id: int = Field(ge=1)
    client_name: str = Field(min_length=1)
    status: str = Field(default="new")
    intake_payload: dict = Field(
        default_factory=lambda: {
            "primary_decision": "Prioritize weekly execution actions",
            "desired_outcome": "Receive an operator-ready action report",
            "urgency": "medium",
            "priority_signals": [],
            "constraints": [],
            "notes": "",
        }
    )


class StatusUpdateRequest(BaseModel):
    status: str = Field(min_length=1)


@app.get("/")
def root():
    return {
        "name": settings.app_name,
        "status": "ok",
        "message": "AI Drill backend is running",
        "env": settings.app_env,
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/console")
def operator_console():
    if not OPERATOR_CONSOLE_HTML.exists():
        raise HTTPException(status_code=404, detail="Operator console is not available")
    return FileResponse(OPERATOR_CONSOLE_HTML)


@app.get("/health/deps")
def health_deps():
    postgres_status = check_postgres(
        host=settings.postgres_host,
        port=settings.postgres_port,
        db=settings.postgres_db,
        user=settings.postgres_user,
        password=settings.postgres_password,
    )

    qdrant_status = check_qdrant(
        url=settings.qdrant_url,
        api_key=settings.qdrant_api_key,
    )

    overall_ok = postgres_status["ok"] and qdrant_status["ok"]

    return {
        "status": "healthy" if overall_ok else "degraded",
        "postgres": postgres_status,
        "qdrant": qdrant_status,
    }


@app.post("/workflows/hole-discovery/run")
def run_hole_discovery(payload: HoleDiscoveryRequest):
    return run_hole_discovery_workflow(
        settings=settings,
        niche=payload.niche,
        max_signals=payload.max_signals,
        seed_signals=payload.seed_signals,
        skip_persist=payload.skip_persist,
    )


@app.post("/workflows/offer-forge/run")
def run_offer_forge(payload: OfferForgeRequest):
    return run_offer_forge_workflow(
        settings=settings,
        opportunity_id=payload.opportunity_id,
        channel=payload.channel,
        skip_persist=payload.skip_persist,
    )


@app.post("/workflows/fulfillment-assembly/run")
def run_fulfillment_assembly(payload: FulfillmentAssemblyRequest):
    return run_fulfillment_assembly_workflow(
        settings=settings,
        order_id=payload.order_id,
        artifact_type=payload.artifact_type,
        skip_persist=payload.skip_persist,
    )


@app.post("/workflows/improvement-loop/run")
def run_improvement_loop(payload: ImprovementLoopRequest):
    return run_improvement_loop_workflow(
        settings=settings,
        window_days=payload.window_days,
        skip_persist=payload.skip_persist,
        auto_rollback=payload.auto_rollback,
    )


@app.post("/workflows/improvement-loop/rollback")
def rollback_prompt_promotion(payload: PromptRollbackRequest):
    try:
        restored = repo.rollback_prompt_promotion(
            prompt_key=payload.prompt_key,
            to_prompt_version_id=payload.to_prompt_version_id,
            reason=payload.reason,
        )
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc

    if not restored:
        raise HTTPException(status_code=404, detail="Rollback target not found")

    return {"item": restored}


@app.get("/improvement/promotion-events")
def list_prompt_promotion_events(prompt_key: str | None = None, limit: int = 20):
    resolved_limit = max(1, min(limit, 200))
    try:
        events = repo.list_prompt_promotion_events(prompt_key=prompt_key, limit=resolved_limit)
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
    return {"items": events}


@app.get("/opportunities/review")
def list_pending_opportunities(limit: int = 20):
    try:
        items = repo.list_pending_opportunities(limit=limit)
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
    return {"items": items}


@app.get("/opportunities/approved")
def list_approved_opportunities(limit: int = 20):
    try:
        items = repo.list_approved_opportunities(limit=limit)
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
    return {"items": items}


@app.post("/opportunities/{opportunity_id}/approve")
def approve_opportunity(opportunity_id: int):
    try:
        updated = repo.approve_opportunity(opportunity_id)
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc

    if not updated:
        raise HTTPException(status_code=404, detail="Opportunity not found")

    return {"item": updated}


@app.get("/offers")
def list_offers(limit: int = 20):
    try:
        items = repo.list_offers(limit=limit)
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
    return {"items": items}


@app.get("/orders")
def list_orders(limit: int = 20):
    try:
        items = repo.list_orders(limit=limit)
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
    return {"items": items}


@app.get("/leads")
def list_leads(limit: int = 20):
    try:
        items = repo.list_leads(limit=limit)
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
    return {"items": items}


@app.get("/signals/recent")
def list_recent_signals(limit: int = 30, niche: str | None = None):
    try:
        items = repo.list_signal_items(limit=limit, niche=niche)
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
    return {"items": items}


@app.post("/orders/create")
def create_order(payload: CreateOrderRequest):
    try:
        item = repo.create_order(
            offer_id=payload.offer_id,
            client_name=payload.client_name,
            intake_payload=payload.intake_payload,
            status=payload.status,
        )
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
    return {"item": item}


@app.post("/leads/{lead_id}/status")
def update_lead_status(lead_id: int, payload: StatusUpdateRequest):
    try:
        updated = repo.update_lead_status(lead_id=lead_id, status=payload.status)
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Lead not found")
    return {"item": updated}


@app.post("/campaigns/{campaign_id}/status")
def update_campaign_status(campaign_id: int, payload: StatusUpdateRequest):
    try:
        updated = repo.update_campaign_status(campaign_id=campaign_id, status=payload.status)
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return {"item": updated}


@app.post("/orders/{order_id}/status")
def update_order_status(order_id: int, payload: StatusUpdateRequest):
    try:
        updated = repo.update_order_status(order_id=order_id, status=payload.status)
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Order not found")
    return {"item": updated}


@app.get("/dashboard/overview")
def dashboard_overview(window_days: int | None = None):
    resolved_window_days = window_days or settings.dashboard_default_window_days
    resolved_window_days = max(1, min(resolved_window_days, 90))

    try:
        snapshot = build_dashboard_snapshot(repository=repo, window_days=resolved_window_days)
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc

    return snapshot


@app.post("/ops/notify/test")
def ops_notify_test(payload: OpsNotificationTestRequest):
    result = notify_event(
        settings=settings,
        event_type=payload.event_type,
        payload={"message": payload.message},
    )
    return {"notification": result}


@app.get("/reports/weekly-sellable-pack")
def weekly_sellable_pack(
    window_days: int | None = None,
    niche: str | None = None,
    top_n: int = 3,
):
    resolved_window_days = max(1, min(window_days or settings.dashboard_default_window_days, 90))
    resolved_top_n = max(1, min(top_n, 5))
    try:
        report = build_weekly_sellable_pack(
            repository=repo,
            window_days=resolved_window_days,
            niche=niche,
            top_n=resolved_top_n,
        )
    except DatabaseUnavailableError as exc:
        raise HTTPException(status_code=503, detail=f"Database unavailable: {exc}") from exc
    return report
