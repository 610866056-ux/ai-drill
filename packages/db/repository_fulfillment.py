from typing import Any

import psycopg


class FulfillmentRepositoryMixin:
    def get_recent_deliverables_for_niche(self, niche: str, limit: int = 3) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    SELECT
                        d.id,
                        d.order_id,
                        d.artifact_type,
                        d.content_markdown,
                        d.status,
                        d.created_at
                    FROM deliverables d
                    JOIN orders o ON d.order_id = o.id
                    LEFT JOIN offers ofr ON o.offer_id = ofr.id
                    LEFT JOIN opportunities op ON ofr.opportunity_id = op.id
                    WHERE op.niche = %s
                    ORDER BY d.created_at DESC
                    LIMIT %s
                    """,
                    (niche, limit),
                )
                return [dict(row) for row in cur.fetchall()]

    def save_deliverable(
        self,
        order_id: int,
        artifact_type: str,
        content_markdown: str,
        status: str = "draft",
        order_status: str = "in_review",
    ) -> int:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO deliverables (order_id, artifact_type, content_markdown, status)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id
                    """,
                    (order_id, artifact_type, content_markdown, status),
                )
                deliverable_id = int(cur.fetchone()[0])

                cur.execute(
                    """
                    UPDATE orders
                    SET status = %s, updated_at = NOW()
                    WHERE id = %s
                    """,
                    (order_status, order_id),
                )
            conn.commit()
        return deliverable_id

    def save_learning_outputs(
        self,
        workflow_name: str,
        prompt_key: str,
        version: str,
        body: str,
        eval_score: float,
        eval_notes: str,
        metadata: dict[str, Any],
    ) -> dict[str, int]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO prompt_versions (prompt_key, version, body, metadata)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (prompt_key, version)
                    DO UPDATE SET body = EXCLUDED.body, metadata = EXCLUDED.metadata
                    RETURNING id
                    """,
                    (prompt_key, version, body, self._to_jsonb(metadata)),
                )
                prompt_version_id = int(cur.fetchone()[0])

                cur.execute(
                    """
                    INSERT INTO eval_results (workflow_name, prompt_version_id, score, notes, metadata)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        workflow_name,
                        prompt_version_id,
                        eval_score,
                        eval_notes,
                        self._to_jsonb(metadata),
                    ),
                )
                eval_result_id = int(cur.fetchone()[0])
            conn.commit()

        return {
            "prompt_version_id": prompt_version_id,
            "eval_result_id": eval_result_id,
        }

    def save_eval_result(
        self,
        workflow_name: str,
        score: float,
        notes: str,
        metadata: dict[str, Any],
        prompt_version_id: int | None = None,
    ) -> dict[str, int]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO eval_results (workflow_name, prompt_version_id, score, notes, metadata)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        workflow_name,
                        prompt_version_id,
                        score,
                        notes,
                        self._to_jsonb(metadata),
                    ),
                )
                eval_result_id = int(cur.fetchone()[0])
            conn.commit()
        return {"eval_result_id": eval_result_id}
