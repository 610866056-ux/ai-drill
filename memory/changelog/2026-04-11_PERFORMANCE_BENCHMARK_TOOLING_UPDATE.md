# 2026-04-11 Performance Benchmark Tooling Update

## Summary
- Added a repeatable benchmark runner for end-to-end MVP performance and quality stability checks.

## What changed
- Added `scripts/perf_benchmark.py`.
- Added `perf-benchmark` target to `Makefile`.
- Updated `README.md` with benchmark commands and artifact locations.

## Benchmark outputs
- Per-run records: `perf_logs/run_<n>.json`
- Timestamped summary: `perf_logs/benchmark_summary_<timestamp>.json`
- Latest summary pointer: `perf_logs/benchmark_summary_latest.json`

## Metrics included
- Execution: runs completed, success count, failure count, success rate.
- Latency: avg, median, p50, p95, min, max.
- Quality signals:
  - discovery collection mode counts
  - offer eval source counts + heuristic fallback rate
  - delivery eval source counts + heuristic fallback rate
  - offer and delivery score ranges
  - warning-bearing run count

## Why this matters
- Provides a stable baseline for comparing performance after code/model/network changes.
- Reduces manual analysis by producing machine-readable summaries for each benchmark batch.
