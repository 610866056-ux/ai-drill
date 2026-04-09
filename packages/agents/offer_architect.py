from typing import Any

from packages.agents.models import OfferDraft, PricingTier
from packages.llm.json_utils import parse_json_dict
from packages.llm.router import LiteLLMRouter


class OfferArchitectAgent:
    def __init__(self, router: LiteLLMRouter | None = None):
        self.router = router

    def generate(self, opportunity: dict[str, Any], niche: str) -> dict[str, Any]:
        opportunity_id = opportunity.get("id")
        opportunity_title = opportunity.get("title", "Opportunity Sprint")
        pain_statement = opportunity.get("pain_statement", "")
        promise = opportunity.get("promise", "Deliver decision clarity with an operator-ready output pack.")

        offer_name = self._build_offer_name(opportunity_title)
        icp = self._derive_icp(niche=niche, pain_statement=pain_statement)
        use_case = self._derive_use_case(pain_statement)

        draft = OfferDraft(
            opportunity_id=opportunity_id,
            opportunity_title=opportunity_title,
            niche=niche,
            offer_name=offer_name,
            icp=icp,
            narrow_use_case=use_case,
            promise=promise,
            scope=(
                "Signal scan, pain cluster summary, recommended actions, and one ready-to-execute asset "
                "for weekly operator use."
            ),
            exclusions=(
                "No paid ad management, no CRM implementation, no custom BI dashboard in this package."
            ),
            cta="Book a 20-minute diagnostic to get your first decision-clarity sprint plan.",
            pricing_ladder=[
                PricingTier(
                    tier_name="Diagnostic",
                    price="$199",
                    outcome="One pain-cluster diagnosis with action map.",
                    delivery_time="48 hours",
                ),
                PricingTier(
                    tier_name="Sprint",
                    price="$1,500",
                    outcome="Full weekly market-hole brief + execution asset.",
                    delivery_time="7 days",
                ),
                PricingTier(
                    tier_name="Retainer",
                    price="$2,500/mo",
                    outcome="Continuous weekly intelligence + monthly optimization loop.",
                    delivery_time="Ongoing",
                ),
            ],
            landing_page_copy={
                "headline": f"Turn '{opportunity_title}' into weekly certainty.",
                "subheadline": (
                    "Stop guessing what to fix next. Get a ranked pain map, clear actions, and one "
                    "ready-to-use asset every week."
                ),
                "proof": pain_statement or "Built from repeated public signals and decision bottlenecks.",
                "cta": "Get the Diagnostic",
            },
            diagnostic_form=[
                {"question": "What decision is currently blocked most often?", "type": "short_text"},
                {"question": "How often does this issue appear each week?", "type": "single_choice"},
                {"question": "What does delay cost you today?", "type": "short_text"},
                {"question": "Which system currently holds this data?", "type": "short_text"},
            ],
            fulfillment_checklist=[
                "Confirm ICP and primary use case with operator.",
                "Collect baseline signals and current messaging artifacts.",
                "Generate ranked pain map and action stack.",
                "Draft execution asset and review with operator.",
                "Package final report and reuse template snippets.",
            ],
        )
        baseline = draft.model_dump(mode="json")
        return self._model_enhance(
            baseline=baseline,
            opportunity=opportunity,
            niche=niche,
        )

    def _build_offer_name(self, opportunity_title: str) -> str:
        base = opportunity_title.replace("Sprint for", "Sprint").strip()
        return base if base else "Decision Clarity Sprint"

    def _derive_icp(self, niche: str, pain_statement: str) -> str:
        text = f"{niche} {pain_statement}".lower()
        if "local" in text:
            return "Owner-led local businesses with 3-30 staff and inconsistent customer feedback handling."
        if "b2b" in text or "saas" in text:
            return "Small B2B product teams needing faster market-feedback decisions."
        return "Small operators with repeated decision bottlenecks and no weekly intelligence routine."

    def _derive_use_case(self, pain_statement: str) -> str:
        if "pricing" in pain_statement.lower():
            return "Clarify pricing decisions and package messaging to reduce quote friction."
        if "response" in pain_statement.lower() or "review" in pain_statement.lower():
            return "Build a repeatable complaint-response prioritization loop."
        return "Compress noisy market signals into one weekly decision packet."

    def _model_enhance(
        self,
        baseline: dict[str, Any],
        opportunity: dict[str, Any],
        niche: str,
    ) -> dict[str, Any]:
        if not self.router or not self.router.enabled:
            return baseline

        response = self.router.generate_text(
            system_prompt=(
                "You are a B2B productized-service architect. Return valid JSON only. "
                "Preserve concise language and pragmatic scope."
            ),
            user_prompt=(
                "Improve this offer draft while keeping fields practical and sellable.\n"
                f"Opportunity: {opportunity}\n"
                f"Niche: {niche}\n"
                f"Baseline draft: {baseline}\n\n"
                "Return JSON with optional keys:\n"
                "offer_name, icp, narrow_use_case, promise, scope, exclusions, cta,\n"
                "landing_page_copy (headline/subheadline/proof/cta),\n"
                "diagnostic_form (list of question/type),\n"
                "fulfillment_checklist (list of strings).\n"
                "Do not include markdown fences."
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
        for key in [
            "offer_name",
            "icp",
            "narrow_use_case",
            "promise",
            "scope",
            "exclusions",
            "cta",
        ]:
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                merged[key] = value.strip()

        landing = payload.get("landing_page_copy")
        if isinstance(landing, dict):
            current = dict(merged.get("landing_page_copy", {}))
            for key in ["headline", "subheadline", "proof", "cta"]:
                value = landing.get(key)
                if isinstance(value, str) and value.strip():
                    current[key] = value.strip()
            merged["landing_page_copy"] = current

        diagnostic_form = payload.get("diagnostic_form")
        if isinstance(diagnostic_form, list) and diagnostic_form:
            normalized: list[dict[str, str]] = []
            for row in diagnostic_form[:6]:
                if not isinstance(row, dict):
                    continue
                question = str(row.get("question", "")).strip()
                qtype = str(row.get("type", "short_text")).strip() or "short_text"
                if question:
                    normalized.append({"question": question, "type": qtype})
            if normalized:
                merged["diagnostic_form"] = normalized

        checklist = payload.get("fulfillment_checklist")
        if isinstance(checklist, list) and checklist:
            normalized_checklist = [str(item).strip() for item in checklist if str(item).strip()]
            if normalized_checklist:
                merged["fulfillment_checklist"] = normalized_checklist[:8]

        try:
            validated = OfferDraft(**merged)
            return validated.model_dump(mode="json")
        except Exception:
            return baseline
