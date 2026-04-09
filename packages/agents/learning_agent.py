from datetime import UTC, datetime
from typing import Any

from packages.agents.models import LearningAsset
from packages.llm.json_utils import parse_json_dict
from packages.llm.router import LiteLLMRouter


class LearningAgent:
    def __init__(self, router: LiteLLMRouter | None = None):
        self.router = router

    def extract(
        self,
        order: dict[str, Any],
        delivery_artifact: dict[str, Any],
        intake_summary: dict[str, Any],
        prompt_key: str,
        deliverable_id: int | None = None,
    ) -> dict[str, Any]:
        sections = delivery_artifact.get("sections", [])
        checklist = delivery_artifact.get("checklist", [])

        template_title = f"Reusable Template - {delivery_artifact.get('artifact_type', 'delivery_artifact')}"
        template_markdown = self._build_template(sections=sections, checklist=checklist)
        prompt_body = self._build_prompt_body(intake_summary=intake_summary, sections=sections)
        prompt_body = self._model_refine_prompt_body(
            prompt_body=prompt_body,
            intake_summary=intake_summary,
            delivery_artifact=delivery_artifact,
        )
        prompt_version = datetime.now(UTC).strftime("v%Y%m%d%H%M%S")

        confidence = float(delivery_artifact.get("confidence", 0.0))
        score = round(max(min(70 + confidence * 30, 99), 45), 2)
        notes = (
            "Auto-eval based on artifact completeness, confidence, and checklist extraction. "
            "Human review required before broad prompt promotion."
        )

        learning = LearningAsset(
            order_id=order.get("id"),
            deliverable_id=deliverable_id,
            reusable_template_title=template_title,
            reusable_template_markdown=template_markdown,
            extracted_checklist=checklist,
            prompt_key=prompt_key,
            prompt_body=prompt_body,
            prompt_version=prompt_version,
            eval_score=score,
            eval_notes=notes,
        )
        return learning.model_dump(mode="json")

    def _build_template(self, sections: list[dict[str, str]], checklist: list[str]) -> str:
        lines = ["# Delivery Template", "", "## Sections"]
        if sections:
            for item in sections:
                heading = item.get("heading", "Section")
                lines.append(f"### {heading}")
                lines.append("{{fill_with_client_specific_content}}")
                lines.append("")
        else:
            lines.append("### Summary")
            lines.append("{{fill_with_client_specific_content}}")
            lines.append("")

        lines.append("## Checklist")
        if checklist:
            lines.extend([f"- {entry}" for entry in checklist])
        else:
            lines.append("- Add quality gates and owner assignment before delivery.")

        return "\n".join(lines)

    def _build_prompt_body(self, intake_summary: dict[str, Any], sections: list[dict[str, str]]) -> str:
        primary_decision = intake_summary.get("primary_decision", "unknown decision")
        desired_outcome = intake_summary.get("desired_outcome", "operator-ready clarity")
        section_names = [item.get("heading", "section") for item in sections]

        return (
            "Generate a first-pass external delivery artifact for the approved order. "
            f"Primary decision: {primary_decision}. Desired outcome: {desired_outcome}. "
            f"Required sections: {', '.join(section_names) if section_names else 'Executive Summary, Actions, Asset'}. "
            "Keep outputs concise, action-oriented, and operator-reviewable."
        )

    def _model_refine_prompt_body(
        self,
        prompt_body: str,
        intake_summary: dict[str, Any],
        delivery_artifact: dict[str, Any],
    ) -> str:
        if not self.router or not self.router.enabled:
            return prompt_body

        response = self.router.generate_text(
            system_prompt=(
                "You optimize production prompts for repeatable service delivery. Return valid JSON only."
            ),
            user_prompt=(
                "Refine this prompt body to improve clarity and consistency.\n"
                f"Baseline prompt body: {prompt_body}\n"
                f"Intake summary: {intake_summary}\n"
                f"Delivery artifact: {delivery_artifact}\n\n"
                "Return JSON with key 'prompt_body'. Keep it concise and actionable."
            ),
            max_tokens=360,
            temperature=0.1,
        )
        if not response.get("ok"):
            return prompt_body

        payload = parse_json_dict(response.get("text", ""))
        if not payload:
            return prompt_body

        refined = payload.get("prompt_body")
        if isinstance(refined, str) and refined.strip():
            return refined.strip()

        return prompt_body
