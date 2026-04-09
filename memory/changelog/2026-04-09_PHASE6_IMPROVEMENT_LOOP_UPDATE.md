# 2026-04-09 Phase 6 Update: Improvement Loop + Guardrails + Rollback + Model Router

## Scope
Implemented Blueprint Phase 6:
- improvement loop workflow
- prompt promotion policy and persistence actions
- promotion guardrails (score lift + sample coverage)
- promotion event logging and manual rollback controls
- LiteLLM router abstraction for optional model summary
- API/CLI entrypoints and tests

## Added
- `packages/llm/__init__.py`
- `packages/llm/router.py`
- `packages/improvement/__init__.py`
- `packages/improvement/prompt_promotion.py`
- `packages/graph/improvement_loop.py`
- `tests/test_improvement_loop.py`
- `n8n/workflows/improvement_loop_weekly_batch.json`
- `memory/workflows/WORKFLOW_IMPROVEMENT_LOOP_PHASE6.md`
- `memory/decisions/ADR-0005-PHASE6-IMPROVEMENT-LOOP.md`

## Updated
- `packages/config/settings.py`
- `packages/db/repository.py`
- `packages/graph/__init__.py`
- `apps/api/src/main.py`
- `apps/worker/src/operator_cli.py`
- `tests/test_api_main.py`
- `.env.example`
- `Makefile`
- `README.md`
- memory master/system docs

## Runtime behavior changes
- New API endpoint: `POST /workflows/improvement-loop/run`
- New API endpoint: `POST /workflows/improvement-loop/rollback`
- New API endpoint: `GET /improvement/promotion-events`
- New CLI command: `run-improvement`
- New CLI command: `rollback-prompt`
- New CLI command: `promotion-events`
- New env toggles/thresholds for model routing and promotion policy

## Validation
- Test command: `.venv/bin/python -m unittest discover -s tests -v`
- Result: 45 tests passed

## Notes
- Model routing is optional and disabled by default.
- Improvement loop supports dry-run mode via `skip_persist`.
