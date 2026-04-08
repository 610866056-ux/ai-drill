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

## Phase 2 implemented
- `Scout Agent`: typed signal collection with source-tag extraction
- `Synthesizer Agent`: pain clustering with decision-bottleneck summaries
- `Opportunity Judge Agent`: weighted scoring with rationale output
- Workflow now emits `scout_report`, `synthesizer_report`, `judge_report` for operator visibility

## Phase 2.5 implemented
- Scout upgraded to real-source adapter architecture:
- RSS adapter
- Reddit forum adapter
- Hacker News API adapter
- Live-source collection is configurable by env vars, and gracefully falls back to fixture signals when sources fail.
- `scout_report.collection_mode` shows whether a run used `live`, `seed`, or `fixture_fallback`.

## Phase 3 implemented
- `Offer Architect Agent`: generates ICP, use-case, pricing ladder, landing page copy, diagnostic form, fulfillment checklist.
- `Outreach Agent`: generates channel-specific outreach messages and follow-up cadence.
- `Offer Forge` workflow: loads approved opportunity, builds offer + outreach assets, and optionally persists to `offers` + `campaigns`.

## Phase 4 implemented
- `Delivery Agent`: generates first-pass external-facing delivery artifacts from order intake + retrieved context.
- `Learning Agent`: extracts reusable template/checklist, proposes prompt update payload, and emits eval score.
- `Fulfillment Assembly` workflow: `load_order -> parse_intake -> plan_tasks -> retrieve_assets -> draft_delivery -> persist_delivery -> learn -> prepare_review`.
- Optional persistence writes to `deliverables`, `prompt_versions`, and `eval_results`.

## Architecture map
- `apps/api/src/main.py`: API entrypoint and workflow endpoints
- `apps/worker/src/operator_cli.py`: operator CLI for run/review/approve/order/fulfillment
- `packages/graph/hole_discovery.py`: LangGraph workflow
- `packages/graph/offer_forge.py`: Offer Forge workflow
- `packages/graph/fulfillment_assembly.py`: Fulfillment Assembly workflow
- `packages/agents/scout.py`: Scout Agent
- `packages/agents/synthesizer.py`: Synthesizer Agent
- `packages/agents/opportunity_judge.py`: Opportunity Judge Agent
- `packages/agents/offer_architect.py`: Offer Architect Agent
- `packages/agents/outreach.py`: Outreach Agent
- `packages/agents/delivery_agent.py`: Delivery Agent
- `packages/agents/learning_agent.py`: Learning Agent
- `packages/agents/hole_discovery.py`: compatibility wrapper layer
- `packages/ingestion/scout_adapters.py`: RSS/forum/API adapters
- `packages/db/repository.py`: persistence + review/offer/fulfillment queries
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

Run workflow with live sources disabled (fixture mode):
```bash
SCOUT_USE_LIVE_SOURCES=false python -m apps.worker.src.operator_cli run-discovery --skip-persist
```

Run workflow with your own seed signals:
```bash
python -m apps.worker.src.operator_cli run-discovery --seed-file ./path/to/signals.json --skip-persist
```

Review queue:
```bash
python -m apps.worker.src.operator_cli review --limit 10
python -m apps.worker.src.operator_cli approve --id 1
python -m apps.worker.src.operator_cli approved --limit 10
```

Run Offer Forge from CLI:
```bash
python -m apps.worker.src.operator_cli run-offer-forge --opportunity-id 1 --skip-persist
```

Create and run fulfillment order flow:
```bash
python -m apps.worker.src.operator_cli create-order --offer-id 1 --client-name "Demo Client"
python -m apps.worker.src.operator_cli orders --limit 10
python -m apps.worker.src.operator_cli run-fulfillment --order-id 1 --skip-persist
```

## API endpoints
- `GET /health`
- `GET /health/deps`
- `POST /workflows/hole-discovery/run`
- `POST /workflows/offer-forge/run`
- `POST /workflows/fulfillment-assembly/run`
- `GET /opportunities/review?limit=20`
- `POST /opportunities/{opportunity_id}/approve`

## n8n import
Import `n8n/workflows/hole_discovery_scheduled_ingestion.json` in n8n and set API URL if needed.

## Environment variables
Copy `.env.example` to `.env` and fill:
- Postgres + Qdrant connection variables
- `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` for tracing
- Judge scoring weights:
- `JUDGE_WEIGHT_FREQUENCY`
- `JUDGE_WEIGHT_URGENCY`
- `JUDGE_WEIGHT_WILLINGNESS_TO_PAY`
- `JUDGE_WEIGHT_DELIVERY_SIMPLICITY`
- `JUDGE_WEIGHT_REPEATABILITY`
- Scout live source controls:
- `SCOUT_USE_LIVE_SOURCES`
- `SCOUT_HTTP_TIMEOUT_SECONDS`
- `SCOUT_ENABLE_RSS_ADAPTER`
- `SCOUT_ENABLE_REDDIT_ADAPTER`
- `SCOUT_ENABLE_HN_API_ADAPTER`
- `SCOUT_REDDIT_SUBREDDITS`
- `SCOUT_RSS_URLS`
- Offer Forge controls:
- `OFFER_FORGE_DEFAULT_CHANNEL`
- Fulfillment controls:
- `FULFILLMENT_DEFAULT_ARTIFACT_TYPE`
- `LEARNING_PROMPT_KEY`
