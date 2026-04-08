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
- Branch: `main`
- Phase target in progress: Blueprint Phase 4 (Delivery Agent + Learning Agent)
- API and CLI are runnable
- LangGraph flows now include hole-discovery, offer-forge, and fulfillment-assembly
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
- Offer Architect agent added for offer, pricing ladder, LP copy, diagnostic form, fulfillment checklist
- Outreach agent added for channel-specific outreach and follow-up cadence
- Offer Forge workflow added (`load -> offer -> outreach -> persist -> review`)
- API endpoint added: `/workflows/offer-forge/run`
- CLI commands added: `approved`, `run-offer-forge`
- repository methods added for approved opportunity retrieval and offer/campaign persistence
- Phase 3 tests added and passing

### Phase 7 - Blueprint Phase 4 (completed)
- Delivery Agent added for first-pass external-facing markdown artifact generation
- Learning Agent added for template extraction, prompt update payload, and eval score generation
- Fulfillment Assembly workflow added (`load_order -> parse_intake -> plan_tasks -> retrieve_assets -> draft_delivery -> persist_delivery -> learn -> prepare_review`)
- API endpoint added: `/workflows/fulfillment-assembly/run`
- CLI commands added: `orders`, `create-order`, `run-fulfillment`
- repository methods added for order, deliverable, prompt-version, and eval-result persistence
- Phase 4 tests added and passing

## Current capabilities
- discover and rank opportunities from public-signal-like inputs
- provide cluster evidence and decision bottleneck summaries
- generate rationale-backed opportunity scores
- persist ranked opportunities for review/approval workflow
- generate sellable offer draft from approved opportunities
- generate outreach copy + cadence assets
- persist offer and campaign drafts to DB
- create and process paid orders through fulfillment assembly
- generate draft delivery artifacts and operator review packets
- extract reusable learning assets and persist prompt/eval records

## Open gaps against full blueprint
- PydanticAI/LiteLLM model-driven reasoning path for agents not connected yet
- Fulfillment output is deterministic template-first, not yet model-routed
- n8n side automations for offer/fulfillment are not wired yet
- client self-serve portal and billing automation not started

## Current next step
Blueprint Phase 5: n8n automation wiring, notifications, and operator dashboard refinement.

## Memory index
- Architecture tree: `memory/architecture/SYSTEM_TREE.md`
- Workflow record: `memory/workflows/WORKFLOW_HOLE_DISCOVERY_PHASE2.md`
- Workflow record: `memory/workflows/WORKFLOW_OFFER_FORGE_PHASE3.md`
- Workflow record: `memory/workflows/WORKFLOW_FULFILLMENT_ASSEMBLY_PHASE4.md`
- Key decision: `memory/decisions/ADR-0001-PHASE2-AGENT-BOUNDARIES.md`
- Key decision: `memory/decisions/ADR-0002-PHASE3-OFFER-FORGE.md`
- Key decision: `memory/decisions/ADR-0003-PHASE4-FULFILLMENT-LEARNING.md`
- Latest update logs:
- `memory/changelog/2026-04-08_PHASE2_UPDATE.md`
- `memory/changelog/2026-04-09_PHASE25_SCOUT_ADAPTERS_UPDATE.md`
- `memory/changelog/2026-04-09_PHASE3_OFFER_FORGE_UPDATE.md`
- `memory/changelog/2026-04-09_PHASE4_FULFILLMENT_LEARNING_UPDATE.md`
