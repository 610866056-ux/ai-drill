from datetime import UTC, datetime
from typing import Any

from packages.agents.models import DeliveryArtifact
from packages.llm.json_utils import parse_json_dict
from packages.llm.router import LiteLLMRouter


class DeliveryAgent:
    def __init__(self, router: LiteLLMRouter | None = None):
        self.router = router

    def generate(
        self,
        order: dict[str, Any],
        intake_summary: dict[str, Any],
        task_graph: list[dict[str, str]],
        retrieved_assets: dict[str, Any],
        artifact_type: str,
    ) -> dict[str, Any]:
        client_name = order.get("client_name", "Client")
        opportunity_title = order.get("opportunity_title", "Decision Clarity Sprint")
        promise = order.get(
            "opportunity_promise",
            "Compress noisy market inputs into one operator-ready action packet.",
        )
        generated_at = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")

        priority_signals = intake_summary.get("priority_signals", [])
        constraints = intake_summary.get("constraints", [])
        primary_decision = intake_summary.get("primary_decision", "Undefined decision")
        desired_outcome = intake_summary.get("desired_outcome", "Faster weekly decisions")

        sections = [
            {
                "heading": "Executive Summary",
                "body": (
                    f"This first-pass artifact targets '{primary_decision}' for {client_name}. "
                    f"Core promise: {promise}"
                ),
            },
            {
                "heading": "Client Context",
                "body": (
                    f"Opportunity focus: {opportunity_title}. Desired outcome: {desired_outcome}. "
                    f"Constraints: {', '.join(constraints) if constraints else 'none provided'}"
                ),
            },
            {
                "heading": "Top Decision Bottlenecks",
                "body": self._render_bullets(
                    priority_signals,
                    fallback="No explicit intake signals provided. Use baseline complaint-response scan.",
                ),
            },
            {
                "heading": "Recommended Actions (Next 7 Days)",
                "body": self._render_bullets(
                    [
                        "Align one owner for each complaint cluster and publish response SLAs.",
                        "Ship one revised message block for the highest-friction decision.",
                        "Run one low-ticket diagnostic and capture objections as structured notes.",
                    ],
                    fallback="No actions generated.",
                ),
            },
            {
                "heading": "Execution Asset",
                "body": self._build_execution_asset(task_graph=task_graph, retrieved_assets=retrieved_assets),
            },
        ]

        checklist = [
            "Validate objective and exclusions with operator before external delivery.",
            "Confirm that every recommendation maps to one decision owner.",
            "Verify outreach and pricing assumptions against latest approved offer.",
            "Mark reusable snippets for Learning Agent extraction.",
        ]

        markdown = self._render_markdown(
            title=f"{artifact_type.replace('_', ' ').title()} - {client_name}",
            generated_at=generated_at,
            sections=sections,
            checklist=checklist,
        )

        confidence = 0.62
        if priority_signals:
            confidence += 0.14
        if retrieved_assets.get("recent_examples"):
            confidence += 0.12
        if constraints:
            confidence += 0.08

        artifact = DeliveryArtifact(
            order_id=order.get("id"),
            artifact_type=artifact_type,
            title=f"{opportunity_title} Delivery Pack",
            summary=f"First-pass delivery draft for {client_name} with operator-review gate.",
            sections=sections,
            checklist=checklist,
            content_markdown=markdown,
            confidence=round(min(confidence, 0.96), 2),
        )
        baseline = artifact.model_dump(mode="json")
        return self._model_enhance(
            baseline=baseline,
            order=order,
            intake_summary=intake_summary,
            task_graph=task_graph,
            retrieved_assets=retrieved_assets,
            artifact_type=artifact_type,
        )

    def _render_markdown(
        self,
        title: str,
        generated_at: str,
        sections: list[dict[str, str]],
        checklist: list[str],
    ) -> str:
        lines = [f"# {title}", "", f"Generated at: {generated_at}", ""]
        for section in sections:
            lines.append(f"## {section.get('heading', 'Section')}")
            lines.append(section.get("body", ""))
            lines.append("")

        lines.append("## Operator Checklist")
        for item in checklist:
            lines.append(f"- {item}")
        return "\n".join(lines)

    def _render_bullets(self, items: list[str], fallback: str) -> str:
        if not items:
            return f"- {fallback}"
        return "\n".join(f"- {item}" for item in items)

    def _build_execution_asset(self, task_graph: list[dict[str, str]], retrieved_assets: dict[str, Any]) -> str:
        task_lines = [
            f"- {task.get('task_id', 'task')}: {task.get('title', 'Untitled')} -> {task.get('expected_output', '')}"
            for task in task_graph[:5]
        ]
        if not task_lines:
            task_lines = ["- No task graph generated. Use default operator plan."]

        examples = retrieved_assets.get("recent_examples", [])
        example_lines = [f"- reference deliverable #{item['id']} ({item['artifact_type']})" for item in examples[:3]]
        if not example_lines:
            example_lines = ["- no previous deliverables available for retrieval"]

        return "\n".join(
            [
                "Task Graph:",
                *task_lines,
                "",
                "Retrieved References:",
                *example_lines,
            ]
        )

    def _model_enhance(
        self,
        baseline: dict[str, Any],
        order: dict[str, Any],
        intake_summary: dict[str, Any],
        task_graph: list[dict[str, str]],
        retrieved_assets: dict[str, Any],
        artifact_type: str,
    ) -> dict[str, Any]:
        if not self.router or not self.router.enabled:
            return baseline

        response = self.router.generate_text(
            system_prompt=(
                "You are an operations delivery strategist. Return valid JSON only. "
                "Keep all recommendations specific and operator-reviewable."
            ),
            user_prompt=(
                "Improve this delivery artifact while keeping it concise.\n"
                f"Artifact type: {artifact_type}\n"
                f"Order: {order}\n"
                f"Intake summary: {intake_summary}\n"
                f"Task graph: {task_graph}\n"
                f"Retrieved assets: {retrieved_assets}\n"
                f"Baseline artifact: {baseline}\n\n"
                "Return JSON with optional keys:\n"
                "title, summary, sections (list of heading/body), checklist (list), confidence (0-1).\n"
                "Do not include markdown fences."
            ),
            max_tokens=900,
            temperature=0.2,
        )
        if not response.get("ok"):
            return baseline

        payload = parse_json_dict(response.get("text", ""))
        if not payload:
            return baseline

        merged = dict(baseline)
        for key in ["title", "summary"]:
            value = payload.get(key)
            if isinstance(value, str) and value.strip():
                merged[key] = value.strip()

        sections = payload.get("sections")
        if isinstance(sections, list) and sections:
            normalized_sections: list[dict[str, str]] = []
            for row in sections[:8]:
                if not isinstance(row, dict):
                    continue
                heading = str(row.get("heading", "")).strip()
                body = str(row.get("body", "")).strip()
                if heading and body:
                    normalized_sections.append({"heading": heading, "body": body})
            if normalized_sections:
                merged["sections"] = normalized_sections

        checklist = payload.get("checklist")
        if isinstance(checklist, list) and checklist:
            normalized_checklist = [str(item).strip() for item in checklist if str(item).strip()]
            if normalized_checklist:
                merged["checklist"] = normalized_checklist[:10]

        confidence = payload.get("confidence")
        if isinstance(confidence, (float, int)):
            merged["confidence"] = max(0.0, min(float(confidence), 1.0))

        merged["content_markdown"] = self._render_markdown(
            title=merged.get("title", baseline.get("title", "Delivery Artifact")),
            generated_at=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
            sections=merged.get("sections", baseline.get("sections", [])),
            checklist=merged.get("checklist", baseline.get("checklist", [])),
        )

        try:
            validated = DeliveryArtifact(**merged)
            return validated.model_dump(mode="json")
        except Exception:
            return baseline
