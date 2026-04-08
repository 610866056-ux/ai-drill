from typing import Any

from pydantic import BaseModel

from packages.agents.models import OpportunityScore


class JudgeWeights(BaseModel):
    frequency: float = 0.24
    urgency: float = 0.22
    willingness_to_pay: float = 0.22
    delivery_simplicity: float = 0.16
    repeatability: float = 0.16


class OpportunityJudgeAgent:
    def __init__(self, weights: JudgeWeights | None = None):
        self.weights = weights or JudgeWeights()

    def score(self, niche: str, clusters: list[dict[str, Any]]) -> list[dict[str, Any]]:
        ranked: list[dict[str, Any]] = []

        for cluster in clusters:
            evidence_text = " ".join(item.get("snippet", "") for item in cluster.get("evidence", [])).lower()
            count = float(cluster.get("signal_count", 0))

            raw_frequency = min(100.0, count * 18.0)
            raw_urgency = min(100.0, self._keyword_hits(evidence_text, ["urgent", "refund", "churn", "lost"]) * 20.0)
            raw_wtp = min(
                100.0,
                self._keyword_hits(evidence_text, ["price", "quote", "budget", "revenue", "conversion"]) * 18.0,
            )
            raw_repeatability = min(100.0, count * 15.0)
            complexity_penalty = min(
                50.0,
                self._keyword_hits(evidence_text, ["legacy", "compliance", "migration", "integration"]) * 10.0,
            )
            raw_delivery_simplicity = max(30.0, 100.0 - complexity_penalty)

            total = (
                raw_frequency * self.weights.frequency
                + raw_urgency * self.weights.urgency
                + raw_wtp * self.weights.willingness_to_pay
                + raw_delivery_simplicity * self.weights.delivery_simplicity
                + raw_repeatability * self.weights.repeatability
            )

            score = OpportunityScore(
                cluster_key=cluster["cluster_key"],
                title=f"{cluster['label']} Sprint for {niche}",
                pain_statement=cluster["pain_summary"],
                promise="Cut decision lag and ship one operator-ready action pack in 7 days.",
                total_score=round(min(100.0, total), 2),
                score_components={
                    "frequency": round(raw_frequency, 2),
                    "urgency": round(raw_urgency, 2),
                    "willingness_to_pay": round(raw_wtp, 2),
                    "delivery_simplicity": round(raw_delivery_simplicity, 2),
                    "repeatability": round(raw_repeatability, 2),
                },
                evidence_count=int(count),
                rationale=self._build_rationale(cluster=cluster, total_score=round(min(100.0, total), 2)),
            )
            ranked.append(score.model_dump(mode="json"))

        return sorted(ranked, key=lambda item: item["total_score"], reverse=True)

    def _keyword_hits(self, text: str, keywords: list[str]) -> int:
        return sum(1 for keyword in keywords if keyword in text)

    def _build_rationale(self, cluster: dict[str, Any], total_score: float) -> str:
        bottlenecks = cluster.get("decision_bottlenecks", [])
        top_bottlenecks = ", ".join(bottlenecks[:2]) if bottlenecks else "Decision ownership is unclear"
        return f"Score {total_score} due to repeated evidence and bottlenecks: {top_bottlenecks}."
