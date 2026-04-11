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

## Status snapshot (2026-04-11)
- Branch: `codex/phase6-hardening-and-ops`
- Phase target in progress: productization packaging + signal quality + funnel instrumentation + outbound dispatch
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

### Phase 10.5 - Phase 7.5 (completed in feature branch)
- model-backed evaluator added for Offer Forge and Fulfillment outputs
- evaluator writes workflow quality signals to `eval_results`
- improvement loop now receives richer eval signal distribution beyond learning-only writes
- one-command pipeline script added to avoid manual ID chaining mistakes

### Phase 10.6 - Discovery hardening (completed in feature branch)
- strict live mode added (`SCOUT_STRICT_LIVE_MODE`) to disable fixture fallback when live data is mandatory
- discovery report now includes adapter diagnostics (`success/empty/error/timeout`) with per-adapter failure reasons
- discovery report now includes adapter success/failure/empty counters for faster triage
- CLI and pipeline gained `--strict-live` and `--allow-fallback` runtime overrides
- tests expanded for strict-live behavior and adapter error diagnostics

### Phase 10.7 - Discovery connectivity tooling (completed in feature branch)
- scout adapter retry controls added (`SCOUT_ADAPTER_RETRIES`, `SCOUT_RETRY_BACKOFF_SECONDS`, `SCOUT_RETRY_ON_EMPTY`)
- adapter diagnostics now include attempts, timeout count, and captured error list
- new CLI command `probe-scout` added for quick live-source connectivity checks without full pipeline run
- probe output now includes actionable recommendations based on timeout/error/empty patterns

### Phase 10.8 - Operator docs and architecture docs (completed in feature branch)
- added deployment/runtime architecture reference in `docs/DEPLOYMENT_ARCHITECTURE.md`
- added daily operating and troubleshooting guide in `docs/OPERATOR_5MIN_RUNBOOK.md`
- linked operator docs from repository `README.md`

### Phase 10.9 - Engineering hardening (completed in feature branch)
- removed tracked `.venv/` artifacts from Git index to restore repository hygiene
- split monolithic `packages/db/repository.py` into domain-specific repository modules with a stable facade
- added GitHub Actions CI workflow to run unit tests on push/PR
- added LiteLLM request timeout and retry controls, plus hard-timeout guard to avoid blocking pipelines

### Phase 11.0 - Performance benchmark tooling (completed in feature branch)
- added `scripts/perf_benchmark.py` for repeatable multi-run end-to-end MVP benchmarking
- benchmark summary now reports latency stats (`avg`, `median`, `p50`, `p95`, `min`, `max`)
- benchmark summary now reports execution health (`success_count`, `failure_count`, `success_rate`)
- benchmark summary now reports model fallback quality signals for offer/delivery eval sources
- benchmark artifacts are persisted under `perf_logs/` as per-run JSON and timestamped summary JSON
- added `make perf-benchmark` entry and README usage docs for one-command execution

### Phase 11.1 - Operator frontend console (completed in feature branch)
- added browser-based operator console at `/console` for workflow control and status review
- added API endpoints for approved opportunities, offers, orders, and order creation
- wired frontend actions for discovery, opportunity approval, offer forge, order creation, fulfillment, and improvement loop
- added dashboard/health panels and live tables for pending/approved opportunities and offers/orders
- added tests for new API endpoints and console route

### Phase 11.2 - Operator console i18n (completed in feature branch)
- added optional Chinese/English language switch in operator console UI
- localized static UI text, section labels, table headers, and form controls
- localized dynamic status fields (`approved`, `pending_review`, `draft`, `new`, `in_review`, health states)
- localized runtime action log messages for workflow actions and refresh failures
- added browser-language auto-detection (`zh*` defaults to Chinese, otherwise English)

