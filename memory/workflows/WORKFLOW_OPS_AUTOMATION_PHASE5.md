# Workflow: Ops Automation + Dashboard (Phase 5)

## Trigger
- API call to `GET /dashboard/overview`
- CLI call to `dashboard`
- n8n scheduled runs for Offer Forge/Fulfillment Assembly
- Optional webhook dispatch after workflow completion

## Data flow
- Repository aggregates weekly and pipeline metrics from:
- `opportunities`
- `offers`
- `orders`
- `deliverables`
- `prompt_versions`

- Dashboard builder derives:
- weekly KPI snapshot
- conversion proxy rates
- data-gap notes for unavailable business metrics

- Notification dispatcher publishes workflow summary envelopes to configured webhook URL:
- `hole_discovery.completed`
- `offer_forge.completed`
- `fulfillment_assembly.completed`
- `ops.manual_test`

## Human checkpoint
- Operator reviews dashboard trends and warning backlog at least weekly.

## Output contract
- `window_days`: effective lookback window
- `pipeline`: current backlog counts by stage
- `weekly_kpis`: activity and cycle-time metrics
- `conversion_proxies`: rate proxies computed from available schema
- `data_gaps`: explicit unavailable metrics for roadmap follow-up
