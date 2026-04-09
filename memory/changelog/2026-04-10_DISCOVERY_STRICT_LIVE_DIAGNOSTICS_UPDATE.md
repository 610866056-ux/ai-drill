# 2026-04-10 Discovery Strict-Live + Diagnostics Update

## Summary
Discovery was hardened to make live data collection debuggable and controllable:
- Added strict-live mode to disable fixture fallback when live signals are required.
- Added adapter-level diagnostics to `scout_report` so failures are visible without deep logs.
- Added runtime CLI/pipeline switches to toggle strict-live behavior per run.

## Changes
- `packages/config/settings.py`
  - Added `scout_strict_live_mode` from env `SCOUT_STRICT_LIVE_MODE`.

- `packages/agents/scout.py`
  - Added `strict_live_mode` behavior.
  - Added `last_collection_report` with:
    - `collection_mode`
    - `adapter_diagnostics` (`adapter`, `source_type`, `status`, `item_count`, `error`)
    - `adapter_success_count`, `adapter_failure_count`, `adapter_empty_count`
  - Added strict behavior path: `live_strict_no_data` (no fixture fallback).

- `packages/graph/hole_discovery.py`
  - Added workflow-level override arg `strict_live_mode`.
  - Included diagnostics and counters in `scout_report`.
  - Added warnings for fallback usage and strict-live no-data runs.

- `apps/worker/src/operator_cli.py`
  - `run-discovery` now supports `--strict-live` and `--allow-fallback`.

- `pipeline/run_mvp_pipeline.py`
  - Added `--strict-live` and `--allow-fallback` to pass through discovery mode.

- `.env.example`
  - Added `SCOUT_STRICT_LIVE_MODE=false`.

- `README.md`, `pipeline/README.md`
  - Added strict-live usage and related env references.

## Test coverage
- `tests/test_scout_adapters.py`
  - Added strict-live no-fallback test.
  - Added adapter-error diagnostics test.
  - Added report counter assertions.

- `tests/test_hole_discovery_workflow.py`
  - Added strict-live workflow test with adapters disabled.

## Verification
- Full unit suite passed: `57 passed`.
- Manual discovery run now reports adapter-level timeout/error details in `scout_report`.
