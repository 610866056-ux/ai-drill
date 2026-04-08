from collections import defaultdict
from typing import Any

from packages.agents.models import ClusterEvidence, PainCluster


_CLUSTER_RULES = {
    "response_latency": {
        "label": "Slow Review Response Loop",
        "keywords": ["slow", "days", "unresolved", "nobody answers", "delay", "response"],
        "bottlenecks": [
            "No clear response owner",
            "No response SLA policy",
            "Escalation path is undefined",
        ],
    },
    "pricing_confusion": {
        "label": "Pricing and Packaging Confusion",
        "keywords": ["price", "pricing", "tier", "quote", "expensive", "budget"],
        "bottlenecks": [
            "Pricing ladder is not decision-oriented",
            "ICP cannot map outcomes to plans",
            "Sales handoff starts too late",
        ],
    },
    "manual_ops": {
        "label": "Manual Competitive Intelligence Load",
        "keywords": ["manual", "spreadsheet", "monitor", "follow-up", "workflow"],
        "bottlenecks": [
            "No repeatable monitoring routine",
            "Data capture has low structure",
            "Weekly review process is ad hoc",
        ],
    },
}


class SynthesizerAgent:
    def cluster(self, signals: list[dict[str, Any]]) -> list[dict[str, Any]]:
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)

        for signal in signals:
            grouped[self._classify(signal)].append(signal)

        clusters: list[dict[str, Any]] = []
        for cluster_key, cluster_signals in grouped.items():
            rule = _CLUSTER_RULES.get(cluster_key, {})
            label = rule.get("label", "General Market Friction")
            summary = self._build_summary(label, cluster_signals)
            evidence = [
                ClusterEvidence(
                    title=item.get("title", ""),
                    snippet=item.get("text", "")[:220],
                    url=item.get("url", "https://example.com"),
                )
                for item in cluster_signals
            ]
            cluster = PainCluster(
                cluster_key=cluster_key,
                label=label,
                pain_summary=summary,
                signal_count=len(cluster_signals),
                evidence=evidence,
                decision_bottlenecks=rule.get(
                    "bottlenecks",
                    [
                        "Decision criteria are unclear",
                        "Ownership is ambiguous",
                        "Execution sequence is not documented",
                    ],
                ),
            )
            clusters.append(cluster.model_dump(mode="json"))

        return sorted(clusters, key=lambda item: item["signal_count"], reverse=True)

    def _classify(self, signal: dict[str, Any]) -> str:
        text = f"{signal.get('title', '')} {signal.get('text', '')}".lower()
        for cluster_key, rule in _CLUSTER_RULES.items():
            if any(keyword in text for keyword in rule["keywords"]):
                return cluster_key
        return "other"

    def _build_summary(self, label: str, signals: list[dict[str, Any]]) -> str:
        top_snippets = "; ".join(signal.get("text", "")[:90] for signal in signals[:2])
        return (
            f"{label}: repeated pain appears across public signals, creating decision bottlenecks "
            f"for operators. {top_snippets}"
        ).strip()
