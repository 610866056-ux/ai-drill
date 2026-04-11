# 2026-04-11 Duplicate Control Update

## Summary
- Added duplicate-control features across frontend and backend to reduce repeated records and noisy operator views.

## Frontend changes
- Updated `apps/api/src/static/operator-console.html`:
  - Added `Latest only` toggles for:
    - pending opportunities
    - approved opportunities
    - offers panel
  - Added in-memory dedupe rendering:
    - opportunities: newest row per `title`
    - offers: newest row per `opportunity_title` (fallback `name`)

## Backend changes
- Updated `packages/db/repository_discovery.py`:
  - Added 24-hour dedupe guard before opportunity insert:
    - condition: same `niche + cluster_key` within last 24 hours
  - When deduped, insertion is skipped and existing ids are returned in:
    - `deduped_existing_opportunity_ids`
- Updated `packages/graph/hole_discovery.py`:
  - surfaces deduped ids in workflow output
  - emits warning when dedupe skips duplicates
- Updated `pipeline/run_mvp_pipeline.py`:
  - falls back to deduped existing opportunity ids when no new opportunity is inserted

## Tests
- Added pipeline test for deduped-id fallback:
  - `tests/test_pipeline_run_mvp.py`
- Added persistence-node test for dedupe warning surface:
  - `tests/test_hole_discovery_workflow.py`
