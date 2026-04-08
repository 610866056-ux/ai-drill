# Changelog: 2026-04-09 Phase 3 Offer Forge

## Summary
Implemented Blueprint Phase 3 by adding Offer Architect and Outreach generation, then wiring them into a new Offer Forge workflow.

## Added
- `packages/agents/offer_architect.py`
- `packages/agents/outreach.py`
- `packages/graph/offer_forge.py`
- `tests/test_offer_forge.py`
- memory docs:
- `memory/decisions/ADR-0002-PHASE3-OFFER-FORGE.md`
- `memory/workflows/WORKFLOW_OFFER_FORGE_PHASE3.md`

## Updated
- `packages/agents/models.py`
- `packages/agents/__init__.py`
- `packages/db/repository.py`
- `apps/api/src/main.py`
- `apps/worker/src/operator_cli.py`
- `packages/config/settings.py`
- `.env.example`
- `Makefile`
- `README.md`

## Runtime behavior
- New workflow route: `POST /workflows/offer-forge/run`
- CLI commands:
- `approved`
- `run-offer-forge`
- Offer Forge can run in dry mode (`--skip-persist`) or persist offers/campaigns.

## Validation
- Unit test suite passed (`28 tests`).
- CLI `run-offer-forge --skip-persist` verified.
