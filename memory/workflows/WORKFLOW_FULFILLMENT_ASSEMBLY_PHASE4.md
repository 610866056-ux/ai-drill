# Workflow: Fulfillment Assembly (Phase 4)

## Trigger
- New paid order created (table: `orders`)
- API call (`/workflows/fulfillment-assembly/run`) or CLI command (`run-fulfillment`)

## State flow
- `load_order`
- Input: `order_id` (optional)
- Output: order record (joined with offer/opportunity context) or warning

- `parse_intake`
- Input: `orders.intake_payload`
- Output: normalized intake summary

- `plan_tasks`
- Input: intake summary + artifact type
- Output: execution task graph (T1-T5)

- `retrieve_assets`
- Input: niche + offer context
- Output: retrieved references (recent deliverables, template hint)

- `draft_delivery`
- Input: order + intake + task graph + retrieved assets
- Output: first-pass external-facing markdown delivery artifact

- `persist_delivery`
- Input: delivery artifact
- Output: `persisted_deliverable_id` (optional)

- `learn`
- Input: delivery artifact + intake summary
- Output: reusable template, prompt update payload, eval score; optional persistence to `prompt_versions` + `eval_results`

- `prepare_review`
- Input: delivery + learning outputs
- Output: operator review packet

## Human checkpoint
- Required checkpoint: `deliver external-facing report`

## Output contract
- `order`: selected order context
- `intake_summary`: normalized intake fields
- `task_graph`: planned execution tasks
- `delivery_artifact`: first-pass artifact with markdown content
- `learning_asset`: reusable template + prompt/eval payload
- `persisted_deliverable_id`: DB id when persisted
- `persisted_prompt_version_id`, `persisted_eval_result_id`: DB ids when persisted
- `review_packet`: sign-off payload for operator gate
- `warnings`: execution/persistence warnings
