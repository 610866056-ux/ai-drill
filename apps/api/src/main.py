from fastapi import FastAPI

from packages.config.settings import get_settings
from packages.health.checks import check_postgres, check_qdrant

settings = get_settings()

app = FastAPI(title="AI Drill API", version="0.2.0")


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