import argparse
import json
from pathlib import Path

from packages.config.settings import get_settings
from packages.db.repository import DatabaseUnavailableError, OpportunityRepository
from packages.db.schema import apply_schema
from packages.graph.fulfillment_assembly import run_fulfillment_assembly_workflow
from packages.graph.hole_discovery import run_hole_discovery_workflow
from packages.graph.offer_forge import run_offer_forge_workflow


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Drill operator console CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init-db", help="Apply minimal MVP schema")

    run_cmd = subparsers.add_parser("run-discovery", help="Run the hole discovery workflow")
    run_cmd.add_argument("--niche", type=str, default=None, help="Override niche for this run")
    run_cmd.add_argument("--max-signals", type=int, default=None, help="Maximum raw signals to ingest")
    run_cmd.add_argument("--skip-persist", action="store_true", help="Skip database writes")
    run_cmd.add_argument(
        "--seed-file",
        type=str,
        default=None,
        help="Optional JSON file with a list of pre-collected signals",
    )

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

    create_order_cmd = subparsers.add_parser("create-order", help="Create a new paid order")
    create_order_cmd.add_argument("--offer-id", type=int, required=True, help="Offer id")
    create_order_cmd.add_argument("--client-name", type=str, required=True, help="Client name")
    create_order_cmd.add_argument(
        "--intake-file",
        type=str,
        default=None,
        help="Optional JSON file with intake payload",
    )
    create_order_cmd.add_argument("--status", type=str, default="new", help="Initial order status")

    fulfillment_cmd = subparsers.add_parser("run-fulfillment", help="Run Fulfillment Assembly workflow")
    fulfillment_cmd.add_argument("--order-id", type=int, default=None, help="Order id")
    fulfillment_cmd.add_argument(
        "--artifact-type",
        type=str,
        default=None,
        help="Delivery artifact type (default from env)",
    )
    fulfillment_cmd.add_argument("--skip-persist", action="store_true", help="Skip deliverable/learning DB writes")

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
            skip_persist=args.skip_persist,
        )
        print(
            json.dumps(
                {
                    "niche": result["niche"],
                    "scout_report": result["scout_report"],
                    "synthesizer_report": result["synthesizer_report"],
                    "judge_report": result["judge_report"],
                    "opportunities": [
                        {"title": item["title"], "score": item["total_score"]}
                        for item in result["opportunities"][:5]
                    ],
                    "persisted_ids": result["persisted_opportunity_ids"],
                    "warnings": result["warnings"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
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
        print(
            json.dumps(
                {
                    "opportunity": {
                        "id": result.get("opportunity", {}).get("id"),
                        "title": result.get("opportunity", {}).get("title"),
                    },
                    "offer_name": result.get("offer_draft", {}).get("offer_name"),
                    "channel": result.get("outreach_asset", {}).get("channel"),
                    "persisted_offer_id": result.get("persisted_offer_id"),
                    "persisted_campaign_id": result.get("persisted_campaign_id"),
                    "warnings": result.get("warnings", []),
                },
                ensure_ascii=False,
                indent=2,
                default=str,
            )
        )
        return

    if args.command == "orders":
        try:
            items = repo.list_orders(limit=args.limit)
        except DatabaseUnavailableError as exc:
            print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
            return
        print(json.dumps({"orders": items}, ensure_ascii=False, indent=2, default=str))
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

    if args.command == "run-fulfillment":
        result = run_fulfillment_assembly_workflow(
            settings=settings,
            order_id=args.order_id,
            artifact_type=args.artifact_type,
            skip_persist=args.skip_persist,
        )
        print(
            json.dumps(
                {
                    "order": {
                        "id": result.get("order", {}).get("id"),
                        "client_name": result.get("order", {}).get("client_name"),
                    },
                    "artifact_type": result.get("delivery_artifact", {}).get("artifact_type"),
                    "artifact_title": result.get("delivery_artifact", {}).get("title"),
                    "learning_prompt_key": result.get("learning_asset", {}).get("prompt_key"),
                    "persisted_deliverable_id": result.get("persisted_deliverable_id"),
                    "persisted_prompt_version_id": result.get("persisted_prompt_version_id"),
                    "persisted_eval_result_id": result.get("persisted_eval_result_id"),
                    "warnings": result.get("warnings", []),
                },
                ensure_ascii=False,
                indent=2,
                default=str,
            )
        )


if __name__ == "__main__":
    main()
