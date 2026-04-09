# Project Master Context

## Mission
Build a one-person AI Drill System that can discover monetizable market holes, turn them into paid offers, and minimize operating pressure through agent workflows.

## North Star
Sell certainty, not generic AI services.

## Locked constraints
- Budget ceiling: 10,000 RMB
- Main machine: Windows 11
- CPU: Intel i5-13600KF
- GPU: RTX 4070
- Primary dev assistant: Codex
- Canonical repo path: `~/code/ai-drill`

## Locked technical direction
- FastAPI backend
- LangGraph orchestration
- PydanticAI typed agents
- FastMCP / MCP tool layer
- PostgreSQL structured storage
- Qdrant vector storage
- Langfuse observability
- n8n peripheral automation
- Browser Use browser fallback
- Docling document parsing

## Environment decisions
- Windows is the shell
- WSL2 Ubuntu is the real development workspace
- VS Code should open the repo through WSL
- Python environment strategy is `venv` first

## Status snapshot (2026-04-09)
- Branch: `codex/phase6-hardening-and-ops`
- Phase target in progress: Blueprint Phase 7 (model-routed core generation + auto rollback guardrails)
- API and CLI are runnable
- LangGraph flows now include hole-discovery, offer-forge, fulfillment-assembly, improvement-loop
- Memory tree expanded with architecture/decision/workflow/changelog docs

## Completed phases
### Phase 0 - Environment Baseline
- WSL2 installed and verified
- Ubuntu running as WSL2
- Git initialized
- memory tree created

### Phase 1 - Repo Skeleton
- repo structure created
- root placeholder files created

### Phase 2 - Python Runtime Bootstrap
- `.venv` repaired and activated
- FastAPI runtime installed

### Phase 3 - First Runnable API
- `apps/api/src/main.py` created
- FastAPI service ran successfully
- `/` and `/health` verified in browser

### Phase 4 - MVP Backbone (completed)
- minimal SQL schema added (`infra/sql/001_mvp_schema.sql`)
- hole-discovery workflow assembled in LangGraph
- operator CLI added (`init-db`, `run-discovery`, `review`, `approve`)
- n8n scheduled ingestion workflow template added
- weekly brief delivery template + generation logic added
- Langfuse tracing wrapper added (graceful fallback when no keys)

### Phase 5 - Blueprint Phase 2 (completed)
- Scout/Synthesizer/Judge separated into dedicated agent modules
- typed agent I/O models added
- workflow now emits `scout_report`, `synthesizer_report`, `judge_report`
- Judge scoring weights are configurable through env vars
- API supports `seed_signals`; CLI supports `--seed-file`
- Phase 2 tests added and passing

### Phase 5.5 - Blueprint Phase 2.5 (completed)
- Scout upgraded to adapter architecture (`RSS`, `Reddit forum`, `Hacker News API`)
- live source collection added with timeout + hard timeout guard
- fallback strategy retained when live sources fail
- scout report now includes `collection_mode` (`live`, `seed`, `fixture_fallback`)
- adapter controls exposed by env vars
- adapter tests added and passing

### Phase 6 - Blueprint Phase 3 (completed)
- Offer Architect + Outreach agents and Offer Forge workflow
- approved opportunity retrieval + persistence to `offers` and `campaigns`
- API/CLI support and tests

### Phase 7 - Blueprint Phase 4 (completed)
- Delivery + Learning agents and Fulfillment Assembly workflow
- persistence to `deliverables`, `prompt_versions`, `eval_results`
- API/CLI support and tests

### Phase 8 - Blueprint Phase 5 (completed)
- ops dashboard snapshot, webhook notifications, and n8n templates
- API endpoints: `/dashboard/overview`, `/ops/notify/test`
- CLI commands: `dashboard`, `notify-test`

### Phase 9 - Blueprint Phase 6 (completed)
- LiteLLM router abstraction (`packages/llm/router.py`)
- Improvement Loop workflow (`/workflows/improvement-loop/run`)
- prompt promotion policy and repository promotion actions
- guarded promotion policy (`min_score_lift`, `min_sample_coverage`)
- promotion event logging + rollback actions
- CLI commands `run-improvement`, `promotion-events`, `rollback-prompt`
- API endpoints for rollback + promotion event listing
- weekly n8n template for improvement loop batch
- Phase 6 tests added and passing

### Phase 10 - Blueprint Phase 7 (completed in feature branch)
- model-routed enhancement path added for Offer Architect, Outreach, Delivery, and Learning agents
- deterministic fallback retained when model routing is disabled/unavailable
- improvement loop now supports auto-rollback evaluation and optional execution
- rollback candidates are scored by active-vs-previous eval drop thresholds
- API/CLI support `auto_rollback` control for improvement loop runs
- Phase 7 tests added and passing

## Current capabilities
- discover and rank opportunities from public-signal-like inputs
- generate offers and outreach assets from approved opportunities
- assemble fulfillment drafts and extract reusable learning assets
- monitor pipeline and KPI snapshots
- run improvement loop with recommendation + optional prompt promotion writeback
- optionally use model routing for core generation and improvement summary when enabled
- detect degraded active prompts and auto-rollback when policy thresholds are exceeded

## Open gaps against full blueprint
- model-routed generation is enhancement-oriented; no strict structured eval harness for every agent yet
- prompt promotion guardrails are threshold-based and global; segment-specific regression checks are still missing
- notification routing currently webhook-only (no native Slack/Telegram adapters yet)
- client portal and billing automation not started

## Current next step
Blueprint Phase 8: deeper retrieval integration (Qdrant-backed context memory) + Docling ingestion path.

## Memory index
- Architecture tree: `memory/architecture/SYSTEM_TREE.md`
- Workflow records:
- `memory/workflows/WORKFLOW_HOLE_DISCOVERY_PHASE2.md`
- `memory/workflows/WORKFLOW_OFFER_FORGE_PHASE3.md`
- `memory/workflows/WORKFLOW_FULFILLMENT_ASSEMBLY_PHASE4.md`
- `memory/workflows/WORKFLOW_OPS_AUTOMATION_PHASE5.md`
- `memory/workflows/WORKFLOW_IMPROVEMENT_LOOP_PHASE6.md`
- `memory/workflows/WORKFLOW_PHASE7_MODEL_ROUTED_GENERATION.md`
- Decision records:
- `memory/decisions/ADR-0001-PHASE2-AGENT-BOUNDARIES.md`
- `memory/decisions/ADR-0002-PHASE3-OFFER-FORGE.md`
- `memory/decisions/ADR-0003-PHASE4-FULFILLMENT-LEARNING.md`
- `memory/decisions/ADR-0004-PHASE5-OPS-AUTOMATION.md`
- `memory/decisions/ADR-0005-PHASE6-IMPROVEMENT-LOOP.md`
- `memory/decisions/ADR-0006-PHASE7-MODEL-ROUTED-GENERATION.md`
- Changelog records:
- `memory/changelog/2026-04-08_PHASE2_UPDATE.md`
- `memory/changelog/2026-04-09_PHASE25_SCOUT_ADAPTERS_UPDATE.md`
- `memory/changelog/2026-04-09_PHASE3_OFFER_FORGE_UPDATE.md`
- `memory/changelog/2026-04-09_PHASE4_FULFILLMENT_LEARNING_UPDATE.md`
- `memory/changelog/2026-04-09_PHASE5_OPS_AUTOMATION_UPDATE.md`
- `memory/changelog/2026-04-09_PHASE6_IMPROVEMENT_LOOP_UPDATE.md`
- `memory/changelog/2026-04-09_PHASE7_MODEL_ROUTED_UPDATE.md`
