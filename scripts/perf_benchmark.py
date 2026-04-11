import argparse
import json
import statistics
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pipeline.run_mvp_pipeline import run_pipeline


def _safe_mean(values: list[float]) -> float | None:
    if not values:
        return None
    return round(sum(values) / len(values), 2)


def _safe_median(values: list[float]) -> float | None:
    if not values:
        return None
    return round(float(statistics.median(values)), 2)


def _nearest_rank_percentile(values: list[float], percentile: int) -> float | None:
    if not values:
        return None
    if percentile <= 0:
        return round(min(values), 2)
    if percentile >= 100:
        return round(max(values), 2)
    sorted_values = sorted(values)
    rank = int((percentile / 100.0) * len(sorted_values) + 0.999999999)
    index = max(0, min(len(sorted_values) - 1, rank - 1))
    return round(sorted_values[index], 2)


def _safe_rate(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return round((numerator / denominator) * 100.0, 2)


def _count_by_key(items: list[str]) -> dict[str, int]:
    result: dict[str, int] = {}
    for item in items:
        key = item or "unknown"
        result[key] = result.get(key, 0) + 1
    return result


def _extract_stage_value(run_result: dict[str, Any], stage: str, key: str) -> Any:
    return (run_result.get("stage_summaries") or {}).get(stage, {}).get(key)


def _extract_warnings_count(run_result: dict[str, Any]) -> int:
    warnings = run_result.get("warnings") or {}
    count = 0
    for value in warnings.values():
        if isinstance(value, list) and value:
            count += 1
    return count


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Run MVP pipeline benchmark multiple times and output latency, success rate, and model fallback metrics."
        )
    )
    parser.add_argument("--runs", type=int, default=10, help="Number of benchmark runs")
    parser.add_argument("--client-prefix", type=str, default="Perf", help="Client name prefix for generated orders")
    parser.add_argument("--niche", type=str, default=None, help="Override niche for all runs")
    parser.add_argument("--max-signals", type=int, default=None, help="Override max signals for all runs")
    parser.add_argument("--strict-live", action="store_const", const=True, default=None, dest="strict_live_mode")
    parser.add_argument("--allow-fallback", action="store_const", const=False, dest="strict_live_mode")
    parser.add_argument("--channel", type=str, default=None, help="Outreach channel override")
    parser.add_argument("--window-days", type=int, default=None, help="Improvement loop lookback window")
    parser.add_argument("--auto-rollback", action="store_const", const=True, default=None, dest="auto_rollback")
    parser.add_argument("--no-auto-rollback", action="store_const", const=False, dest="auto_rollback")
    parser.add_argument("--sleep-seconds", type=float, default=0.0, help="Sleep interval between runs")
    parser.add_argument("--stop-on-error", action="store_true", help="Stop benchmark immediately on first failure")
    parser.add_argument("--output-dir", type=str, default="perf_logs", help="Directory for benchmark logs")
    args = parser.parse_args()

    total_runs = max(1, min(args.runs, 200))
    sleep_seconds = max(0.0, args.sleep_seconds)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    started_at = datetime.now(timezone.utc)
    run_records: list[dict[str, Any]] = []

    for i in range(1, total_runs + 1):
        client_name = f"{args.client_prefix}-{i}"
        print(f"[benchmark] run {i}/{total_runs} client={client_name}")

        run_started = time.perf_counter()
        record: dict[str, Any] = {
            "run_index": i,
            "client_name": client_name,
            "started_at_utc": datetime.now(timezone.utc).isoformat(),
        }

        try:
            result = run_pipeline(
                niche=args.niche,
                max_signals=args.max_signals,
                strict_live_mode=args.strict_live_mode,
                channel=args.channel,
                client_name=client_name,
                window_days=args.window_days,
                auto_rollback=args.auto_rollback,
            )
            elapsed_seconds = round(time.perf_counter() - run_started, 2)
            record.update({
                "status": "success",
                "elapsed_seconds": elapsed_seconds,
                "result": result,
            })
            print(f"[benchmark] run {i} success elapsed={elapsed_seconds}s")
        except Exception as exc:  # noqa: BLE001
            elapsed_seconds = round(time.perf_counter() - run_started, 2)
            record.update({
                "status": "failed",
                "elapsed_seconds": elapsed_seconds,
                "error": str(exc),
                "traceback": traceback.format_exc(),
            })
            print(f"[benchmark] run {i} failed elapsed={elapsed_seconds}s error={exc}")
            run_records.append(record)
            _write_json(output_dir / f"run_{i}.json", record)
            if args.stop_on_error:
                break
            if sleep_seconds > 0 and i < total_runs:
                time.sleep(sleep_seconds)
            continue

        run_records.append(record)
        _write_json(output_dir / f"run_{i}.json", record)
        if sleep_seconds > 0 and i < total_runs:
            time.sleep(sleep_seconds)

    completed_at = datetime.now(timezone.utc)
    successful = [r for r in run_records if r.get("status") == "success"]
    failed = [r for r in run_records if r.get("status") == "failed"]
    elapsed_values = [float(r["elapsed_seconds"]) for r in successful]

    collection_modes: list[str] = []
    offer_sources: list[str] = []
    delivery_sources: list[str] = []
    offer_scores: list[float] = []
    delivery_scores: list[float] = []
    warning_runs = 0

    for record in successful:
        result = record.get("result") or {}
        mode = _extract_stage_value(result, "discovery", "collection_mode")
        collection_modes.append(mode if isinstance(mode, str) else "unknown")

        offer_source = _extract_stage_value(result, "offer_forge", "offer_eval_source")
        if isinstance(offer_source, str):
            offer_sources.append(offer_source)

        delivery_source = _extract_stage_value(result, "fulfillment", "delivery_eval_source")
        if isinstance(delivery_source, str):
            delivery_sources.append(delivery_source)

        offer_score = _extract_stage_value(result, "offer_forge", "offer_eval_score")
        if isinstance(offer_score, (int, float)):
            offer_scores.append(float(offer_score))

        delivery_score = _extract_stage_value(result, "fulfillment", "delivery_eval_score")
        if isinstance(delivery_score, (int, float)):
            delivery_scores.append(float(delivery_score))

        if _extract_warnings_count(result) > 0:
            warning_runs += 1

    offer_source_counts = _count_by_key(offer_sources)
    delivery_source_counts = _count_by_key(delivery_sources)
    offer_heuristic_count = offer_source_counts.get("heuristic", 0)
    delivery_heuristic_count = delivery_source_counts.get("heuristic", 0)

    summary = {
        "started_at_utc": started_at.isoformat(),
        "completed_at_utc": completed_at.isoformat(),
        "config": {
            "runs_requested": total_runs,
            "client_prefix": args.client_prefix,
            "niche": args.niche,
            "max_signals": args.max_signals,
            "strict_live_mode": args.strict_live_mode,
            "channel": args.channel,
            "window_days": args.window_days,
            "auto_rollback": args.auto_rollback,
            "sleep_seconds": sleep_seconds,
            "stop_on_error": args.stop_on_error,
        },
        "execution": {
            "runs_completed": len(run_records),
            "success_count": len(successful),
            "failure_count": len(failed),
            "success_rate_pct": _safe_rate(len(successful), len(run_records)),
        },
        "latency_seconds": {
            "avg": _safe_mean(elapsed_values),
            "median": _safe_median(elapsed_values),
            "p50": _nearest_rank_percentile(elapsed_values, 50),
            "p95": _nearest_rank_percentile(elapsed_values, 95),
            "min": round(min(elapsed_values), 2) if elapsed_values else None,
            "max": round(max(elapsed_values), 2) if elapsed_values else None,
        },
        "quality": {
            "collection_mode_counts": _count_by_key(collection_modes),
            "offer_eval_source_counts": offer_source_counts,
            "delivery_eval_source_counts": delivery_source_counts,
            "offer_eval_model_fallback_rate_pct": _safe_rate(offer_heuristic_count, len(successful)),
            "delivery_eval_model_fallback_rate_pct": _safe_rate(delivery_heuristic_count, len(successful)),
            "offer_eval_score_avg": _safe_mean(offer_scores),
            "offer_eval_score_min": round(min(offer_scores), 2) if offer_scores else None,
            "offer_eval_score_max": round(max(offer_scores), 2) if offer_scores else None,
            "delivery_eval_score_avg": _safe_mean(delivery_scores),
            "delivery_eval_score_min": round(min(delivery_scores), 2) if delivery_scores else None,
            "delivery_eval_score_max": round(max(delivery_scores), 2) if delivery_scores else None,
            "runs_with_warnings": warning_runs,
        },
        "artifacts": {
            "run_records_dir": str(output_dir.resolve()),
            "failed_run_indexes": [r.get("run_index") for r in failed],
        },
    }

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    summary_path = output_dir / f"benchmark_summary_{timestamp}.json"
    latest_path = output_dir / "benchmark_summary_latest.json"
    _write_json(summary_path, summary)
    _write_json(latest_path, summary)

    print(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
    print(f"[benchmark] summary written: {summary_path}")
    print(f"[benchmark] latest summary: {latest_path}")


if __name__ == "__main__":
    main()
