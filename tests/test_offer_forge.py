import unittest
from unittest.mock import MagicMock, patch

from packages.agents.offer_architect import OfferArchitectAgent
from packages.agents.outreach import OutreachAgent
from packages.config.settings import Settings
from packages.graph import offer_forge


class OfferArchitectTests(unittest.TestCase):
    def test_generate_offer_draft_has_core_fields(self):
        agent = OfferArchitectAgent()
        draft = agent.generate(
            opportunity={
                "id": 10,
                "title": "Pricing and Packaging Confusion Sprint for local business customer-review intelligence",
                "pain_statement": "Buyers cannot map tiers to outcomes.",
                "promise": "Reduce pricing confusion in one week.",
            },
            niche="local business customer-review intelligence",
        )
        self.assertEqual(draft["opportunity_id"], 10)
        self.assertIn("offer_name", draft)
        self.assertGreaterEqual(len(draft["pricing_ladder"]), 3)
        self.assertIn("headline", draft["landing_page_copy"])

    def test_generate_offer_draft_uses_model_enhancement_when_available(self):
        class _RouterStub:
            enabled = True

            def generate_text(self, **kwargs):
                return {
                    "ok": True,
                    "text": (
                        '{"offer_name":"Clarity Sprint Pro","landing_page_copy":{"headline":"Ship certainty weekly"}}'
                    ),
                }

        agent = OfferArchitectAgent(router=_RouterStub())
        draft = agent.generate(
            opportunity={"id": 1, "title": "Pricing confusion sprint", "pain_statement": "pricing unclear"},
            niche="local business customer-review intelligence",
        )
        self.assertEqual(draft["offer_name"], "Clarity Sprint Pro")
        self.assertEqual(draft["landing_page_copy"]["headline"], "Ship certainty weekly")


class OutreachAgentTests(unittest.TestCase):
    def test_generate_outreach_asset(self):
        agent = OutreachAgent()
        outreach = agent.generate(
            offer_draft={
                "opportunity_id": 5,
                "offer_name": "Decision Clarity Sprint",
                "icp": "Owner-led local teams",
                "promise": "Ship certainty weekly.",
                "cta": "Book a diagnostic",
            },
            channel="email",
        )
        self.assertEqual(outreach["channel"], "email")
        self.assertEqual(outreach["offer_name"], "Decision Clarity Sprint")
        self.assertGreaterEqual(len(outreach["messages"]), 3)

    def test_generate_outreach_asset_uses_model_enhancement_when_available(self):
        class _RouterStub:
            enabled = True

            def generate_text(self, **kwargs):
                return {
                    "ok": True,
                    "text": (
                        '{"messages":[{"step":"touch_1","timing":"day_0","subject":"custom","body":"hello"}],'
                        '"lead_profile":"custom profile"}'
                    ),
                }

        agent = OutreachAgent(router=_RouterStub())
        outreach = agent.generate(
            offer_draft={
                "opportunity_id": 5,
                "offer_name": "Decision Clarity Sprint",
                "icp": "Owner-led local teams",
                "promise": "Ship certainty weekly.",
                "cta": "Book a diagnostic",
            },
            channel="email",
        )
        self.assertEqual(outreach["lead_profile"], "custom profile")
        self.assertEqual(outreach["messages"][0]["subject"], "custom")


@unittest.skipIf(offer_forge.StateGraph is None, "langgraph is not installed")
class OfferForgeWorkflowTests(unittest.TestCase):
    @patch("packages.graph.offer_forge.OpportunityRepository")
    def test_offer_forge_generates_assets_when_approved_opportunity_exists(self, mock_repo_cls):
        repo = MagicMock()
        repo.get_approved_opportunity.return_value = {
            "id": 1,
            "niche": "local business customer-review intelligence",
            "title": "Slow Review Response Loop Sprint",
            "pain_statement": "Review replies are delayed.",
            "promise": "Cut response lag.",
            "score_total": 80.0,
        }
        mock_repo_cls.return_value = repo

        result = offer_forge.run_offer_forge_workflow(
            settings=Settings(enable_model_routing=False),
            opportunity_id=1,
            channel="email",
            skip_persist=True,
        )

        self.assertEqual(result["opportunity"]["id"], 1)
        self.assertIn("offer_name", result["offer_draft"])
        self.assertEqual(result["outreach_asset"]["channel"], "email")
        self.assertIn("score", result["offer_eval"])
        self.assertIn("Offer forge persistence skipped by request.", result["warnings"])
        repo.save_offer_forge_assets.assert_not_called()

    @patch("packages.graph.offer_forge.OpportunityRepository")
    def test_offer_forge_warns_when_no_approved_opportunity(self, mock_repo_cls):
        repo = MagicMock()
        repo.list_approved_opportunities.return_value = []
        mock_repo_cls.return_value = repo

        result = offer_forge.run_offer_forge_workflow(
            settings=Settings(enable_model_routing=False),
            opportunity_id=None,
            channel="email",
            skip_persist=True,
        )

        self.assertEqual(result["offer_draft"], {})
        self.assertIn("No approved opportunity found.", result["warnings"][0])


if __name__ == "__main__":
    unittest.main()
