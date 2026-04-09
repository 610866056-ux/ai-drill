# 2026-04-10 Discovery Connectivity Tooling Update

## Summary
Added connectivity-focused tooling for Scout so live-source failures can be diagnosed quickly and recovered with retry controls.

## Changes
- `packages/config/settings.py`
  - Added:
    - `SCOUT_ADAPTER_RETRIES`
    - `SCOUT_RETRY_BACKOFF_SECONDS`
    - `SCOUT_RETRY_ON_EMPTY`
  - Included these in `scout_adapter_config`.

- `packages/agents/scout.py`
  - Added retry loop with progressive timeout per attempt.
  - Added adapter diagnostics fields:
    - `attempts`
    - `timeouts`
    - `errors`
  - Added report-level retry config echo for observability.

- `packages/graph/hole_discovery.py`
  - Included retry config details in `scout_report`.
  - Added warning when all enabled adapters fail in a run.

- `apps/worker/src/operator_cli.py`
  - Added `probe-scout` command for source diagnostics.
  - Added recommendations in probe output based on diagnostic patterns.

- `.env.example` / `README.md`
  - Added new scout retry env vars and probe command docs.

## Validation
- Updated unit tests for scout retry-recovery behavior.
- Test suite passed locally after changes.
- Manual `probe-scout --strict-live` run confirmed adapter attempts and timeout diagnostics are visible.
