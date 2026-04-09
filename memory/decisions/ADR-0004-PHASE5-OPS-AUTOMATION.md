# ADR-0004: Phase 5 Ops Automation and Dashboard Strategy

## Status
Accepted (2026-04-09)

## Context
After discovery, offer, and fulfillment workflows became runnable, the system needed lightweight operational visibility and external notifications without introducing heavy infrastructure.

## Decision
1. Add an ops dashboard snapshot endpoint/CLI command backed by repository SQL aggregations.
2. Compute conversion proxies only from currently modeled tables and explicitly surface data gaps for unsupported metrics.
3. Add optional webhook notifications at workflow completion points with per-workflow feature toggles.
4. Keep notification transport provider-agnostic (generic webhook) to avoid locking into one channel too early.
5. Provide n8n schedule templates for Offer Forge and Fulfillment Assembly to enable no-code orchestration.

## Consequences
### Positive
- Operators get immediate visibility into pipeline and activity health.
- Notification hooks enable external monitoring and alerting.
- n8n templates reduce manual run burden for repetitive operations.

### Tradeoffs
- Conversion metrics are proxies, not finance-grade KPIs.
- Webhook-only transport requires external tooling for Slack/Telegram fan-out.

## Follow-ups
- Add explicit revenue and lead-stage fields to support true conversion and MRR metrics.
- Introduce channel adapters (Slack/Telegram/email) behind the same notification interface.
- Add threshold-based alert rules (e.g., fulfillment backlog > N, delivery time > X hours).
