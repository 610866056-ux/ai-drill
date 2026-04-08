from datetime import UTC, datetime
from pathlib import Path
from typing import Any


_TEMPLATE_PATH = Path(__file__).resolve().parent / "templates" / "weekly_market_hole_brief.md"


def build_weekly_market_hole_brief(niche: str, opportunities: list[dict[str, Any]]) -> str:
    template = _TEMPLATE_PATH.read_text(encoding="utf-8")
    generated_at = datetime.now(UTC).isoformat()

    top = opportunities[:3]
    top_complaints = _as_bullets(
        [f"{item['pain_statement']} (score {item['total_score']})" for item in top],
        fallback="No validated complaints yet.",
    )
    competitor_moves = _as_bullets(
        [f"Competitors are likely addressing: {item['title']}" for item in top],
        fallback="No competitor motion captured yet.",
    )
    message_gaps = _as_bullets(
        [f"Current messaging under-specifies certainty around: {item['title']}" for item in top],
        fallback="No message gaps identified yet.",
    )
    pricing_frictions = _as_bullets(
        [
            f"Price confusion indicated by cluster: {item['title']}"
            for item in top
            if "pricing" in item["title"].lower() or "price" in item["pain_statement"].lower()
        ],
        fallback="No explicit pricing friction in this batch.",
    )
    recommended_actions = _as_bullets(
        [
            f"Launch a low-ticket diagnostic for '{item['title']}'."
            for item in top
        ],
        fallback="No actions generated.",
    )

    execution_asset = (
        "Template: Review Response Triage Matrix\n"
        "1) classify complaint urgency\n"
        "2) map ownership\n"
        "3) publish response SLA"
    )

    return template.format(
        generated_at=generated_at,
        niche=niche,
        top_complaints=top_complaints,
        competitor_moves=competitor_moves,
        message_gaps=message_gaps,
        pricing_frictions=pricing_frictions,
        recommended_actions=recommended_actions,
        execution_asset=execution_asset,
    )


def _as_bullets(items: list[str], fallback: str) -> str:
    if not items:
        return f"- {fallback}"
    return "\n".join(f"- {item}" for item in items)
