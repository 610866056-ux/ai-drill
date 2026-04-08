import argparse
import json

from packages.config.settings import get_settings
from packages.db.repository import DatabaseUnavailableError, OpportunityRepository
from packages.db.schema import apply_schema
from packages.graph.hole_discovery import run_hole_discovery_workflow


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Drill operator console CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init-db", help="Apply minimal MVP schema")

    run_cmd = subparsers.add_parser("run-discovery", help="Run the hole discovery workflow")
    run_cmd.add_argument("--niche", type=str, default=None, help="Override niche for this run")
    run_cmd.add_argument("--max-signals", type=int, default=None, help="Maximum raw signals to ingest")
    run_cmd.add_argument("--skip-persist", action="store_true", help="Skip database writes")

    review_cmd = subparsers.add_parser("review", help="Show pending opportunities for human approval")
    review_cmd.add_argument("--limit", type=int, default=10)

    approve_cmd = subparsers.add_parser("approve", help="Approve one opportunity")
    approve_cmd.add_argument("--id", type=int, required=True, help="Opportunity id")

    args = parser.parse_args()
    settings = get_settings()
    repo = OpportunityRepository(settings)

    if args.command == "init-db":
        apply_schema(settings)
        print("Schema applied.")
        return

    if args.command == "run-discovery":
        result = run_hole_discovery_workflow(
            settings=settings,
            niche=args.niche,
            max_signals=args.max_signals,
            skip_persist=args.skip_persist,
        )
        print(
            json.dumps(
                {
                    "niche": result["niche"],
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


if __name__ == "__main__":
    main()
