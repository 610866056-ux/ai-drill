# AI Drill

AI Drill is a one-person, low-ops, agent-powered micro-intelligence system.

## MVP implemented in this repo
- Backend skeleton with FastAPI
- Minimal PostgreSQL schema (`infra/sql/001_mvp_schema.sql`)
- One end-to-end LangGraph flow (hole discovery)
- Operator CLI review/approval commands
- Delivery template for weekly market-hole brief
- n8n scheduled ingestion workflow JSON
- Langfuse instrumentation hooks (auto-enabled when keys are set)

## Architecture map
- `apps/api/src/main.py`: API entrypoint and workflow endpoints
- `apps/worker/src/operator_cli.py`: operator CLI for run/review/approve
- `packages/graph/hole_discovery.py`: LangGraph workflow
- `packages/agents/hole_discovery.py`: scout/synthesizer/judge MVP logic
- `packages/db/repository.py`: persistence + review queries
- `packages/delivery/brief.py`: weekly brief artifact generator
- `packages/observability/langfuse_tracing.py`: trace/span wrappers
- `n8n/workflows/hole_discovery_scheduled_ingestion.json`: scheduled trigger flow

## Data model
Structured tables in `infra/sql/001_mvp_schema.sql`:
- `opportunities`
- `signal_sources`
- `signal_items`
- `clusters`
- `offers`
- `leads`
- `campaigns`
- `orders`
- `deliverables`
- `prompt_versions`
- `eval_results`

Vector collection plan (for Qdrant in later phase):
- `signal_chunks`
- `offer_examples`
- `delivery_templates`
- `client_context`

## Local run
```bash
cd ~/code/ai-drill
source .venv/bin/activate
pip install -r requirements.txt
```

Start dependencies:
```bash
docker compose -f infra/compose/docker-compose.yml up -d
```

Apply schema:
```bash
python -m apps.worker.src.operator_cli init-db
```

Run API:
```bash
uvicorn apps.api.src.main:app --reload
```

Run workflow from CLI:
```bash
python -m apps.worker.src.operator_cli run-discovery
```

Review queue:
```bash
python -m apps.worker.src.operator_cli review --limit 10
python -m apps.worker.src.operator_cli approve --id 1
```

## API endpoints
- `GET /health`
- `GET /health/deps`
- `POST /workflows/hole-discovery/run`
- `GET /opportunities/review?limit=20`
- `POST /opportunities/{opportunity_id}/approve`

## n8n import
Import `n8n/workflows/hole_discovery_scheduled_ingestion.json` in n8n and set API URL if needed.

## Environment variables
Copy `.env.example` to `.env` and fill:
- Postgres + Qdrant connection variables
- `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` for tracing
