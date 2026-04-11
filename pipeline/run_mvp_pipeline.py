import argparse
import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from packages.config.settings import get_settings
from packages.db.repository import DatabaseUnavailableError, OpportunityRepository
from packages.graph.fulfillment_assembly import run_fulfillment_assembly_workflow
from packages.graph.hole_discovery import run_hole_discovery_workflow
from packages.graph.improvement_loop import run_improvement_loop_workflow
from packages.graph.offer_forge import run_offer_forge_workflow


def _build_default_intake() -> dict[str, Any]:
    return {
        "primary_decision": "Prioritize weekly execution actions",
        "desired_outcome": "Receive an operator-ready action report",
        "urgency": "medium",
        "priority_signals": [],
        "constraints": [],
        "notes": "",
    }


def run_pipeline(
    niche: str | None,
    max_signals: int | None,
    strict_live_mode: bool | None,
    channel: str | None,
    client_name: str,
    window_days: int | None,
    auto_rollback: bool | None,
) -> dict[str, Any]:
    settings = get_settings()
    repo = OpportunityRepository(settings)

    discovery = run_hole_discovery_workflow(
        settings=settings,
        niche=niche,
        max_signals=max_signals,
        strict_live_mode=strict_live_mode,
        skip_persist=False,
    )
    if discovery.get("warnings"):
        print(json.dumps({"stage": "discovery_warnings", "warnings": discovery["warnings"]}, ensure_ascii=False))

    persisted_ids = discovery.get("persisted_opportunity_ids", [])
    deduped_existing_ids = discovery.get("deduped_existing_opportunity_ids", [])
    if persisted_ids:
        opportunity_id = int(persisted_ids[0])
    elif deduped_existing_ids:
        opportunity_id = int(deduped_existing_ids[0])
    else:
        pending = repo.list_pending_opportunities(limit=1)
        if not pending:
            raise RuntimeError("No pending opportunities after discovery. Cannot continue pipeline.")
        opportunity_id = int(pending[0]["id"])

    approved = repo.approve_opportunity(opportunity_id)
    if not approved:
        raise RuntimeError(f"Failed to approve opportunity {opportunity_id}.")

    offer_forge = run_offer_forge_workflow(
        settings=settings,
        opportunity_id=opportunity_id,
        channel=channel,
        skip_persist=False,
    )
    offer_id = offer_forge.get("persisted_offer_id")
    if not offer_id:
        raise RuntimeError("Offer Forge did not persist offer_id. Cannot continue pipeline.")

    order = repo.create_order(
        offer_id=int(offer_id),
        client_name=client_name,
        intake_payload=_build_default_intake(),
        status="new",
    )
    order_id = int(order["id"])

    fulfillment = run_fulfillment_assembly_workflow(
        settings=settings,
        order_id=order_id,
        skip_persist=False,
    )

    improvement = run_improvement_loop_workflow(
        settings=settings,
        window_days=window_days,
        skip_persist=False,
        auto_rollback=auto_rollback,
    )
    discovery_opportunities = discovery.get("opportunities", []) or []
    top_discovery = discovery_opportunities[0] if discovery_opportunities else {}

    return {
        "pipeline_ids": {
            "opportunity_id": opportunity_id,
            "offer_id": offer_id,
            "campaign_id": offer_forge.get("persisted_campaign_id"),
            "lead_id": offer_forge.get("persisted_lead_id"),
            "order_id": order_id,
            "deliverable_id": fulfillment.get("persisted_deliverable_id"),
            "prompt_version_id": fulfillment.get("persisted_prompt_version_id"),
            "eval_result_id": fulfillment.get("persisted_eval_result_id"),
        },
        "stage_summaries": {
            "discovery": {
                "collection_mode": discovery.get("scout_report", {}).get("collection_mode"),
                "ranked_count": len(discovery_opportunities),
                "top_title": top_discovery.get("title"),
                "deduped_existing_count": len(discovery.get("deduped_existing_opportunity_ids", [])),
            },
            "offer_forge": {
                "offer_name": offer_forge.get("offer_draft", {}).get("offer_name"),
                "channel": offer_forge.get("outreach_asset", {}).get("channel"),
                "offer_eval_score": offer_forge.get("offer_eval", {}).get("score"),
                "offer_eval_source": offer_forge.get("offer_eval", {}).get("source"),
            },
            "fulfillment": {
                "artifact_type": fulfillment.get("delivery_artifact", {}).get("artifact_type"),
                "artifact_title": fulfillment.get("delivery_artifact", {}).get("title"),
                "delivery_eval_score": fulfillment.get("delivery_eval", {}).get("score"),
                "delivery_eval_source": fulfillment.get("delivery_eval", {}).get("source"),
            },
            "improvement": {
                "recommendation_count": len(improvement.get("promotion_recommendations", [])),
                "applied_count": len(improvement.get("applied_promotions", [])),
                "rollback_candidate_count": len(improvement.get("rollback_candidates", [])),
                "rollback_applied_count": len(improvement.get("applied_rollbacks", [])),
            },
        },
        "warnings": {
            "discovery": discovery.get("warnings", []),
            "offer_forge": offer_forge.get("warnings", []),
            "fulfillment": fulfillment.get("warnings", []),
            "improvement": improvement.get("warnings", []),
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run end-to-end AI Drill MVP pipeline with automatic id chaining.")
    parser.add_argument("--niche", type=str, default=None, help="Override niche for discovery.")
    parser.add_argument("--max-signals", type=int, default=None, help="Maximum discovery signals.")
    parser.add_argument("--strict-live", action="store_const", const=True, default=None, dest="strict_live_mode")
    parser.add_argument("--allow-fallback", action="store_const", const=False, dest="strict_live_mode")
    parser.add_argument("--channel", type=str, default=None, help="Outreach channel override.")
    parser.add_argument("--client-name", type=str, default="Demo Client", help="Client name for created order.")
    parser.add_argument("--window-days", type=int, default=None, help="Improvement lookback window.")
    parser.add_argument("--auto-rollback", action="store_const", const=True, default=None, dest="auto_rollback")
    parser.add_argument("--no-auto-rollback", action="store_const", const=False, dest="auto_rollback")
    args = parser.parse_args()

    try:
        result = run_pipeline(
            niche=args.niche,
            max_signals=args.max_signals,
            strict_live_mode=args.strict_live_mode,
            channel=args.channel,
            client_name=args.client_name,
            window_days=args.window_days,
            auto_rollback=args.auto_rollback,
        )
    except DatabaseUnavailableError as exc:
        print(json.dumps({"error": f"Database unavailable: {exc}"}, ensure_ascii=False, indent=2))
        raise SystemExit(1)
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False, indent=2))
        raise SystemExit(1)

    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