### Phase 11.3 - Duplicate control (completed in feature branch)
- frontend: added `Latest only` dedupe view toggles for pending/approved opportunities and offers
- frontend: dedupe rendering keeps only the newest row per title (or per opportunity title in offers panel)
- backend: added 24-hour dedupe guard in discovery persistence for same `niche + cluster_key`
- backend: discovery output now surfaces `deduped_existing_opportunity_ids`
- pipeline fallback now reuses deduped existing opportunity IDs when no new insert occurs
- tests added for pipeline dedupe fallback and persistence dedupe warning behavior

### Phase 11.4 - Productization and funnel instrumentation (completed in feature branch)
- productized weekly sellable pack output added (`top 3 opportunities + evidence links + risk + actions + execution asset`)
- API/CLI weekly pack entrypoints added and documented
- Scout quality filtering now includes relevance score and filter reason; low-score signals are filtered before clustering/scoring
- Chinese/local source coverage expanded (V2EX + CN RSS defaults) with bilingual relevance keyword support
- lead/campaign/order lifecycle update commands and API endpoints added for conversion tracking
- dashboard now includes lead funnel conversion proxies and weekly growth metrics
- n8n weekly dispatch template added for Email / Feishu / WeCom
- signal inspection entrypoints added (`signals` CLI and `/signals/recent` API)

## Current capabilities
- discover and rank opportunities from public-signal-like inputs
- generate offers and outreach assets from approved opportunities
- assemble fulfillment drafts and extract reusable learning assets
- monitor pipeline and KPI snapshots
- run improvement loop with recommendation + optional prompt promotion writeback
- optionally use model routing for core generation and improvement summary when enabled
- score offer and fulfillment outputs with heuristic/model evaluators and persist scores
- detect degraded active prompts and auto-rollback when policy thresholds are exceeded
- inspect discovery adapter-level health directly from workflow output without reading logs
- quickly probe scout source connectivity and retry behavior before running full workflows
- onboard new operators faster with architecture and daily runbook docs
- improve maintainability and reliability with cleaner repo, CI gate, and timeout guardrails
- measure runtime and evaluator stability with repeatable benchmark tooling and persisted perf artifacts
- operate the full workflow from browser UI without relying on CLI-only operation for common tasks
- support bilingual operator usage with Chinese as a selectable frontend language
- reduce operator noise and DB growth from repeated opportunities in short windows
- package weekly outputs into a sellable report format with direct execution assets
- inspect persisted signal quality metadata (relevance score + filter reason) from API/CLI
- track lead funnel lifecycle states and week-over-week growth in operator dashboard

## Open gaps against full blueprint
- model-routed generation is enhancement-oriented; no strict structured eval harness for every agent yet
- prompt promotion guardrails are threshold-based and global; segment-specific regression checks are still missing
- notification routing currently webhook-only (no native Slack/Telegram adapters yet)
- client portal and billing automation not started

## Current next step
Blueprint Phase 8+: retrieval depth (Qdrant-backed context memory), Docling ingestion, and channel conversion automation hardening.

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
- `memory/changelog/2026-04-09_PHASE75_MODEL_EVAL_AND_PIPELINE_UPDATE.md`
- `memory/changelog/2026-04-10_DISCOVERY_STRICT_LIVE_DIAGNOSTICS_UPDATE.md`
- `memory/changelog/2026-04-10_DISCOVERY_CONNECTIVITY_TOOLING_UPDATE.md`
- `memory/changelog/2026-04-10_OPERATOR_DOCS_AND_ARCHITECTURE_UPDATE.md`
- `memory/changelog/2026-04-11_ENGINEERING_HARDENING_UPDATE.md`
- `memory/changelog/2026-04-11_PERFORMANCE_BENCHMARK_TOOLING_UPDATE.md`
- `memory/changelog/2026-04-11_OPERATOR_FRONTEND_CONSOLE_UPDATE.md`
- `memory/changelog/2026-04-11_OPERATOR_CONSOLE_I18N_UPDATE.md`
- `memory/changelog/2026-04-11_DUPLICATE_CONTROL_UPDATE.md`
- `memory/changelog/2026-04-11_PRODUCTIZATION_SIGNAL_QUALITY_FUNNEL_UPDATE.md`
