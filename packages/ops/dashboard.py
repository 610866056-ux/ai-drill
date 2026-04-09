from typing import Any

from packages.db.repository import OpportunityRepository


def _safe_rate(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return round((numerator / denominator) * 100, 2)


def build_dashboard_snapshot(repository: OpportunityRepository, window_days: int) -> dict[str, Any]:
    raw = repository.get_dashboard_snapshot(window_days=window_days)

    weekly = raw.get("weekly", {})
    pipeline = raw.get("pipeline", {})

    opportunities_found = int(weekly.get("opportunities_found", 0) or 0)
    opportunities_approved = int(weekly.get("opportunities_approved", 0) or 0)
    offers_created = int(weekly.get("offers_created", 0) or 0)
    orders_created = int(weekly.get("orders_created", 0) or 0)
    deliverables_created = int(weekly.get("deliverables_created", 0) or 0)
    prompt_versions_created = int(weekly.get("prompt_versions_created", 0) or 0)

    return {
        "window_days": window_days,
        "pipeline": pipeline,
        "weekly_kpis": {
            "opportunities_found": opportunities_found,
            "opportunities_approved": opportunities_approved,
            "offers_created": offers_created,
            "orders_created": orders_created,
            "deliverables_created": deliverables_created,
            "avg_delivery_hours": weekly.get("avg_delivery_hours"),
            "prompt_versions_created": prompt_versions_created,
        },
        "conversion_proxies": {
            "opportunity_approval_rate": _safe_rate(opportunities_approved, opportunities_found),
            "approved_to_offer_rate": _safe_rate(offers_created, opportunities_approved),
            "offer_to_order_rate": _safe_rate(orders_created, offers_created),
            "order_to_deliverable_rate": _safe_rate(deliverables_created, orders_created),
            "reusable_asset_yield": _safe_rate(prompt_versions_created, deliverables_created),
        },
        "data_gaps": [
            "MRR from follow-up offers is unavailable because recurring billing amounts are not yet modeled.",
            "Diagnostic conversion requires richer lead lifecycle states in current schema.",
        ],
    }
