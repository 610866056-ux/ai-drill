# Pipeline Folder

This folder contains runnable end-to-end pipeline scripts that chain IDs automatically.

## Why this exists

The CLI commands generate new IDs at each stage:

- discovery creates `opportunity_id`
- offer-forge creates `offer_id` and `campaign_id`
- create-order creates `order_id`
- fulfillment creates `deliverable_id`, `prompt_version_id`, `eval_result_id`

If you manually type IDs from older runs, the chain breaks.
`run_mvp_pipeline.py` solves this by carrying IDs from one stage to the next in one process.

## Run

From repo root:

```bash
source .venv/bin/activate
python pipeline/run_mvp_pipeline.py --client-name "Demo Client" --auto-rollback
```

## Optional flags

```bash
python pipeline/run_mvp_pipeline.py \
  --niche "local business customer-review intelligence" \
  --max-signals 40 \
  --strict-live \
  --channel email \
  --client-name "Demo Client" \
  --window-days 14 \
  --auto-rollback
```

Use `--no-auto-rollback` to disable auto rollback explicitly.
Use `--allow-fallback` to force fixture fallback even if strict mode is enabled in `.env`.

## Output

The script prints JSON with:

- `pipeline_ids`: all IDs generated in this single run
- `stage_summaries`: key outputs from each stage
- `warnings`: per-stage warnings
