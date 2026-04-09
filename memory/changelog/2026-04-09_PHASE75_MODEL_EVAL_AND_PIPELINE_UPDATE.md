# 2026-04-09 Phase 7.5 Update: Model Evaluator + Pipeline Runner

## Scope
- Added a model-backed evaluator module for offer and delivery outputs.
- Persisted evaluator scores into `eval_results` for better improvement-loop signal quality.
- Added one-command end-to-end pipeline runner with automatic ID chaining.
- Fixed PostgreSQL JSONB adapter errors by explicit `Jsonb(...)` wrapping in repository writes.
- Added router provider-prefix normalization for OpenAI-compatible API bases.

## Added
- `packages/evals/model_evaluator.py`
- `packages/evals/__init__.py`
- `tests/test_model_evaluator.py`
- `tests/test_llm_router.py`
- `pipeline/run_mvp_pipeline.py`
- `pipeline/README.md`

## Updated
- `packages/graph/offer_forge.py`
- `packages/graph/fulfillment_assembly.py`
- `packages/db/repository.py`
- `packages/llm/router.py`
- `apps/worker/src/operator_cli.py`
- `README.md`
- `Makefile`
- memory context docs

## Validation
- Test command: `.venv/bin/python -m unittest discover -s tests -v`
- Result: 54 tests passed
