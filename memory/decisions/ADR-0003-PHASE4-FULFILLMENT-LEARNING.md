# ADR-0003: Phase 4 Fulfillment + Learning Architecture

## Status
Accepted (2026-04-09)

## Context
Blueprint Phase 4 requires turning approved offers into first-pass delivery artifacts for paid orders, then extracting reusable learning assets to improve future runs.

## Decision
1. Implement deterministic `DeliveryAgent` and `LearningAgent` first, using typed Pydantic outputs and rule-based composition.
2. Introduce a dedicated LangGraph workflow `fulfillment_assembly` with explicit state nodes:
- `load_order -> parse_intake -> plan_tasks -> retrieve_assets -> draft_delivery -> persist_delivery -> learn -> prepare_review`
3. Extend repository layer to persist:
- delivery drafts (`deliverables`)
- prompt evolution artifacts (`prompt_versions`)
- eval entries (`eval_results`)
4. Keep persistence optional via `skip_persist` to support dry runs and low-risk iteration.
5. Add operator ergonomics in CLI/API:
- `create-order`, `orders`, `run-fulfillment`
- `POST /workflows/fulfillment-assembly/run`

## Consequences
### Positive
- End-to-end fulfillment loop becomes runnable within current architecture.
- Reusable learning artifacts are persisted without waiting for full eval platform.
- Deterministic behavior is easier to test and review during early ops.

### Tradeoffs
- Output quality is template-driven and less adaptive than model-routed generation.
- Learning extraction is heuristic and needs richer offline eval later.

## Follow-ups
- Route Delivery/Learning through LiteLLM/PydanticAI once prompt packs stabilize.
- Add weekly improvement workflow to compare accepted vs edited deliverables.
- Wire n8n triggers for paid-order events and operator notifications.
