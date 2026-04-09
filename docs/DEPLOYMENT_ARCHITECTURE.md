# AI Drill Deployment Architecture

## Scope
This document explains how the current MVP runs in a single-operator local environment (Windows + WSL + Docker), and how runtime components interact.

## Runtime Topology
```mermaid
flowchart LR
  U["Operator (CLI / VS Code / Browser)"] --> W["WSL Ubuntu Workspace (/home/lixiang/code/ai-drill)"]
  W --> API["FastAPI (apps/api/src/main.py)"]
  W --> CLI["Operator CLI (apps/worker/src/operator_cli.py)"]
  W --> PIPE["Pipeline Runner (pipeline/run_mvp_pipeline.py)"]

  API --> GRAPH["LangGraph Workflows"]
  CLI --> GRAPH
  PIPE --> GRAPH

  GRAPH --> DB["PostgreSQL (Docker:5432)"]
  GRAPH --> VEC["Qdrant (Docker:6333)"]
  GRAPH --> LLM["LiteLLM Router"]
  GRAPH --> OBS["Langfuse Tracing (optional)"]
  GRAPH --> WEBHOOK["Ops Webhook (optional)"]

  LLM --> DS["DeepSeek/OpenAI-compatible API"]
  N8N["n8n Schedules (optional)"] --> API
```

## Core Services
1. `PostgreSQL`
- Primary system of record for signals, opportunities, offers, orders, deliverables, prompt versions, evals.

2. `Qdrant`
- Reserved for vector retrieval evolution.
- Service is active in local stack; deep retrieval usage is still limited in current MVP.

3. `FastAPI`
- Exposes workflow and ops endpoints for app-driven orchestration and external automations.

4. `Operator CLI`
- Main manual control plane for one-person operations.
- Supports probe, discovery, review/approve, offer forge, fulfillment, dashboard, improvement, rollback.

5. `LangGraph Workflows`
- Stateful orchestration backbone with deterministic step boundaries and replayable runs.

6. `LiteLLM Router`
- Routes model generation/evaluation to configured API endpoint.
- Current setup supports OpenAI-compatible DeepSeek routing.

7. `Langfuse (optional)`
- Captures workflow traces and step-level observability when keys are configured.

## Workflow Architecture
```mermaid
flowchart TD
  A["Hole Discovery"] --> B["Offer Forge"]
  B --> C["Fulfillment Assembly"]
  C --> D["Improvement Loop"]
  D --> A
```

### Hole Discovery
- Input: niche, max signals, source settings.
- Steps: collect -> dedupe -> cluster -> score -> persist -> review packet.
- Notable controls: strict live mode, adapter diagnostics, retry/backoff.

### Offer Forge
- Input: approved opportunity.
- Steps: load approved opportunity -> generate offer -> generate outreach -> evaluate quality -> persist -> review packet.

### Fulfillment Assembly
- Input: paid order.
- Steps: load order -> parse intake -> plan tasks -> retrieve assets -> draft delivery -> evaluate delivery -> persist -> learning extract -> review packet.

### Improvement Loop
- Input: window days, policy thresholds.
- Steps: collect metrics -> load candidates -> evaluate promotion policy -> apply promotions -> evaluate rollback -> review packet.

## Persistence Model
Main schema file: `infra/sql/001_mvp_schema.sql`.

Key write path:
1. `signal_sources`, `signal_items`, `clusters`, `opportunities` (Discovery)
2. `offers`, `campaigns` (Offer Forge)
3. `orders` (Order creation)
4. `deliverables`, `prompt_versions`, `eval_results` (Fulfillment/Learning)
5. `prompt_promotion_events` (Improvement/rollback audit trail)

## ID Chaining Contract
```mermaid
flowchart LR
  OPP["opportunity_id"] --> OFR["offer_id"]
  OFR --> CMP["campaign_id"]
  OFR --> ORD["order_id"]
  ORD --> DLV["deliverable_id"]
  DLV --> EVAL["eval_result_id"]
  DLV --> PRM["prompt_version_id"]
```

Use IDs from the same run. The pipeline runner exists to avoid cross-run ID mismatch.

## Operational Boundaries
1. Human checkpoints
- Approve opportunities.
- Approve outbound at scale.
- Finalize external-facing pricing/deliverables.

2. Automated boundaries
- Agent execution inside workflows.
- Policy-based promotion/rollback.
- Optional webhook notifications and n8n scheduling.

3. Current bottlenecks to watch
- Live source network/DNS reliability in WSL.
- Prompt quality policy thresholds requiring enough eval samples.
- Vector retrieval depth still in expansion phase.
