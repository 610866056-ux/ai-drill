from datetime import UTC, datetime
from typing import Any

from packages.agents.models import DeliveryArtifact


class DeliveryAgent:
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
        return artifact.model_dump(mode="json")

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
