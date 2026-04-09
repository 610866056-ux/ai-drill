import math
from typing import Any


class PromptPromotionPolicy:
    def __init__(
        self,
        min_eval_score: float,
        min_samples: int,
        min_score_lift: float = 0.0,
        min_sample_coverage: float = 0.0,
    ):
        self.min_eval_score = min_eval_score
        self.min_samples = min_samples
        self.min_score_lift = min_score_lift
        self.min_sample_coverage = min_sample_coverage

    def recommend(self, candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
        decisions = self.evaluate(candidates)
        return decisions["recommended"]

    def evaluate(self, candidates: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        per_key: dict[str, list[dict[str, Any]]] = {}
        for item in candidates:
            key = item.get("prompt_key", "")
            if not key:
                continue
            per_key.setdefault(key, []).append(item)

        recommendations: list[dict[str, Any]] = []
        rejected: list[dict[str, Any]] = []
        for prompt_key, rows in per_key.items():
            non_active_rows = [
                row
                for row in rows
                if str(row.get("status", "candidate")).strip().lower() != "active"
            ]
            ranked_non_active = sorted(
                non_active_rows,
                key=lambda x: (
                    float(x.get("avg_score", 0.0)),
                    int(x.get("eval_count", 0)),
                    str(x.get("version", "")),
                ),
                reverse=True,
            )
            if not ranked_non_active:
                continue

            best = ranked_non_active[0]
            avg_score = float(best.get("avg_score", 0.0))
            eval_count = int(best.get("eval_count", 0))

            active_score = best.get("active_avg_score")
            active_eval_count = int(best.get("active_eval_count", 0) or 0)
            active_prompt_version_id = best.get("active_prompt_version_id")

            if avg_score < self.min_eval_score:
                rejected.append(
                    {
                        "prompt_key": prompt_key,
                        "prompt_version_id": int(best["prompt_version_id"]),
                        "reason": (
                            f"avg_score {avg_score} < {self.min_eval_score}"
                        ),
                    }
                )
                continue
            if eval_count < self.min_samples:
                rejected.append(
                    {
                        "prompt_key": prompt_key,
                        "prompt_version_id": int(best["prompt_version_id"]),
                        "reason": (
                            f"eval_count {eval_count} < {self.min_samples}"
                        ),
                    }
                )
                continue

            score_lift = None
            required_eval_count = 0
            if active_prompt_version_id:
                active_score = float(active_score or 0.0)
                score_lift = round(avg_score - active_score, 2)
                required_eval_count = int(math.ceil(active_eval_count * self.min_sample_coverage))
                if score_lift < self.min_score_lift:
                    rejected.append(
                        {
                            "prompt_key": prompt_key,
                            "prompt_version_id": int(best["prompt_version_id"]),
                            "reason": (
                                f"score_lift {score_lift} < {self.min_score_lift} "
                                f"vs active prompt {active_prompt_version_id}"
                            ),
                        }
                    )
                    continue
                if eval_count < required_eval_count:
                    rejected.append(
                        {
                            "prompt_key": prompt_key,
                            "prompt_version_id": int(best["prompt_version_id"]),
                            "reason": (
                                f"eval_count {eval_count} < required_coverage {required_eval_count} "
                                f"(active_eval_count={active_eval_count}, min_sample_coverage={self.min_sample_coverage})"
                            ),
                        }
                    )
                    continue

            recommendations.append(
                {
                    "prompt_key": prompt_key,
                    "prompt_version_id": int(best["prompt_version_id"]),
                    "version": best.get("version"),
                    "avg_score": avg_score,
                    "eval_count": eval_count,
                    "active_prompt_version_id": active_prompt_version_id,
                    "active_avg_score": active_score,
                    "active_eval_count": active_eval_count,
                    "score_lift": score_lift,
                    "required_eval_count": required_eval_count,
                    "reason": (
                        f"avg_score {avg_score} >= {self.min_eval_score} and "
                        f"eval_count {eval_count} >= {self.min_samples}"
                    ),
                }
            )

        recommendations.sort(
            key=lambda x: (float(x.get("avg_score", 0.0)), int(x.get("eval_count", 0))),
            reverse=True,
        )
        return {"recommended": recommendations, "rejected": rejected}
