# ADR-0006: Phase 7 Model-Routed Core Generation and Auto Rollback Policy

## Status
Accepted (2026-04-09)

## Context
Phase 6 introduced prompt promotion and rollback endpoints, but core agent outputs were mostly deterministic templates. The system needed controlled model-assisted generation without losing reliability, and a stronger regression response policy for active prompts.

## Decision
1. Add optional model-routed enhancement to core agents:
- Offer Architect
- Outreach
- Delivery
- Learning
2. Keep deterministic-first behavior for each agent and only apply model output after JSON parse + schema-safe merge.
3. Add per-agent route toggles in settings to allow gradual rollout.
4. Extend Improvement Loop with auto rollback evaluation:
- compare active prompt eval score to previous promoted version
- require minimum sample count
- rollback when score drop exceeds configured threshold

## Consequences
### Positive
- Better output quality potential without hard reliability tradeoff.
- Controlled rollout path via per-agent toggles.
- Faster regression recovery through optional auto rollback.

### Tradeoffs
- Added policy complexity and more configuration surface.
- Auto rollback is threshold-based and may still need operator tuning by segment.

## Follow-ups
- Add segment-level guardrails (niche/client class/objective).
- Add richer structured eval dimensions beyond single score averages.
