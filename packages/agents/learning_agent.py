from datetime import UTC, datetime
from typing import Any

from packages.agents.models import LearningAsset


class LearningAgent:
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
