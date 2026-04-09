# 2026-04-10 Operator Docs and Architecture Update

## Summary
Added operator-facing documentation to improve onboarding and daily execution clarity.

## Changes
- Added `docs/DEPLOYMENT_ARCHITECTURE.md`
  - Runtime topology (Windows/WSL/Docker/API/CLI/LiteLLM/DeepSeek/Langfuse/n8n).
  - Workflow-level architecture and data persistence path.
  - ID chaining contract and operational boundaries.

- Added `docs/OPERATOR_5MIN_RUNBOOK.md`
  - Daily 5-minute command flow (probe -> pipeline -> review -> dashboard -> improvement).
  - Key output fields to inspect.
  - Troubleshooting playbook for timeout/DB/model routing/ID mismatch.

- Updated `README.md`
  - Added "Operator docs" entry links to both new docs.

## Impact
- Reduced cognitive load for first-time operators.
- Standardized daily operating procedure around `probe-scout` and `run_mvp_pipeline.py`.
