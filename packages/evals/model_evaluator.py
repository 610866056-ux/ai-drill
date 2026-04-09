import json
from typing import Any

from packages.llm.json_utils import parse_json_dict
from packages.llm.router import LiteLLMRouter


class ModelEvaluator:
    def __init__(self, router: LiteLLMRouter | None = None):
        self.router = router

    def evaluate_offer_forge(
        self,
        opportunity: dict[str, Any],
        offer_draft: dict[str, Any],
        outreach_asset: dict[str, Any],
    ) -> dict[str, Any]:
        heuristic = self._heuristic_offer_forge(offer_draft=offer_draft, outreach_asset=outreach_asset)

        if not self.router or not self.router.enabled:
            return heuristic

        payload = {
            "opportunity": {
                "id": opportunity.get("id"),
                "title": opportunity.get("title"),
                "score_total": opportunity.get("score_total"),
            },
            "offer": {
                "offer_name": offer_draft.get("offer_name"),
                "icp": offer_draft.get("icp"),
                "cta": offer_draft.get("cta"),
                "pricing_tiers": len(offer_draft.get("pricing_ladder", [])),
                "landing_headline": offer_draft.get("landing_page_copy", {}).get("headline"),
            },
            "outreach": {
                "channel": outreach_asset.get("channel"),
                "message_count": len(outreach_asset.get("messages", [])),
                "cadence_count": len(outreach_asset.get("follow_up_cadence", [])),
            },
        }
        model_eval = self._evaluate_with_model(
            topic="offer_forge",
            payload=payload,
            fallback=heuristic,
        )
        return model_eval

    def evaluate_delivery(
        self,
        order: dict[str, Any],
        intake_summary: dict[str, Any],
        delivery_artifact: dict[str, Any],
    ) -> dict[str, Any]:
        heuristic = self._heuristic_delivery(delivery_artifact=delivery_artifact)

        if not self.router or not self.router.enabled:
            return heuristic

        payload = {
            "order": {
                "id": order.get("id"),
                "client_name": order.get("client_name"),
            },
            "intake_summary": {
                "primary_decision": intake_summary.get("primary_decision"),
                "desired_outcome": intake_summary.get("desired_outcome"),
                "priority_signal_count": len(intake_summary.get("priority_signals", [])),
            },
            "delivery": {
                "artifact_type": delivery_artifact.get("artifact_type"),
                "title": delivery_artifact.get("title"),
                "section_count": len(delivery_artifact.get("sections", [])),
                "checklist_count": len(delivery_artifact.get("checklist", [])),
                "content_length": len(delivery_artifact.get("content_markdown", "")),
            },
        }
        model_eval = self._evaluate_with_model(
            topic="fulfillment_delivery",
            payload=payload,
            fallback=heuristic,
        )
        return model_eval

    def _evaluate_with_model(
        self,
        topic: str,
        payload: dict[str, Any],
        fallback: dict[str, Any],
    ) -> dict[str, Any]:
        response = self.router.generate_text(
            system_prompt=(
                "You are a strict workflow evaluator. Return JSON only with keys: score (0-100), notes, gates. "
                "Score should reflect readiness for operator approval."
            ),
            user_prompt=(
                f"Evaluate {topic} quality.\n"
                f"Payload:\n{json.dumps(payload, ensure_ascii=False, default=str)}\n\n"
                "Return JSON: {\"score\": number, \"notes\": string, \"gates\": object}."
            ),
            max_tokens=250,
            temperature=0.0,
        )
        if not response.get("ok"):
            return fallback

        parsed = parse_json_dict(response.get("text", ""))
        if not parsed:
            return fallback

        score = parsed.get("score")
        notes = parsed.get("notes")
        gates = parsed.get("gates")
        if not isinstance(score, (int, float)):
            return fallback
        if not isinstance(notes, str) or not notes.strip():
            return fallback
        if not isinstance(gates, dict):
            gates = {}

        return {
            "score": round(max(0.0, min(float(score), 100.0)), 2),
            "notes": notes.strip(),
            "gates": gates,
            "source": "model",
        }

    def _heuristic_offer_forge(self, offer_draft: dict[str, Any], outreach_asset: dict[str, Any]) -> dict[str, Any]:
        gates = {
            "offer_name": bool(offer_draft.get("offer_name")),
            "cta": bool(offer_draft.get("cta")),
            "pricing_ladder": len(offer_draft.get("pricing_ladder", [])) >= 3,
            "landing_headline": bool((offer_draft.get("landing_page_copy") or {}).get("headline")),
            "outreach_messages": len(outreach_asset.get("messages", [])) >= 3,
            "follow_up_cadence": len(outreach_asset.get("follow_up_cadence", [])) >= 3,
        }
        passed = sum(1 for item in gates.values() if item)
        score = round(45 + (passed / max(1, len(gates))) * 50, 2)
        return {
            "score": score,
            "notes": "Heuristic offer/outreach quality score based on structure completeness.",
            "gates": gates,
            "source": "heuristic",
        }

    def _heuristic_delivery(self, delivery_artifact: dict[str, Any]) -> dict[str, Any]:
        gates = {
            "has_title": bool(delivery_artifact.get("title")),
            "sections": len(delivery_artifact.get("sections", [])) >= 4,
            "checklist": len(delivery_artifact.get("checklist", [])) >= 3,
            "content_markdown": len(delivery_artifact.get("content_markdown", "")) >= 400,
            "confidence": float(delivery_artifact.get("confidence", 0.0)) >= 0.7,
        }
        passed = sum(1 for item in gates.values() if item)
        score = round(50 + (passed / max(1, len(gates))) * 45, 2)
        return {
            "score": score,
            "notes": "Heuristic delivery quality score based on artifact completeness and confidence.",
            "gates": gates,
            "source": "heuristic",
        }
