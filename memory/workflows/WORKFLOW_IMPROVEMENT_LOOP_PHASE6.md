# Workflow: Improvement Loop (Phase 6)

## Trigger
- API call: `POST /workflows/improvement-loop/run`
- API rollback: `POST /workflows/improvement-loop/rollback`
- API history: `GET /improvement/promotion-events`
- CLI call: `run-improvement`
- CLI rollback: `rollback-prompt`
- CLI history: `promotion-events`
- n8n scheduled batch (weekly)

## State flow
- `collect_metrics`
  - Input: `window_days`
  - Output: dashboard snapshot + eval summary

- `load_candidates`
  - Input: prompt versions + eval results (windowed)
  - Output: promotion candidates with scores and sample counts

- `evaluate`
  - Input: candidates + policy thresholds
  - Output: promotion recommendations + rejected candidates + model/deterministic summary

- `apply_promotions`
  - Input: recommendations
  - Output: applied promotions + promotion event logs (or skip warning)

- `prepare_review`
  - Input: recommendations + applied outcomes
  - Output: review packet for operator checkpoint

## Human checkpoint
- `update scoring weights and prompts`

## Output contract
- `window_days`
- `dashboard_snapshot`
- `eval_summary`
- `promotion_candidates`
- `promotion_recommendations`
- `rejected_promotions`
- `applied_promotions`
- `model_summary`
- `review_packet`
- `warnings`
- `notification` (when enabled)

## Guardrails
- `IMPROVEMENT_MIN_SCORE_LIFT` enforces minimum lift over currently active prompt.
- `IMPROVEMENT_MIN_SAMPLE_COVERAGE` enforces candidate sample coverage against active sample count.
- Manual rollback can restore the prior active prompt version per `prompt_key`.
