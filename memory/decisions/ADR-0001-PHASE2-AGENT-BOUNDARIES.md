# ADR-0001: Phase 2 Agent Boundaries

## Status
Accepted

## Date
2026-04-08

## Context
Phase 1 hole-discovery logic lived mostly in one module with heuristic functions.
Blueprint Phase 2 requires clear separation of Scout, Synthesizer, and Opportunity Judge roles.

## Decision
- Split responsibilities into dedicated modules:
- `packages/agents/scout.py`
- `packages/agents/synthesizer.py`
- `packages/agents/opportunity_judge.py`
- Add typed payload models in `packages/agents/models.py`.
- Keep compatibility wrapper (`packages/agents/hole_discovery.py`) to avoid breaking existing graph/API calls.
- Expose scoring weights through environment variables instead of hard-coding.

## Consequences
- Positive:
- clear ownership boundaries per agent role
- easier prompt/model upgrade path in next phases
- easier tests per module
- backward compatibility retained
- Tradeoff:
- more files and indirection
- requires keeping wrapper and direct modules in sync

## Follow-up
- Add live Scout connectors (RSS/forums/review APIs).
- Add model-backed execution path (PydanticAI/LiteLLM) while preserving typed outputs.
