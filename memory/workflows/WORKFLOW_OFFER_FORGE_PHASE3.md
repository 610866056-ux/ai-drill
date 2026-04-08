# Workflow: Offer Forge (Phase 3)

## Trigger
- Approved opportunity selected by operator
- API call (`/workflows/offer-forge/run`) or CLI command (`run-offer-forge`)

## State flow
- `load_opportunity`
- Input: `opportunity_id` (optional)
- Output: approved opportunity record or warning
- `generate_offer`
- Input: approved opportunity
- Output: offer draft (ICP, use-case, pricing ladder, LP copy, diagnostic form, checklist)
- `generate_outreach`
- Input: offer draft + channel
- Output: outreach asset (messages + cadence + personalization tokens)
- `persist_assets`
- Input: offer + outreach asset
- Output: `persisted_offer_id`, `persisted_campaign_id` OR warning
- `prepare_review`
- Input: all generated assets
- Output: review packet for pricing and outbound checkpoint

## Human checkpoint
- Required checkpoint: `finalize pricing and send outbound at scale`

## Output contract
- `opportunity`: selected approved opportunity
- `offer_draft`: structured offer draft
- `outreach_asset`: channel-ready outreach copy bundle
- `persisted_offer_id`, `persisted_campaign_id`: DB ids when persisted
- `review_packet`: operator-facing summary for sign-off
- `warnings`: execution/persistence warnings
