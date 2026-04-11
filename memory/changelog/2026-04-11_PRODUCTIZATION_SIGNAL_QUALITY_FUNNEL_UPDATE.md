# 2026-04-11 Productization + Signal Quality + Funnel Update

## Scope
- Productization packaging layer (sellable weekly output)
- Signal quality strengthening with relevance filter metadata
- Lead/campaign/order funnel instrumentation
- Outbound dispatch workflow template

## Delivered
- Added weekly sellable pack builder:
  - top opportunities (default top 3)
  - evidence links
  - risk statement
  - recommended actions
  - one directly executable asset per opportunity
- Added new API endpoint:
  - `GET /reports/weekly-sellable-pack`
- Added new CLI command:
  - `weekly-pack --window-days --niche --top-n --output-file`
- Added signal inspection entrypoints:
  - CLI: `signals --limit --niche`
  - API: `GET /signals/recent`
- Scout quality enhancements:
  - persisted signal metadata now includes `relevance_score`, `filter_reason`, `matched_keywords`
  - low-score signals are filtered before clustering/scoring
  - expanded Chinese/local coverage via default RSS set and bilingual keyword matching
- Funnel instrumentation:
  - lifecycle update APIs/CLI for `leads`, `campaigns`, `orders`
  - dashboard now includes lead conversion proxies and weekly growth percentages
- Added n8n template:
  - `n8n/workflows/weekly_sellable_pack_dispatch.json`
  - fan-out dispatch to Email, Feishu, WeCom

## Validation
- Unit test suite (targeted modules) passes in local environment after updates.

## Operator impact
- Weekly report can be generated as a client-facing deliverable without manual assembly.
- Signal selection is now inspectable and explainable.
- Conversion funnel progress is measurable, not only workflow completion counts.
- Weekly output can be scheduled and pushed to external channels for real operation cadence.
