# AI Drill Operator 5-Minute Runbook

## Goal
Run one full MVP cycle safely in a few minutes and confirm output quality with minimal manual overhead.

## Daily Flow (Recommended)
1. Activate environment and dependencies.
2. Probe scout connectivity.
3. Run end-to-end pipeline.
4. Inspect outputs and KPI snapshot.
5. Trigger improvement loop if needed.

## Step 0: Environment Up
```bash
cd /home/lixiang/code/ai-drill
source .venv/bin/activate
docker compose -f infra/compose/docker-compose.yml up -d
python -m apps.worker.src.operator_cli init-db
```

## Step 1: Quick Health
```bash
python -m apps.worker.src.operator_cli probe-scout --strict-live --max-signals 30
```

Read these fields first:
- `collection_mode`
- `adapter_success_count`
- `adapter_failure_count`
- `adapter_diagnostics[*].status`
- `recommendations`

Interpretation:
- `collection_mode=live`: live sources are working.
- `collection_mode=live_strict_no_data`: strict mode is on and no live data arrived.
- `collection_mode=fixture_fallback`: live sources failed/empty and fallback sample data was used.

## Step 2: Run One Full Cycle
```bash
python pipeline/run_mvp_pipeline.py --client-name "Demo Client" --auto-rollback
```

Optional strict mode:
```bash
python pipeline/run_mvp_pipeline.py --client-name "Demo Client" --strict-live --auto-rollback
```

## Step 3: Validate Result Quality
Check pipeline output JSON:
- `pipeline_ids` (ID chain integrity)
- `stage_summaries.discovery.collection_mode`
- `stage_summaries.offer_forge.offer_eval_source`
- `stage_summaries.fulfillment.delivery_eval_source`
- `warnings.*`

Expected for model-enabled runs:
- `offer_eval_source` is `model`
- `delivery_eval_source` is `model`

## Step 4: Operator Review Surface
```bash
python -m apps.worker.src.operator_cli review --limit 5
python -m apps.worker.src.operator_cli approved --limit 5
python -m apps.worker.src.operator_cli orders --limit 5
python -m apps.worker.src.operator_cli dashboard --window-days 7
```

## Step 5: Improvement Pass
```bash
python -m apps.worker.src.operator_cli run-improvement --window-days 14 --auto-rollback
python -m apps.worker.src.operator_cli promotion-events --limit 20
```

## Common Failure Playbook
1. All scout adapters timeout
- Symptom: `adapter_failure_count == adapter_count`, all `status=timeout`.
- Action:
```bash
python -m apps.worker.src.operator_cli probe-scout --strict-live --max-signals 30
```
Raise timeout/retry env values:
```env
SCOUT_HTTP_TIMEOUT_SECONDS=4.0
SCOUT_ADAPTER_RETRIES=2
SCOUT_RETRY_BACKOFF_SECONDS=0.8
```

2. Database unavailable
- Symptom: `connection refused` for `127.0.0.1:5432`.
- Action:
```bash
docker compose -f infra/compose/docker-compose.yml up -d
docker compose -f infra/compose/docker-compose.yml ps
```

3. Wrong IDs between steps
- Symptom: offer/order/fulfillment mismatch from manual IDs.
- Action: prefer pipeline runner over manual step commands.

4. Model routing not active
- Symptom: eval source becomes `heuristic`.
- Action: verify env:
```bash
python - <<'PY'
from packages.config.settings import get_settings
s=get_settings()
print(s.enable_model_routing, bool(s.openai_api_key), s.litellm_model, bool(s.litellm_api_base))
PY
```

## Minimal Manual Command Chain (If Not Using Pipeline Script)
```bash
python -m apps.worker.src.operator_cli run-discovery
python -m apps.worker.src.operator_cli review --limit 5
python -m apps.worker.src.operator_cli approve --id <opportunity_id>
python -m apps.worker.src.operator_cli run-offer-forge --opportunity-id <opportunity_id>
python -m apps.worker.src.operator_cli create-order --offer-id <offer_id> --client-name "Demo Client"
python -m apps.worker.src.operator_cli run-fulfillment --order-id <order_id>
python -m apps.worker.src.operator_cli run-improvement --window-days 14 --auto-rollback
```

Always use IDs returned from the same run.
