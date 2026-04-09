import unittest
from unittest.mock import MagicMock, patch

from packages.agents.delivery_agent import DeliveryAgent
from packages.agents.learning_agent import LearningAgent
from packages.config.settings import Settings
from packages.graph import fulfillment_assembly


class DeliveryAgentTests(unittest.TestCase):
    def test_generate_delivery_artifact_contains_markdown(self):
        agent = DeliveryAgent()
        artifact = agent.generate(
            order={
                "id": 9,
                "client_name": "Acme Bakery",
                "opportunity_title": "Slow Review Response Loop Sprint",
                "opportunity_promise": "Cut response lag in one week.",
            },
            intake_summary={
                "primary_decision": "How to prioritize response actions",
                "desired_outcome": "Weekly operator pack",
                "priority_signals": ["Negative reviews about delayed responses"],
                "constraints": ["No additional headcount"],
            },
            task_graph=[{"task_id": "T1", "title": "Plan", "expected_output": "Task plan"}],
            retrieved_assets={"recent_examples": [{"id": 3, "artifact_type": "weekly_market_hole_brief"}]},
            artifact_type="weekly_market_hole_brief",
        )

        self.assertEqual(artifact["order_id"], 9)
        self.assertIn("content_markdown", artifact)
        self.assertIn("Operator Checklist", artifact["content_markdown"])
        self.assertGreaterEqual(artifact["confidence"], 0.7)

    def test_generate_delivery_artifact_uses_model_enhancement_when_available(self):
        class _RouterStub:
            enabled = True

            def generate_text(self, **kwargs):
                return {
                    "ok": True,
                    "text": (
                        '{"title":"Enhanced Pack","summary":"enhanced",'
                        '"sections":[{"heading":"Executive Summary","body":"model body"}],'
                        '"checklist":["check-a"],"confidence":0.88}'
                    ),
                }

        agent = DeliveryAgent(router=_RouterStub())
        artifact = agent.generate(
            order={"id": 1, "client_name": "Acme", "opportunity_title": "Sprint"},
            intake_summary={"primary_decision": "x", "desired_outcome": "y"},
            task_graph=[],
            retrieved_assets={},
            artifact_type="weekly_market_hole_brief",
        )
        self.assertEqual(artifact["title"], "Enhanced Pack")
        self.assertEqual(artifact["sections"][0]["body"], "model body")
        self.assertIn("Operator Checklist", artifact["content_markdown"])


class LearningAgentTests(unittest.TestCase):
    def test_extract_learning_asset_contains_prompt_fields(self):
        agent = LearningAgent()
        learning = agent.extract(
            order={"id": 11},
            delivery_artifact={
                "artifact_type": "weekly_market_hole_brief",
                "sections": [{"heading": "Executive Summary", "body": "x"}],
                "checklist": ["check one"],
                "confidence": 0.82,
            },
            intake_summary={"primary_decision": "pricing", "desired_outcome": "clarity"},
            prompt_key="delivery_agent.fulfillment_markdown",
            deliverable_id=2,
        )

        self.assertEqual(learning["order_id"], 11)
        self.assertEqual(learning["deliverable_id"], 2)
        self.assertEqual(learning["prompt_key"], "delivery_agent.fulfillment_markdown")
        self.assertTrue(learning["prompt_version"].startswith("v"))
        self.assertGreater(learning["eval_score"], 70)

    def test_extract_learning_asset_refines_prompt_body_when_model_available(self):
        class _RouterStub:
            enabled = True

            def generate_text(self, **kwargs):
                return {"ok": True, "text": '{"prompt_body":"Refined prompt body from model."}'}

        agent = LearningAgent(router=_RouterStub())
        learning = agent.extract(
            order={"id": 1},
            delivery_artifact={"artifact_type": "weekly_market_hole_brief", "sections": [], "checklist": [], "confidence": 0.7},
            intake_summary={"primary_decision": "pricing", "desired_outcome": "clarity"},
            prompt_key="delivery_agent.fulfillment_markdown",
        )
        self.assertEqual(learning["prompt_body"], "Refined prompt body from model.")


@unittest.skipIf(fulfillment_assembly.StateGraph is None, "langgraph is not installed")
class FulfillmentAssemblyWorkflowTests(unittest.TestCase):
    @patch("packages.graph.fulfillment_assembly.OpportunityRepository")
    def test_workflow_generates_artifact_and_learning(self, mock_repo_cls):
        repo = MagicMock()
        repo.get_order.return_value = {
            "id": 5,
            "offer_id": 7,
            "client_name": "Northwind",
            "status": "new",
            "intake_payload": {
                "primary_decision": "Which complaint to fix first",
                "desired_outcome": "Faster decision cycles",
                "priority_signals": ["refund delay complaints", "unclear response owners"],
                "constraints": ["budget cap"],
            },
            "offer_name": "Decision Clarity Sprint",
            "offer_scope": "Weekly intelligence packet",
            "offer_cta": "Book diagnostic",
            "opportunity_niche": "local business customer-review intelligence",
            "opportunity_title": "Slow Review Response Loop Sprint",
            "opportunity_promise": "Cut response lag.",
        }
        repo.get_recent_deliverables_for_niche.return_value = [
            {"id": 3, "artifact_type": "weekly_market_hole_brief", "status": "sent"}
        ]
        mock_repo_cls.return_value = repo

        result = fulfillment_assembly.run_fulfillment_assembly_workflow(
            settings=Settings(enable_model_routing=False),
            order_id=5,
            artifact_type="weekly_market_hole_brief",
            skip_persist=True,
        )

        self.assertEqual(result["order"]["id"], 5)
        self.assertEqual(result["delivery_artifact"]["artifact_type"], "weekly_market_hole_brief")
        self.assertIn("score", result["delivery_eval"])
        self.assertEqual(result["learning_asset"]["prompt_key"], Settings(enable_model_routing=False).learning_prompt_key)
        self.assertIn("Fulfillment persistence skipped by request.", result["warnings"])
        self.assertIn("Learning persistence skipped by request.", result["warnings"])
        repo.save_deliverable.assert_not_called()
        repo.save_learning_outputs.assert_not_called()

    @patch("packages.graph.fulfillment_assembly.OpportunityRepository")
    def test_workflow_warns_when_no_order_found(self, mock_repo_cls):
        repo = MagicMock()
        repo.list_orders.return_value = []
        mock_repo_cls.return_value = repo

        result = fulfillment_assembly.run_fulfillment_assembly_workflow(
            settings=Settings(enable_model_routing=False),
            order_id=None,
            skip_persist=True,
        )

        self.assertEqual(result["delivery_artifact"], {})
        self.assertIn("No active order found.", result["warnings"][0])


if __name__ == "__main__":
    unittest.main()
