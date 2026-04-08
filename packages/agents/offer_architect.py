from typing import Any

from packages.agents.models import OfferDraft, PricingTier


class OfferArchitectAgent:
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
        return draft.model_dump(mode="json")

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
