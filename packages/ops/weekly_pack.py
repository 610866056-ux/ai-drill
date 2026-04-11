from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from packages.db.repository import OpportunityRepository


def build_weekly_sellable_pack(
    repository: OpportunityRepository,
    window_days: int = 7,
    niche: str | None = None,
    top_n: int = 3,
) -> dict[str, Any]:
    resolved_top_n = max(1, min(top_n, 5))
    candidates = repository.list_weekly_pack_candidates(
        window_days=window_days,
        niche=niche,
        limit=resolved_top_n,
    )

    top_items: list[dict[str, Any]] = []
    for idx, item in enumerate(candidates[:resolved_top_n], start=1):
        cluster_key = str(item.get("cluster_key") or "general")
        score_components = item.get("score_components") or {}
        evidence_links = _extract_evidence_links(item.get("cluster_evidence"))
        recommended_actions = _recommended_actions(cluster_key=cluster_key)
        execution_asset = _execution_asset(cluster_key=cluster_key, title=str(item.get("title") or "Opportunity"))
        top_items.append(
            {
                "rank": idx,
                "opportunity_id": int(item.get("id") or 0),
                "title": str(item.get("title") or ""),
                "niche": str(item.get("niche") or ""),
                "status": str(item.get("status") or ""),
                "score_total": _to_float(item.get("score_total")),
                "pain_statement": str(item.get("pain_statement") or ""),
                "promise": str(item.get("promise") or ""),
                "evidence_links": evidence_links,
                "risk": _risk_from_score_components(score_components),
                "recommended_actions": recommended_actions,
                "execution_asset": execution_asset,
            }
        )

    resolved_niche = niche or (top_items[0]["niche"] if top_items else "all niches")
    generated_at = datetime.now(UTC).isoformat()
    markdown = _render_markdown(
        generated_at=generated_at,
        niche=resolved_niche,
        items=top_items,
        window_days=window_days,
    )
    return {
        "generated_at": generated_at,
        "window_days": window_days,
        "niche": resolved_niche,
        "top_opportunities": top_items,
        "markdown": markdown,
    }


def _to_float(value: Any) -> float:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (int, float)):
        return float(value)
    try:
        return float(value)
    except Exception:
        return 0.0


def _extract_evidence_links(raw_evidence: Any) -> list[dict[str, str]]:
    if not isinstance(raw_evidence, list):
        return []
    links: list[dict[str, str]] = []
    for item in raw_evidence[:5]:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        if not url:
            continue
        links.append(
            {
                "title": str(item.get("title") or "evidence"),
                "url": url,
                "snippet": str(item.get("snippet") or "")[:180],
            }
        )
    return links


def _risk_from_score_components(score_components: dict[str, Any]) -> str:
    urgency = _to_float(score_components.get("urgency", 0.0))
    willingness = _to_float(score_components.get("willingness_to_pay", 0.0))
    simplicity = _to_float(score_components.get("delivery_simplicity", 0.0))

    if urgency < 20:
        return "Urgency signal is weak. Validate urgency through 3 direct prospect calls before scaling."
    if willingness < 20:
        return "Willingness-to-pay signal is weak. Run a paid diagnostic test before committing full delivery."
    if simplicity < 60:
        return "Delivery complexity risk is medium. Scope a narrow pilot and lock exclusions."
    return "Primary risk is execution speed. Keep scope tight and enforce a 7-day delivery SLA."


def _recommended_actions(cluster_key: str) -> list[str]:
    key = cluster_key.lower()
    if "pricing" in key:
        return [
            "Publish a 3-tier pricing map tied to outcomes.",
            "Add one-page FAQ explaining package boundaries.",
            "Run a paid diagnostic to pre-qualify budget-fit leads.",
        ]
    if "response" in key or "latency" in key:
        return [
            "Define review response SLA by severity level.",
            "Assign explicit owner for first-response within 24h.",
            "Deploy escalation template for high-risk complaints.",
        ]
    if "manual" in key or "ops" in key or "competitive" in key:
        return [
            "Replace spreadsheet tracking with one weekly intelligence board.",
            "Standardize competitor-watch checklist and cadence.",
            "Set trigger rules for urgent complaint categories.",
        ]
    return [
        "Ship a 7-day diagnostic sprint with a hard scope.",
        "Convert the top recurring pain into a reusable template.",
        "Track adoption with a weekly action scorecard.",
    ]


def _execution_asset(cluster_key: str, title: str) -> dict[str, str]:
    key = cluster_key.lower()
    if "pricing" in key:
        content = (
            "Pricing Clarification Script\n"
            "1) Identify desired outcome.\n"
            "2) Map outcome to tier.\n"
            "3) Clarify exclusions and timeline.\n"
            "4) End with paid diagnostic CTA."
        )
        return {"asset_type": "sales_script", "title": f"{title} - Pricing Clarification Script", "content": content}
    if "response" in key or "latency" in key:
        content = (
            "Review Response SLA Matrix\n"
            "- Severity A: respond within 2h\n"
            "- Severity B: respond within 8h\n"
            "- Severity C: respond within 24h\n"
            "Owner + backup owner required per channel."
        )
        return {"asset_type": "ops_sop", "title": f"{title} - Response SLA Matrix", "content": content}
    content = (
        "Weekly Intelligence Board Template\n"
        "- Top 5 complaints\n"
        "- Competitor move summary\n"
        "- Decision owner\n"
        "- Next 3 actions"
    )
    return {"asset_type": "template", "title": f"{title} - Intelligence Board Template", "content": content}


def _render_markdown(
    generated_at: str,
    niche: str,
    items: list[dict[str, Any]],
    window_days: int,
) -> str:
    lines = [
        "# Weekly High-Value Opportunity Pack",
        "",
        f"- Generated at: {generated_at}",
        f"- Niche: {niche}",
        f"- Lookback window: {window_days} days",
        "",
    ]
    if not items:
        lines.extend(
            [
                "No qualified opportunities found in this window.",
                "",
                "Recommendation: widen niche keywords or reduce scout relevance threshold.",
            ]
        )
        return "\n".join(lines)

    for item in items:
        lines.extend(
            [
                f"## {item['rank']}. {item['title']} (score {item['score_total']})",
                "",
                f"Pain: {item['pain_statement']}",
                f"Promise: {item['promise']}",
                f"Risk: {item['risk']}",
                "",
                "Evidence Links:",
            ]
        )
        evidence_links = item.get("evidence_links", [])
        if evidence_links:
            for link in evidence_links[:3]:
                lines.append(f"- [{link['title']}]({link['url']}) - {link['snippet']}")
        else:
            lines.append("- No direct evidence links captured for this cluster in current window.")
        lines.extend(["", "Recommended Actions:"])
        for action in item.get("recommended_actions", []):
            lines.append(f"- {action}")
        asset = item.get("execution_asset", {})
        lines.extend(
            [
                "",
                f"Execution Asset ({asset.get('asset_type', 'template')}): {asset.get('title', '')}",
                "```text",
                str(asset.get("content", "")),
                "```",
                "",
            ]
        )

    return "\n".join(lines)
