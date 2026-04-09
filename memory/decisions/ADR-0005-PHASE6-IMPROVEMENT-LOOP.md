# ADR-0005: Phase 6 Improvement Loop and Prompt Promotion Policy

## Status
Accepted (2026-04-09)

## Context
Phase 5 provided visibility and automation but lacked a structured mechanism to evolve prompts from real eval data. The system needed a low-risk loop to recommend and apply prompt promotions with optional model-assisted summarization.

## Decision
1. Introduce an Improvement Loop workflow in LangGraph.
2. Implement deterministic promotion policy using threshold checks:
- minimum eval score
- minimum sample count
- minimum score lift over active version
- minimum sample coverage relative to active version
- one top candidate per prompt key
3. Add repository methods for:
- eval summaries
- promotion candidate discovery
- prompt version promotion with metadata status updates
 - promotion event logging and rollback
4. Add optional LiteLLM router usage for internal summary generation only (no hard dependency).
5. Keep promotion writeback optional through `skip_persist` for safe dry runs.

## Consequences
### Positive
- Prompt evolution becomes measurable and repeatable.
- Operators can run dry simulations before applying promotions.
- Model-routing can be enabled incrementally without breaking deterministic path.
- Rollback is now explicit and auditable through event logs.

### Tradeoffs
- Promotion uses global thresholds only; no per-segment guardrails yet.
- Metadata-based status tracking in `prompt_versions` is flexible but not strongly typed.

## Follow-ups
- Add regression guardrails by segment/workflow objective.
- Expand model routing from summary-only to core generation paths.
