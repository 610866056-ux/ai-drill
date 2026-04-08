from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from packages.config.settings import get_settings
from packages.db.repository import DatabaseUnavailableError, OpportunityRepository
from packages.health.checks import check_postgres, check_qdrant
from packages.graph.hole_discovery import run_hole_discovery_workflow

settings = get_settings()
repo = OpportunityRepository(settings)

app = FastAPI(title="AI Drill API", version="0.2.0")


class HoleDiscoveryRequest(BaseModel):
    niche: str | None = Field(default=None)
    max_signals: int | None = Field(default=None, ge=1, le=500)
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
