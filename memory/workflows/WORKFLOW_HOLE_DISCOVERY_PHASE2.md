# Workflow: Hole Discovery (Phase 2)

## Trigger
- Manual CLI run
- API run
- Scheduled n8n run

## State flow
- `collect_signals`
- Input: `niche`, `max_signals`, optional `seed_signals`
- Output: `raw_signals`, `scout_report`
- Notes:
- collection strategy = `seed` OR `live adapters` OR `fixture fallback`
- live adapters currently include RSS, Reddit forum, Hacker News API
- `dedupe_and_embed`
- Input: `raw_signals`
- Output: `deduped_signals` with `embedding_stub`
- `cluster_pains`
- Input: `deduped_signals`
- Output: `clusters`, `synthesizer_report`
- `score_opportunities`
- Input: `clusters`, judge weights from settings
- Output: `opportunities`, `judge_report`
- `persist_ranked`
- Input: scored opportunities
- Output: `persisted_opportunity_ids` or warning
- `prepare_review`
- Input: ranked opportunities + reports
- Output: `review_packet`, `generated_brief`

## Human checkpoint
- Required checkpoint: `publish opportunity to pipeline`
- Review packet includes top-ranked opportunities plus scout/synthesizer/judge reports.

## Output contract
- `opportunities`: ranked list with score components and rationale
- `scout_report`: source coverage and signal count
- `scout_report.collection_mode`: `live`, `seed`, or `fixture_fallback`
- `synthesizer_report`: cluster count and top cluster key
- `judge_report`: scoring weights and top score
- `generated_brief`: weekly market-hole draft markdown
- `warnings`: persistence or runtime warnings
