# ADR-0002: Phase 3 Offer Forge Workflow

## Status
Accepted

## Date
2026-04-09

## Context
After Phase 2.5, opportunities can be discovered and approved.
Blueprint Phase 3 requires converting approved opportunities into sellable offers and outreach assets.

## Decision
- Add two dedicated agents:
- `OfferArchitectAgent` for offer packaging and landing-page-oriented artifacts
- `OutreachAgent` for channel-specific outbound drafts and follow-up cadence
- Add a new LangGraph workflow `offer_forge`:
- load approved opportunity
- generate offer draft
- generate outreach asset
- optionally persist (`offers`, `campaigns`)
- prepare review packet
- Expose workflow through API and CLI:
- `POST /workflows/offer-forge/run`
- `python -m apps.worker.src.operator_cli run-offer-forge`

## Consequences
- Positive:
- approved opportunities now map directly to monetizable assets
- operator can review pricing/outbound before publishing
- persistence path supports iterative refinement
- Tradeoff:
- one more workflow to maintain
- persistence coupling to DB shape (offers/campaigns cadence JSON contract)

## Follow-up
- Add lead targeting and ICP enrichment before outreach generation.
- Add template extraction hooks for Learning Agent in Phase 4.
