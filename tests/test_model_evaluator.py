import unittest

from packages.evals.model_evaluator import ModelEvaluator


class ModelEvaluatorTests(unittest.TestCase):
    def test_heuristic_offer_forge_eval(self):
        evaluator = ModelEvaluator(router=None)
        result = evaluator.evaluate_offer_forge(
            opportunity={"id": 1, "title": "x"},
            offer_draft={
                "offer_name": "Decision Clarity Sprint",
                "cta": "Book now",
                "pricing_ladder": [1, 2, 3],
                "landing_page_copy": {"headline": "hello"},
            },
            outreach_asset={"messages": [1, 2, 3], "follow_up_cadence": ["d0", "d2", "d5"]},
        )
        self.assertEqual(result["source"], "heuristic")
        self.assertGreaterEqual(result["score"], 90)

    def test_heuristic_delivery_eval(self):
        evaluator = ModelEvaluator(router=None)
        result = evaluator.evaluate_delivery(
            order={"id": 1},
            intake_summary={"primary_decision": "x"},
            delivery_artifact={
                "title": "pack",
                "sections": [{"heading": "a", "body": "b"}] * 4,
                "checklist": ["a", "b", "c"],
                "content_markdown": "x" * 600,
                "confidence": 0.8,
            },
        )
        self.assertEqual(result["source"], "heuristic")
        self.assertGreaterEqual(result["score"], 90)

    def test_model_eval_overrides_heuristic_when_json_valid(self):
        class _RouterStub:
            enabled = True

            def generate_text(self, **kwargs):
                return {"ok": True, "text": '{"score":88,"notes":"good","gates":{"fit":true}}'}

        evaluator = ModelEvaluator(router=_RouterStub())
        result = evaluator.evaluate_offer_forge(
            opportunity={"id": 1, "title": "x"},
            offer_draft={"offer_name": "a", "cta": "b", "pricing_ladder": [1, 2, 3], "landing_page_copy": {"headline": "h"}},
            outreach_asset={"messages": [1, 2, 3], "follow_up_cadence": ["d0", "d2", "d5"]},
        )
        self.assertEqual(result["source"], "model")
        self.assertEqual(result["score"], 88.0)
        self.assertEqual(result["notes"], "good")


if __name__ == "__main__":
    unittest.main()
