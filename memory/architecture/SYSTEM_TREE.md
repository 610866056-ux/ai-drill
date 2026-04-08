# System Tree (Phase 4)

## Repo tree (operational)
```text
ai-drill/
├─ apps/
│  ├─ api/src/main.py
│  └─ worker/src/operator_cli.py
├─ packages/
│  ├─ agents/
│  │  ├─ models.py
│  │  ├─ scout.py
│  │  ├─ synthesizer.py
│  │  ├─ opportunity_judge.py
│  │  ├─ offer_architect.py
│  │  ├─ outreach.py
│  │  ├─ delivery_agent.py
│  │  ├─ learning_agent.py
│  │  └─ hole_discovery.py (compat wrapper)
│  ├─ ingestion/scout_adapters.py
│  ├─ graph/hole_discovery.py
│  ├─ graph/offer_forge.py
│  ├─ graph/fulfillment_assembly.py
│  ├─ db/repository.py
│  ├─ delivery/brief.py
│  └─ observability/langfuse_tracing.py
├─ infra/sql/001_mvp_schema.sql
└─ n8n/workflows/hole_discovery_scheduled_ingestion.json
```

## Logical system tree
```text
AI Drill Core System
├─ Ingestion/Sensing
│  ├─ Scout Agent -> typed MarketSignal[]
│  └─ Adapters: RSS, Reddit forum, Hacker News API
├─ Compression
│  └─ Synthesizer Agent -> PainCluster[] + decision_bottlenecks
├─ Decision
│  └─ Opportunity Judge Agent -> OpportunityScore[] + rationale
├─ Offer generation
│  └─ Offer Architect Agent -> OfferDraft
├─ Outreach generation
│  └─ Outreach Agent -> OutreachAsset
├─ Fulfillment
│  ├─ Delivery Agent -> DeliveryArtifact markdown draft
│  └─ Learning Agent -> reusable template + prompt/eval payload
├─ Orchestration
│  ├─ Hole Discovery graph: collect -> dedupe -> cluster -> score -> persist -> review
│  ├─ Offer Forge graph: load -> offer -> outreach -> persist -> review
│  └─ Fulfillment Assembly graph:
│     load_order -> parse_intake -> plan_tasks -> retrieve_assets -> draft_delivery -> persist_delivery -> learn -> prepare_review
├─ Persistence
│  └─ PostgreSQL repository for signals/clusters/opportunities/offers/campaigns/orders/deliverables/prompt_versions/eval_results
├─ Delivery seed artifact
│  └─ weekly market-hole brief (markdown)
└─ Observability
   └─ Langfuse tracing wrapper (optional)
```

## Integration boundary notes
- Workflow attempts live adapters first, then falls back to fixtures when needed.
- Agent wrappers in `packages/agents/hole_discovery.py` keep old call signatures stable.
- Offer Forge is triggered by approved opportunities and supports persistence skip mode.
- Fulfillment Assembly is triggered by paid orders and supports persistence skip mode for dry runs.
- Learning outputs can be persisted to `prompt_versions` + `eval_results` for improvement loop bootstrapping.
