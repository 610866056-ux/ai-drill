# Changelog: 2026-04-09 Phase 2.5 Scout Adapter Upgrade

## Summary
Upgraded Scout from static fixtures to a real-source adapter architecture with robust fallback behavior.

## Added
- `packages/ingestion/scout_adapters.py`
- `packages/ingestion/__init__.py`
- `tests/test_scout_adapters.py`

## Updated
- `packages/agents/scout.py`
- `packages/agents/hole_discovery.py`
- `packages/graph/hole_discovery.py`
- `packages/config/settings.py`
- `.env.example`
- `README.md`

## Behavior change
- Scout collection order:
1. use seed signals when provided
2. otherwise try live adapters (RSS + Reddit + HN API)
3. if live sources fail/empty, fall back to fixture library
- `scout_report.collection_mode` added for runtime clarity.

## Reliability controls
- adapter-level timeout
- hard timeout guard in Scout to avoid long blocking network calls
- configurable adapter toggles and source lists via env vars

## Validation
- Test suite passed (`23 tests`).
- CLI workflow run verified.
