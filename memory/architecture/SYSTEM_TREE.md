# System Tree (Phase 6)

## Repo tree (operational)
```text
ai-drill/
?? apps/
?  ?? api/src/main.py
?  ?? worker/src/operator_cli.py
?? packages/
?  ?? agents/
?  ?  ?? scout.py / synthesizer.py / opportunity_judge.py
?  ?  ?? offer_architect.py / outreach.py
?  ?  ?? delivery_agent.py / learning_agent.py
?  ?  ?? models.py
?  ?? ingestion/scout_adapters.py
?  ?? graph/
?  ?  ?? hole_discovery.py
?  ?  ?? offer_forge.py
?  ?  ?? fulfillment_assembly.py
?  ?  ?? improvement_loop.py
?  ?? db/repository.py
?  ?? ops/dashboard.py
?  ?? ops/notifications.py
?  ?? llm/router.py
?  ?? improvement/prompt_promotion.py
?  ?? observability/langfuse_tracing.py
?? infra/sql/001_mvp_schema.sql
?? n8n/workflows/*.json
```

## Logical system tree
```text
AI Drill Core System
?? Ingestion/Sensing
?  ?? Scout adapters (RSS, Reddit forum, Hacker News API)
?? Compression
?  ?? Synthesizer Agent
?? Decision
?  ?? Opportunity Judge Agent
?? Offer pipeline
?  ?? Offer Architect Agent
?  ?? Outreach Agent
?? Fulfillment pipeline
?  ?? Delivery Agent
?  ?? Learning Agent
?? Model-routed generation layer
?  ?? LiteLLM router (optional, per-agent toggles)
?  ?? Structured JSON parse + fallback validation
?? Improvement pipeline
?  ?? Prompt promotion policy
?  ?? Improvement Loop workflow
?  ?? Prompt promotion event log + rollback controls
?  ?? Auto rollback evaluator (active-vs-previous score drop)
?  ?? Optional model-routed summary via LiteLLM router
?? Ops & Monitoring
?  ?? Dashboard snapshot
?  ?? Webhook notifications
?? Persistence
?  ?? PostgreSQL tables (signals -> opportunities -> offers -> orders -> deliverables -> prompts/evals)
?? Orchestration
   ?? LangGraph workflows: discovery, offer-forge, fulfillment-assembly, improvement-loop
```

## Integration boundary notes
- Discovery/Offer/Fulfillment keep deterministic core behavior with optional notification hooks.
- Improvement loop can run dry (`skip_persist`) or apply guarded prompt promotions to `prompt_versions.metadata`.
- Promotion changes are auditable via `prompt_promotion_events`, with rollback endpoints in API/CLI.
- Auto rollback can be enabled to revert degraded active prompts when score-drop guardrails are exceeded.
- LiteLLM routing is gated by env flags and API key; fallback summary remains deterministic.
- Offer/Outreach/Delivery/Learning agents now support model-routed enhancement with deterministic fallback.
- n8n workflows orchestrate periodic API calls for discovery, offer forge, fulfillment, and improvement batches.
