# 2026-04-09 Phase 7 Update: Model-Routed Core Generation + Auto Rollback Guardrails

## Scope
- Added model-routed enhancement path to Offer Architect, Outreach, Delivery, and Learning agents.
- Added safe JSON parsing helper for model responses.
- Added auto rollback policy support in improvement loop with threshold-based regression checks.
- Added settings/env controls for per-agent routing and auto rollback policy.

## Added
- `packages/llm/json_utils.py`
- `memory/workflows/WORKFLOW_PHASE7_MODEL_ROUTED_GENERATION.md`
- `memory/decisions/ADR-0006-PHASE7-MODEL-ROUTED-GENERATION.md`

## Updated
- `packages/agents/offer_architect.py`
- `packages/agents/outreach.py`
- `packages/agents/delivery_agent.py`
- `packages/agents/learning_agent.py`
- `packages/graph/offer_forge.py`
- `packages/graph/fulfillment_assembly.py`
- `packages/graph/improvement_loop.py`
- `packages/db/repository.py`
- `packages/config/settings.py`
- `apps/api/src/main.py`
- `apps/worker/src/operator_cli.py`
- `.env.example`
- `README.md`
- `Makefile`
- memory master/system docs

## Validation
- Test command: `.venv/bin/python -m unittest discover -s tests -v`
- Result: 50 tests passed
