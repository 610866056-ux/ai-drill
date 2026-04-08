from typing import Any

from packages.agents.models import OutreachAsset, OutreachMessage


class OutreachAgent:
    def generate(self, offer_draft: dict[str, Any], channel: str = "email") -> dict[str, Any]:
        offer_name = offer_draft.get("offer_name", "Decision Clarity Sprint")
        icp = offer_draft.get("icp", "small operators with recurring decision friction")
        promise = offer_draft.get("promise", "Deliver operator-ready certainty fast.")
        cta = offer_draft.get("cta", "Book a diagnostic call")

        messages = [
            OutreachMessage(
                step="touch_1",
                timing="day_0",
                subject=f"{offer_name}: quick fit check",
                body=(
                    f"I noticed teams like yours ({icp}) often lose time on repeated decision bottlenecks. "
                    f"We run a focused sprint: {promise} If useful, {cta.lower()}."
                ),
            ),
            OutreachMessage(
                step="touch_2",
                timing="day_2",
                subject="2-minute context follow-up",
                body=(
                    "Sharing one practical angle: map your top weekly complaint themes and assign response SLAs. "
                    "If that is relevant, I can send a sample output from our sprint format."
                ),
            ),
            OutreachMessage(
                step="touch_3",
                timing="day_5",
                subject="should I close this loop?",
                body=(
                    "No pressure if this is bad timing. If decision clarity is still a priority, "
                    "reply with your top blocked decision and I will suggest a first-pass action map."
                ),
            ),
        ]

        outreach = OutreachAsset(
            opportunity_id=offer_draft.get("opportunity_id"),
            offer_name=offer_name,
            channel=channel,
            lead_profile=icp,
            personalization_tokens=["company_name", "recent_complaint_theme", "decision_owner_role"],
            messages=messages,
            follow_up_cadence=[item.timing for item in messages],
        )
        return outreach.model_dump(mode="json")
