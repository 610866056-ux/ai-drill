from typing import Any

from packages.agents.models import OutreachAsset, OutreachMessage
from packages.llm.json_utils import parse_json_dict
from packages.llm.router import LiteLLMRouter


class OutreachAgent:
    def __init__(self, router: LiteLLMRouter | None = None):
        self.router = router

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
        baseline = outreach.model_dump(mode="json")
        return self._model_enhance(baseline=baseline, offer_draft=offer_draft, channel=channel)

    def _model_enhance(self, baseline: dict[str, Any], offer_draft: dict[str, Any], channel: str) -> dict[str, Any]:
        if not self.router or not self.router.enabled:
            return baseline

        response = self.router.generate_text(
            system_prompt=(
                "You are a cold outreach strategist. Return valid JSON only, concise and practical."
            ),
            user_prompt=(
                "Improve outreach messages without changing intent.\n"
                f"Channel: {channel}\n"
                f"Offer draft: {offer_draft}\n"
                f"Baseline outreach: {baseline}\n\n"
                "Return JSON with optional keys:\n"
                "lead_profile (string), personalization_tokens (list), "
                "messages (list of step/timing/subject/body), follow_up_cadence (list).\n"
                "Do not use markdown fences."
            ),
            max_tokens=700,
            temperature=0.2,
        )
        if not response.get("ok"):
            return baseline

        payload = parse_json_dict(response.get("text", ""))
        if not payload:
            return baseline

        merged = dict(baseline)

        lead_profile = payload.get("lead_profile")
        if isinstance(lead_profile, str) and lead_profile.strip():
            merged["lead_profile"] = lead_profile.strip()

        tokens = payload.get("personalization_tokens")
        if isinstance(tokens, list):
            normalized_tokens = [str(item).strip() for item in tokens if str(item).strip()]
            if normalized_tokens:
                merged["personalization_tokens"] = normalized_tokens[:8]

        raw_messages = payload.get("messages")
        if isinstance(raw_messages, list) and raw_messages:
            normalized_messages: list[dict[str, str]] = []
            for row in raw_messages[:5]:
                if not isinstance(row, dict):
                    continue
                step = str(row.get("step", "")).strip()
                timing = str(row.get("timing", "")).strip()
                subject = str(row.get("subject", "")).strip()
                body = str(row.get("body", "")).strip()
                if step and timing and subject and body:
                    normalized_messages.append(
                        {
                            "step": step,
                            "timing": timing,
                            "subject": subject,
                            "body": body,
                        }
                    )
            if normalized_messages:
                merged["messages"] = normalized_messages
                merged["follow_up_cadence"] = [item["timing"] for item in normalized_messages]

        cadence = payload.get("follow_up_cadence")
        if isinstance(cadence, list):
            normalized_cadence = [str(item).strip() for item in cadence if str(item).strip()]
            if normalized_cadence:
                merged["follow_up_cadence"] = normalized_cadence[:8]

        try:
            validated = OutreachAsset(**merged)
            return validated.model_dump(mode="json")
        except Exception:
            return baseline
