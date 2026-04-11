# AI Drill

AI Drill is a one-person, low-ops, agent-powered micro-intelligence system.

## Operator docs
- `docs/DEPLOYMENT_ARCHITECTURE.md`: runtime/deployment architecture and component topology
- `docs/OPERATOR_5MIN_RUNBOOK.md`: daily operator workflow and troubleshooting runbook

## Implemented phases
- Phase 2/2.5: signal discovery + real-source scout adapters (RSS/Reddit/HN)
- Phase 3: Offer Forge (Offer Architect + Outreach)
- Phase 4: Fulfillment Assembly (Delivery + Learning)
- Phase 5: ops dashboard + webhook notifications + n8n automation templates
- Phase 6: model-routed improvement loop + guarded prompt promotion + rollback support
- Phase 7: model-routed core generation (offer/outreach/delivery/learning) + auto-rollback guardrail policy
- Phase 7.5: model-backed quality evaluator for offer/delivery outputs with eval persistence

## Architecture map
- `apps/api/src/main.py`: API entrypoint and workflow endpoints
- `apps/worker/src/operator_cli.py`: operator CLI
- `packages/graph/hole_discovery.py`: Hole Discovery workflow
- `packages/graph/offer_forge.py`: Offer Forge workflow
- `packages/graph/fulfillment_assembly.py`: Fulfillment Assembly workflow
- `packages/graph/improvement_loop.py`: Improvement Loop workflow
- `packages/evals/model_evaluator.py`: model-backed quality evaluator (with heuristic fallback)
- `packages/llm/router.py`: LiteLLM model router wrapper
- `packages/improvement/prompt_promotion.py`: prompt promotion policy
- `packages/ops/dashboard.py`: KPI and conversion proxy snapshot
- `packages/ops/notifications.py`: webhook notification dispatcher
- `packages/db/repository.py`: persistence and reporting queries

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

## CLI commands
```bash
python -m apps.worker.src.operator_cli run-discovery
python -m apps.worker.src.operator_cli run-discovery --strict-live
python -m apps.worker.src.operator_cli probe-scout --strict-live --max-signals 30
python -m apps.worker.src.operator_cli review --limit 10
python -m apps.worker.src.operator_cli approve --id 1
python -m apps.worker.src.operator_cli approved --limit 10
python -m apps.worker.src.operator_cli run-offer-forge --opportunity-id 1
python -m apps.worker.src.operator_cli create-order --offer-id 1 --client-name "Demo Client"
python -m apps.worker.src.operator_cli run-fulfillment --order-id 1
python -m apps.worker.src.operator_cli dashboard --window-days 7
python -m apps.worker.src.operator_cli run-improvement --window-days 14 --skip-persist
python -m apps.worker.src.operator_cli run-improvement --window-days 14 --auto-rollback
python -m apps.worker.src.operator_cli promotion-events --limit 20
python -m apps.worker.src.operator_cli rollback-prompt --prompt-key delivery_agent.fulfillment_markdown
python -m apps.worker.src.operator_cli notify-test --message "hello from ai-drill"
```

## End-to-end pipeline
```bash
python pipeline/run_mvp_pipeline.py --client-name "Demo Client" --auto-rollback
```

See `pipeline/README.md` for ID chaining details.

## API endpoints
- `GET /health`
- `GET /health/deps`
- `POST /workflows/hole-discovery/run`
- `POST /workflows/offer-forge/run`
- `POST /workflows/fulfillment-assembly/run`
- `POST /workflows/improvement-loop/run`
- `POST /workflows/improvement-loop/rollback`
- `GET /improvement/promotion-events?prompt_key=delivery_agent.fulfillment_markdown&limit=20`
- `GET /opportunities/review?limit=20`
- `POST /opportunities/{opportunity_id}/approve`
- `GET /dashboard/overview?window_days=7`
- `POST /ops/notify/test`

## n8n import
Import JSON workflows in `n8n/workflows/`:
- `hole_discovery_scheduled_ingestion.json`
- `offer_forge_scheduled_run.json`
- `fulfillment_assembly_scheduled_run.json`
- `improvement_loop_weekly_batch.json`

## Key env vars
Copy `.env.example` to `.env` and configure:
- LLM routing: `OPENAI_API_KEY`, `LITELLM_MODEL`, `LITELLM_API_BASE`, `LITELLM_REQUEST_TIMEOUT_SECONDS`, `LITELLM_MAX_RETRIES`, `ENABLE_MODEL_ROUTING`
- Scout live mode: `SCOUT_USE_LIVE_SOURCES`, `SCOUT_STRICT_LIVE_MODE`, `SCOUT_HTTP_TIMEOUT_SECONDS`, `SCOUT_ADAPTER_RETRIES`, `SCOUT_RETRY_BACKOFF_SECONDS`, `SCOUT_RETRY_ON_EMPTY`, `SCOUT_RSS_URLS`, `SCOUT_REDDIT_SUBREDDITS`, `SCOUT_ENABLE_HN_API_ADAPTER`
- Agent routing toggles: `MODEL_ROUTE_OFFER_ARCHITECT`, `MODEL_ROUTE_OUTREACH`, `MODEL_ROUTE_DELIVERY`, `MODEL_ROUTE_LEARNING`
- Improvement policy: `IMPROVEMENT_WINDOW_DAYS`, `IMPROVEMENT_MIN_EVAL_SCORE`, `IMPROVEMENT_MIN_SAMPLES`, `IMPROVEMENT_MIN_SCORE_LIFT`, `IMPROVEMENT_MIN_SAMPLE_COVERAGE`, `IMPROVEMENT_MAX_PROMOTIONS_PER_RUN`, `IMPROVEMENT_AUTO_ROLLBACK_ENABLED`, `IMPROVEMENT_AUTO_ROLLBACK_MIN_SAMPLES`, `IMPROVEMENT_MAX_ALLOWED_SCORE_DROP`
- Ops notifications: `OPS_WEBHOOK_URL`, `OPS_NOTIFY_DISCOVERY`, `OPS_NOTIFY_OFFER_FORGE`, `OPS_NOTIFY_FULFILLMENT`, `OPS_NOTIFY_IMPROVEMENT`

## CI
- GitHub Actions workflow: `.github/workflows/ci.yml`
- Runs `python -m unittest discover -s tests -v` on push/PR
