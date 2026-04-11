import argparse
import json
from pathlib import Path

from packages.agents.hole_discovery import build_scout_agent, scout_source_breakdown
from packages.config.settings import get_settings
from packages.db.repository import DatabaseUnavailableError, OpportunityRepository
from packages.db.schema import apply_schema
from packages.graph.fulfillment_assembly import run_fulfillment_assembly_workflow
from packages.graph.hole_discovery import run_hole_discovery_workflow
from packages.graph.improvement_loop import run_improvement_loop_workflow
from packages.graph.offer_forge import run_offer_forge_workflow
from packages.ops.dashboard import build_dashboard_snapshot
from packages.ops.notifications import notify_event
from packages.ops.weekly_pack import build_weekly_sellable_pack


def _build_probe_recommendations(
    diagnostics: list[dict],
    signal_count: int,
    strict_live_mode: bool,
    filtered_out_count: int = 0,
    candidate_signal_count: int = 0,
) -> list[str]:
    if not diagnostics:
        return ["No adapters enabled. Enable at least one scout adapter in .env."]

    timeout_count = sum(1 for item in diagnostics if item.get("status") == "timeout")
    error_count = sum(1 for item in diagnostics if item.get("status") == "error")
    empty_count = sum(1 for item in diagnostics if item.get("status") == "empty")
    total = len(diagnostics)

    recommendations: list[str] = []
    if timeout_count == total:
        recommendations.append("All adapters timed out. Check WSL DNS/network first, then raise SCOUT_HTTP_TIMEOUT_SECONDS.")
    elif error_count > 0:
        recommendations.append("Some adapters returned errors. Inspect adapter_diagnostics.errors for endpoint-specific failures.")
    elif empty_count == total and signal_count == 0:
        recommendations.append("Adapters returned empty results. Try broader niche keywords or enable SCOUT_RETRY_ON_EMPTY.")
    elif candidate_signal_count > 0 and filtered_out_count == candidate_signal_count:
        recommendations.append("All candidate signals were filtered by relevance. Lower SCOUT_MIN_RELEVANCE_SCORE or broaden niche keywords.")

    if strict_live_mode and signal_count == 0:
        recommendations.append("Strict live mode is on. Use --allow-fallback if you need continuity while fixing live connectivity.")

    if not recommendations:
        recommendations.append("Scout connectivity looks healthy.")

    return recommendations


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Drill operator console CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init-db", help="Apply minimal MVP schema")

    run_cmd = subparsers.add_parser("run-discovery", help="Run the hole discovery workflow")
    run_cmd.add_argument("--niche", type=str, default=None, help="Override niche for this run")
    run_cmd.add_argument("--max-signals", type=int, default=None, help="Maximum raw signals to ingest")
    run_cmd.add_argument("--strict-live", action="store_const", const=True, default=None, dest="strict_live_mode")
    run_cmd.add_argument("--allow-fallback", action="store_const", const=False, dest="strict_live_mode")
    run_cmd.add_argument("--skip-persist", action="store_true", help="Skip database writes")
    run_cmd.add_argument("--seed-file", type=str, default=None, help="Optional JSON file with a list of pre-collected signals")

    probe_cmd = subparsers.add_parser("probe-scout", help="Probe scout live sources and show adapter diagnostics")
    probe_cmd.add_argument("--niche", type=str, default=None, help="Override niche for this probe")
    probe_cmd.add_argument("--max-signals", type=int, default=30, help="Maximum raw signals to request")
    probe_cmd.add_argument("--strict-live", action="store_const", const=True, default=None, dest="strict_live_mode")
    probe_cmd.add_argument("--allow-fallback", action="store_const", const=False, dest="strict_live_mode")

    review_cmd = subparsers.add_parser("review", help="Show pending opportunities for human approval")
    review_cmd.add_argument("--limit", type=int, default=10)

    approve_cmd = subparsers.add_parser("approve", help="Approve one opportunity")
    approve_cmd.add_argument("--id", type=int, required=True, help="Opportunity id")

    approved_cmd = subparsers.add_parser("approved", help="Show approved opportunities")
    approved_cmd.add_argument("--limit", type=int, default=10)

    offer_forge_cmd = subparsers.add_parser("run-offer-forge", help="Run Offer Forge workflow")
    offer_forge_cmd.add_argument("--opportunity-id", type=int, default=None, help="Approved opportunity id")
    offer_forge_cmd.add_argument("--channel", type=str, default=None, help="Outreach channel (default from env)")
    offer_forge_cmd.add_argument("--skip-persist", action="store_true", help="Skip offer/campaign DB writes")

    orders_cmd = subparsers.add_parser("orders", help="Show recent orders")
    orders_cmd.add_argument("--limit", type=int, default=10)

    leads_cmd = subparsers.add_parser("leads", help="Show recent leads")
    leads_cmd.add_argument("--limit", type=int, default=20)

    signals_cmd = subparsers.add_parser("signals", help="Show recent persisted signals with relevance metadata")
    signals_cmd.add_argument("--limit", type=int, default=30)
    signals_cmd.add_argument("--niche", type=str, default=None, help="Optional niche filter")

    create_order_cmd = subparsers.add_parser("create-order", help="Create a new paid order")
    create_order_cmd.add_argument("--offer-id", type=int, required=True, help="Offer id")
    create_order_cmd.add_argument("--client-name", type=str, required=True, help="Client name")
    create_order_cmd.add_argument("--intake-file", type=str, default=None, help="Optional JSON file with intake payload")
    create_order_cmd.add_argument("--status", type=str, default="new", help="Initial order status")

    update_lead_status_cmd = subparsers.add_parser("update-lead-status", help="Update lead lifecycle status")
    update_lead_status_cmd.add_argument("--id", type=int, required=True, help="Lead id")
    update_lead_status_cmd.add_argument("--status", type=str, required=True, help="Lead status")

    update_campaign_status_cmd = subparsers.add_parser("update-campaign-status", help="Update campaign status")
    update_campaign_status_cmd.add_argument("--id", type=int, required=True, help="Campaign id")
    update_campaign_status_cmd.add_argument("--status", type=str, required=True, help="Campaign status")

    update_order_status_cmd = subparsers.add_parser("update-order-status", help="Update order status")
    update_order_status_cmd.add_argument("--id", type=int, required=True, help="Order id")
    update_order_status_cmd.add_argument("--status", type=str, required=True, help="Order status")

    fulfillment_cmd = subparsers.add_parser("run-fulfillment", help="Run Fulfillment Assembly workflow")
    fulfillment_cmd.add_argument("--order-id", type=int, default=None, help="Order id")
    fulfillment_cmd.add_argument("--artifact-type", type=str, default=None, help="Delivery artifact type (default from env)")
    fulfillment_cmd.add_argument("--skip-persist", action="store_true", help="Skip deliverable/learning DB writes")

    dashboard_cmd = subparsers.add_parser("dashboard", help="Show operator dashboard snapshot")
    dashboard_cmd.add_argument("--window-days", type=int, default=None, help="Metrics lookback window")

    weekly_pack_cmd = subparsers.add_parser("weekly-pack", help="Build productized weekly sellable pack")
    weekly_pack_cmd.add_argument("--window-days", type=int, default=None, help="Lookback window")
    weekly_pack_cmd.add_argument("--niche", type=str, default=None, help="Optional niche filter")
    weekly_pack_cmd.add_argument("--top-n", type=int, default=3, help="Number of opportunities (max 5)")
    weekly_pack_cmd.add_argument("--output-file", type=str, default=None, help="Optional markdown output path")

    notify_test_cmd = subparsers.add_parser("notify-test", help="Send a test ops webhook notification")
    notify_test_cmd.add_argument("--event-type", type=str, default="ops.manual_test")
    notify_test_cmd.add_argument("--message", type=str, default="Manual test notification from AI Drill")

    improve_cmd = subparsers.add_parser("run-improvement", help="Run improvement loop workflow")
    improve_cmd.add_argument("--window-days", type=int, default=None, help="Metrics/eval lookback window")
    improve_cmd.add_argument("--skip-persist", action="store_true", help="Skip prompt promotion writes")
    improve_cmd.add_argument("--auto-rollback", action="store_const", const=True, default=None, dest="auto_rollback")
    improve_cmd.add_argument("--no-auto-rollback", action="store_const", const=False, dest="auto_rollback")

    rollback_cmd = subparsers.add_parser("rollback-prompt", help="Rollback active prompt version")
    rollback_cmd.add_argument("--prompt-key", type=str, required=True, help="Prompt key to rollback")
    rollback_cmd.add_argument("--to-version-id", type=int, default=None, help="Target prompt_version id")
    rollback_cmd.add_argument("--reason", type=str, default="manual rollback from CLI")

    events_cmd = subparsers.add_parser("promotion-events", help="Show prompt promotion event logs")
    events_cmd.add_argument("--prompt-key", type=str, default=None, help="Optional prompt key filter")
    events_cmd.add_argument("--limit", type=int, default=20)

    args = parser.parse_args()
    settings = get_settings()
    repo = OpportunityRepository(settings)

    if args.command == "init-db":
        apply_schema(settings)
        print("Schema applied.")
        return

    if args.command == "run-discovery":
        seed_signals = None
        if args.seed_file:
            seed_signals = json.loads(Path(args.seed_file).read_text(encoding="utf-8"))
        result = run_hole_discovery_workflow(
            settings=settings,
            niche=args.niche,
            max_signals=args.max_signals,
            seed_signals=seed_signals,
            strict_live_mode=args.strict_live_mode,
            skip_persist=args.skip_persist,
        )
        print(json.dumps({
            "niche": result["niche"],
            "scout_report": result["scout_report"],
            "synthesizer_report": result["synthesizer_report"],
            "judge_report": result["judge_report"],
            "opportunities": [{"title": i["title"], "score": i["total_score"]} for i in result["opportunities"][:5]],
            "persisted_ids": result["persisted_opportunity_ids"],
            "deduped_existing_ids": result.get("deduped_existing_opportunity_ids", []),
            "warnings": result["warnings"],
            "notification": result.get("notification"),
        }, ensure_ascii=False, indent=2))
        return

    if args.command == "probe-scout":
        resolved_niche = args.niche or settings.default_niche
        resolved_max_signals = max(1, min(args.max_signals, 500))
        strict_live_mode = settings.scout_strict_live_mode if args.strict_live_mode is None else args.strict_live_mode
        scout = build_scout_agent(
            use_live_sources=settings.scout_use_live_sources,
            strict_live_mode=strict_live_mode,
            timeout_seconds=settings.scout_http_timeout_seconds,
            adapter_config=settings.scout_adapter_config,
        )
        signals = scout.collect(niche=resolved_niche, max_signals=resolved_max_signals)
        report = scout.last_collection_report
        diagnostics = report.get("adapter_diagnostics", [])
        print(json.dumps({
            "niche": resolved_niche,
            "signal_count": len(signals),
            "source_type_breakdown": scout_source_breakdown(signals),
            "collection_mode": report.get("collection_mode"),
            "strict_live_mode": report.get("strict_live_mode"),
            "adapter_retries": report.get("adapter_retries"),
            "retry_backoff_seconds": report.get("retry_backoff_seconds"),
            "adapter_success_count": report.get("adapter_success_count"),
            "adapter_failure_count": report.get("adapter_failure_count"),
            "adapter_empty_count": report.get("adapter_empty_count"),
            "min_relevance_score": report.get("min_relevance_score"),
            "candidate_signal_count": report.get("candidate_signal_count"),
            "filtered_out_count": report.get("filtered_out_count"),
            "kept_signal_count": report.get("kept_signal_count"),
            "avg_relevance_score": report.get("avg_relevance_score"),
            "top_relevance_score": report.get("top_relevance_score"),
            "adapter_diagnostics": diagnostics,
            "recommendations": _build_probe_recommendations(
                diagnostics=diagnostics,
                signal_count=len(signals),
                strict_live_mode=strict_live_mode,
                filtered_out_count=int(report.get("filtered_out_count", 0)),
                candidate_signal_count=int(report.get("candidate_signal_count", 0)),
            ),
            "sample_titles": [item.get("title") for item in signals[:5]],
        }, ensure_ascii=False, indent=2))
        return

    if args.command == "review":
        try:
            pending = repo.list_pending_opportunities(limit=args.limit)
        except DatabaseUnavailableError as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
            return
        print(json.dumps({"pending": pending}, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "approve":
        try:
            updated = repo.approve_opportunity(args.id)
        except DatabaseUnavailableError as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
            return
        print(json.dumps({"updated": updated}, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "approved":
        try:
            approved = repo.list_approved_opportunities(limit=args.limit)
        except DatabaseUnavailableError as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
            return
        print(json.dumps({"approved": approved}, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "run-offer-forge":
        result = run_offer_forge_workflow(
            settings=settings,
            opportunity_id=args.opportunity_id,
            channel=args.channel,
            skip_persist=args.skip_persist,
        )
        print(json.dumps({
            "opportunity": {
                "id": result.get("opportunity", {}).get("id"),
                "title": result.get("opportunity", {}).get("title"),
            },
            "offer_name": result.get("offer_draft", {}).get("offer_name"),
            "channel": result.get("outreach_asset", {}).get("channel"),
            "offer_eval_score": result.get("offer_eval", {}).get("score"),
            "offer_eval_source": result.get("offer_eval", {}).get("source"),
            "persisted_offer_id": result.get("persisted_offer_id"),
            "persisted_campaign_id": result.get("persisted_campaign_id"),
            "persisted_lead_id": result.get("persisted_lead_id"),
            "persisted_eval_result_id": result.get("persisted_eval_result_id"),
            "warnings": result.get("warnings", []),
            "notification": result.get("notification"),
        }, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "orders":
        try:
            items = repo.list_orders(limit=args.limit)
        except DatabaseUnavailableError as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
            return
        print(json.dumps({"orders": items}, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "leads":
        try:
            items = repo.list_leads(limit=args.limit)
        except DatabaseUnavailableError as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
            return
        print(json.dumps({"leads": items}, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "signals":
        try:
            items = repo.list_signal_items(limit=args.limit, niche=args.niche)
        except DatabaseUnavailableError as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
            return
        print(json.dumps({"signals": items}, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "create-order":
        intake_payload = {
            "primary_decision": "Prioritize weekly execution actions",
            "desired_outcome": "Receive an operator-ready action report",
            "urgency": "medium",
            "priority_signals": [],
            "constraints": [],
            "notes": "",
        }
        if args.intake_file:
            intake_payload = json.loads(Path(args.intake_file).read_text(encoding="utf-8"))
        try:
            created = repo.create_order(
                offer_id=args.offer_id,
                client_name=args.client_name,
                intake_payload=intake_payload,
                status=args.status,
            )
        except DatabaseUnavailableError as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
            return
        print(json.dumps({"order": created}, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "update-lead-status":
        try:
            updated = repo.update_lead_status(lead_id=args.id, status=args.status)
        except DatabaseUnavailableError as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
            return
        print(json.dumps({"updated": updated}, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "update-campaign-status":
        try:
            updated = repo.update_campaign_status(campaign_id=args.id, status=args.status)
        except DatabaseUnavailableError as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
            return
        print(json.dumps({"updated": updated}, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "update-order-status":
        try:
            updated = repo.update_order_status(order_id=args.id, status=args.status)
        except DatabaseUnavailableError as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
            return
        print(json.dumps({"updated": updated}, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "run-fulfillment":
        result = run_fulfillment_assembly_workflow(
            settings=settings,
            order_id=args.order_id,
            artifact_type=args.artifact_type,
            skip_persist=args.skip_persist,
        )
        print(json.dumps({
            "order": {
                "id": result.get("order", {}).get("id"),
                "client_name": result.get("order", {}).get("client_name"),
            },
            "artifact_type": result.get("delivery_artifact", {}).get("artifact_type"),
            "artifact_title": result.get("delivery_artifact", {}).get("title"),
            "delivery_eval_score": result.get("delivery_eval", {}).get("score"),
            "delivery_eval_source": result.get("delivery_eval", {}).get("source"),
            "learning_prompt_key": result.get("learning_asset", {}).get("prompt_key"),
            "persisted_deliverable_id": result.get("persisted_deliverable_id"),
            "persisted_delivery_eval_result_id": result.get("persisted_delivery_eval_result_id"),
            "persisted_prompt_version_id": result.get("persisted_prompt_version_id"),
            "persisted_eval_result_id": result.get("persisted_eval_result_id"),
            "warnings": result.get("warnings", []),
            "notification": result.get("notification"),
        }, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "dashboard":
        window_days = args.window_days or settings.dashboard_default_window_days
        window_days = max(1, min(window_days, 90))
        try:
            snapshot = build_dashboard_snapshot(repository=repo, window_days=window_days)
        except DatabaseUnavailableError as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
            return
        print(json.dumps(snapshot, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "weekly-pack":
        window_days = args.window_days or settings.dashboard_default_window_days
        window_days = max(1, min(window_days, 90))
        top_n = max(1, min(args.top_n, 5))
        try:
            report = build_weekly_sellable_pack(
                repository=repo,
                window_days=window_days,
                niche=args.niche,
                top_n=top_n,
            )
        except DatabaseUnavailableError as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
            return
        if args.output_file:
            Path(args.output_file).write_text(report.get("markdown", ""), encoding="utf-8")
        print(
            json.dumps(
                {
                    "generated_at": report.get("generated_at"),
                    "window_days": report.get("window_days"),
                    "niche": report.get("niche"),
                    "top_count": len(report.get("top_opportunities", [])),
                    "top_titles": [item.get("title") for item in report.get("top_opportunities", [])],
                    "output_file": args.output_file,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    if args.command == "notify-test":
        result = notify_event(settings=settings, event_type=args.event_type, payload={"message": args.message})
        print(json.dumps({"notification": result}, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "run-improvement":
        result = run_improvement_loop_workflow(
            settings=settings,
            window_days=args.window_days,
            skip_persist=args.skip_persist,
            auto_rollback=args.auto_rollback,
        )
        print(json.dumps({
            "window_days": result.get("window_days"),
            "recommendation_count": len(result.get("promotion_recommendations", [])),
            "rejected_count": len(result.get("rejected_promotions", [])),
            "applied_count": len(result.get("applied_promotions", [])),
            "rollback_candidate_count": len(result.get("rollback_candidates", [])),
            "rollback_applied_count": len(result.get("applied_rollbacks", [])),
            "model_summary": result.get("model_summary", ""),
            "warnings": result.get("warnings", []),
            "notification": result.get("notification"),
        }, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "rollback-prompt":
        try:
            restored = repo.rollback_prompt_promotion(
                prompt_key=args.prompt_key,
                to_prompt_version_id=args.to_version_id,
                reason=args.reason,
            )
        except DatabaseUnavailableError as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
            return
        print(json.dumps({"item": restored}, ensure_ascii=False, indent=2, default=str))
        return

    if args.command == "promotion-events":
        limit = max(1, min(args.limit, 200))
        try:
            items = repo.list_prompt_promotion_events(prompt_key=args.prompt_key, limit=limit)
        except DatabaseUnavailableError as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
            return
        print(json.dumps({"items": items}, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
