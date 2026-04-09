# Workflow: Phase 7 Model-Routed Core Generation

## Trigger
- Offer Forge workflow run
- Fulfillment Assembly workflow run
- Improvement Loop run with optional auto rollback

## Core behavior
- Offer Architect generates deterministic draft first, then optionally applies model-routed enhancement.
- Outreach Agent generates deterministic sequence first, then optionally applies model-routed enhancement.
- Delivery Agent generates deterministic artifact first, then optionally applies model-routed enhancement and re-renders markdown.
- Learning Agent generates deterministic prompt body first, then optionally applies model-routed refinement.

## Safety model
- Every agent validates model output shape before replacing baseline fields.
- If model call fails, JSON parsing fails, or validation fails, baseline deterministic output is returned.
- No workflow step hard-depends on model routing.

## Improvement loop extension
- Optional auto rollback (`auto_rollback=true` or env default enabled).
- Candidate rule: current active prompt has enough samples and score drop vs previous promoted version exceeds threshold.
- Action: rollback active prompt to previous version and log event.

## Output additions
- Improvement loop now returns:
  - `rollback_candidates`
  - `applied_rollbacks`
  - existing promotion recommendation outputs unchanged
