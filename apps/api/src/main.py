from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from packages.config.settings import get_settings
from packages.db.repository import DatabaseUnavailableError, OpportunityRepository
from packages.graph.fulfillment_assembly import run_fulfillment_assembly_workflow
from packages.graph.hole_discovery import run_hole_discovery_workflow
from packages.graph.offer_forge import run_offer_forge_workflow
from packages.health.checks import check_postgres, check_qdrant

settings = get_settings()
repo = OpportunityRepository(settings)

app = FastAPI(title="AI Drill API", version="0.3.0")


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
    result = run_hole_discovery_workflow(
        settings=settings,
        niche=payload.niche,
        max_signals=payload.max_signals,
        seed_signals=payload.seed_signals,
        skip_persist=payload.skip_persist,
    )
    return result


@app.post("/workflows/offer-forge/run")
def run_offer_forge(payload: OfferForgeRequest):
    result = run_offer_forge_workflow(
        settings=settings,
        opportunity_id=payload.opportunity_id,
        channel=payload.channel,
        skip_persist=payload.skip_persist,
    )
    return result


@app.post("/workflows/fulfillment-assembly/run")
def run_fulfillment_assembly(payload: FulfillmentAssemblyRequest):
    result = run_fulfillment_assembly_workflow(
        settings=settings,
        order_id=payload.order_id,
        artifact_type=payload.artifact_type,
        skip_persist=payload.skip_persist,
    )
    return result


@app.get("/opportunities/review")
def list_pending_opportunities(limit: int = 20):
    try:
        items = repo.list_pending_opportunities(limit=limit)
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
