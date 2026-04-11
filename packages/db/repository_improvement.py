from typing import Any

import psycopg


class ImprovementRepositoryMixin:
    def get_prompt_promotion_candidates(self, window_days: int = 30) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    WITH metrics AS (
                        SELECT
                            pv.id AS prompt_version_id,
                            pv.prompt_key,
                            pv.version,
                            COALESCE(pv.metadata->>'status', 'candidate') AS status,
                            ROUND(COALESCE(AVG(er.score), 0)::numeric, 2) AS avg_score,
                            COUNT(er.id)::int AS eval_count,
                            MAX(er.created_at) AS latest_eval_at,
                            pv.created_at
                        FROM prompt_versions pv
                        LEFT JOIN eval_results er
                            ON er.prompt_version_id = pv.id
                            AND er.created_at >= NOW() - make_interval(days => %s)
                        WHERE pv.created_at >= NOW() - make_interval(days => %s)
                        GROUP BY pv.id, pv.prompt_key, pv.version, status, pv.created_at
                    ),
                    active AS (
                        SELECT DISTINCT ON (prompt_key)
                            prompt_key,
                            prompt_version_id AS active_prompt_version_id,
                            avg_score AS active_avg_score,
                            eval_count AS active_eval_count
                        FROM metrics
                        WHERE status = 'active'
                        ORDER BY prompt_key, created_at DESC
                    )
                    SELECT
                        m.prompt_version_id,
                        m.prompt_key,
                        m.version,
                        m.status,
                        m.avg_score,
                        m.eval_count,
                        m.latest_eval_at,
                        m.created_at,
                        a.active_prompt_version_id,
                        a.active_avg_score,
                        a.active_eval_count
                    FROM metrics m
                    LEFT JOIN active a ON a.prompt_key = m.prompt_key
                    ORDER BY m.prompt_key ASC, m.avg_score DESC, m.eval_count DESC, m.created_at DESC
                    """,
                    (window_days, window_days),
                )
                return [dict(row) for row in cur.fetchall()]

    def promote_prompt_version(self, prompt_version_id: int, reason: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    SELECT id, prompt_key, version, metadata
                    FROM prompt_versions
                    WHERE id = %s
                    LIMIT 1
                    """,
                    (prompt_version_id,),
                )
                target = cur.fetchone()
                if not target:
                    conn.rollback()
                    return None

                prompt_key = target["prompt_key"]
                cur.execute(
                    """
                    SELECT id
                    FROM prompt_versions
                    WHERE prompt_key = %s
                      AND COALESCE(metadata->>'status', 'candidate') = 'active'
                    ORDER BY created_at DESC
                    LIMIT 1
                    """,
                    (prompt_key,),
                )
                previous_active = cur.fetchone()
                previous_active_id = previous_active["id"] if previous_active else None

                cur.execute(
                    """
                    UPDATE prompt_versions
                    SET metadata = COALESCE(metadata, '{}'::jsonb) || jsonb_build_object(
                        'status', 'candidate',
                        'status_reason', 'superseded_by_promotion',
                        'status_updated_at', NOW()
                    )
                    WHERE prompt_key = %s
                      AND id <> %s
                      AND COALESCE(metadata->>'status', 'candidate') = 'active'
                    """,
                    (prompt_key, prompt_version_id),
                )

                cur.execute(
                    """
                    UPDATE prompt_versions
                    SET metadata = COALESCE(metadata, '{}'::jsonb) || jsonb_build_object(
                        'status', 'active',
                        'status_reason', %s,
                        'status_updated_at', NOW(),
                        'promoted_at', NOW()
                    )
                    WHERE id = %s
                    RETURNING id, prompt_key, version, metadata, created_at
                    """,
                    (reason, prompt_version_id),
                )
                updated = cur.fetchone()

            conn.commit()

        if not updated:
            return None

        payload = dict(updated)
        payload["previous_active_prompt_version_id"] = previous_active_id
        return payload

    def log_prompt_promotion_event(
        self,
        prompt_key: str,
        decision: str,
        from_prompt_version_id: int | None,
        to_prompt_version_id: int | None,
        reason: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    INSERT INTO prompt_promotion_events (
                        prompt_key,
                        decision,
                        from_prompt_version_id,
                        to_prompt_version_id,
                        reason,
                        metadata
                    )
                    VALUES (%s, %s, %s, %s, %s, %s)
                    RETURNING id, prompt_key, decision, from_prompt_version_id, to_prompt_version_id, reason, metadata, created_at
                    """,
                    (
                        prompt_key,
                        decision,
                        from_prompt_version_id,
                        to_prompt_version_id,
                        reason,
                        self._to_jsonb(metadata or {}),
                    ),
                )
                row = cur.fetchone()
            conn.commit()
        return dict(row)

    def list_prompt_promotion_events(
        self,
        prompt_key: str | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                if prompt_key:
                    cur.execute(
                        """
                        SELECT
                            id,
                            prompt_key,
                            decision,
                            from_prompt_version_id,
                            to_prompt_version_id,
                            reason,
                            metadata,
                            created_at
                        FROM prompt_promotion_events
                        WHERE prompt_key = %s
                        ORDER BY created_at DESC
                        LIMIT %s
                        """,
                        (prompt_key, limit),
                    )
                else:
                    cur.execute(
                        """
                        SELECT
                            id,
                            prompt_key,
                            decision,
                            from_prompt_version_id,
                            to_prompt_version_id,
                            reason,
                            metadata,
                            created_at
                        FROM prompt_promotion_events
                        ORDER BY created_at DESC
                        LIMIT %s
                        """,
                        (limit,),
                    )
                return [dict(row) for row in cur.fetchall()]

    def get_auto_rollback_candidates(
        self,
        window_days: int,
        max_allowed_score_drop: float,
        min_eval_samples: int,
    ) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    WITH active_prompts AS (
                        SELECT
                            pv.id AS active_prompt_version_id,
                            pv.prompt_key,
                            pv.version AS active_version
                        FROM prompt_versions pv
                        WHERE COALESCE(pv.metadata->>'status', 'candidate') = 'active'
                    ),
                    latest_promotion AS (
                        SELECT DISTINCT ON (ppe.prompt_key)
                            ppe.prompt_key,
                            ppe.from_prompt_version_id AS previous_prompt_version_id,
                            ppe.to_prompt_version_id AS promoted_prompt_version_id,
                            ppe.created_at AS promoted_at
                        FROM prompt_promotion_events ppe
                        WHERE ppe.decision = 'promoted'
                        ORDER BY ppe.prompt_key, ppe.created_at DESC
                    ),
                    pairs AS (
                        SELECT
                            ap.prompt_key,
                            ap.active_prompt_version_id,
                            ap.active_version,
                            lp.previous_prompt_version_id,
                            lp.promoted_at
                        FROM active_prompts ap
                        JOIN latest_promotion lp
                            ON lp.prompt_key = ap.prompt_key
                           AND lp.promoted_prompt_version_id = ap.active_prompt_version_id
                        WHERE lp.previous_prompt_version_id IS NOT NULL
                    ),
                    active_metrics AS (
                        SELECT
                            p.prompt_key,
                            COUNT(er.id)::int AS active_eval_count,
                            ROUND(COALESCE(AVG(er.score), 0)::numeric, 2) AS active_avg_score
                        FROM pairs p
                        LEFT JOIN eval_results er
                            ON er.prompt_version_id = p.active_prompt_version_id
                           AND er.created_at >= NOW() - make_interval(days => %s)
                        GROUP BY p.prompt_key
                    ),
                    previous_metrics AS (
                        SELECT
                            p.prompt_key,
                            COUNT(er.id)::int AS previous_eval_count,
                            ROUND(COALESCE(AVG(er.score), 0)::numeric, 2) AS previous_avg_score
                        FROM pairs p
                        LEFT JOIN eval_results er
                            ON er.prompt_version_id = p.previous_prompt_version_id
                           AND er.created_at >= NOW() - make_interval(days => %s)
                        GROUP BY p.prompt_key
                    )
                    SELECT
                        p.prompt_key,
                        p.active_prompt_version_id,
                        p.active_version,
                        p.previous_prompt_version_id,
                        p.promoted_at,
                        am.active_eval_count,
                        am.active_avg_score,
                        pm.previous_eval_count,
                        pm.previous_avg_score,
                        ROUND((pm.previous_avg_score - am.active_avg_score)::numeric, 2) AS score_drop
                    FROM pairs p
                    JOIN active_metrics am ON am.prompt_key = p.prompt_key
                    JOIN previous_metrics pm ON pm.prompt_key = p.prompt_key
                    WHERE am.active_eval_count >= %s
                      AND pm.previous_eval_count >= %s
                      AND (pm.previous_avg_score - am.active_avg_score) >= %s
                    ORDER BY score_drop DESC, p.promoted_at DESC
                    """,
                    (
                        window_days,
                        window_days,
                        min_eval_samples,
                        min_eval_samples,
                        max_allowed_score_drop,
                    ),
                )
                return [dict(row) for row in cur.fetchall()]

    def rollback_prompt_promotion(
        self,
        prompt_key: str,
        to_prompt_version_id: int | None = None,
        reason: str = "manual rollback",
    ) -> dict[str, Any] | None:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                target_id = to_prompt_version_id
                if not target_id:
                    cur.execute(
                        """
                        SELECT from_prompt_version_id
                        FROM prompt_promotion_events
                        WHERE prompt_key = %s
                          AND decision = 'promoted'
                          AND from_prompt_version_id IS NOT NULL
                        ORDER BY created_at DESC
                        LIMIT 1
                        """,
                        (prompt_key,),
                    )
                    row = cur.fetchone()
                    target_id = int(row["from_prompt_version_id"]) if row and row["from_prompt_version_id"] else None

                if not target_id:
                    conn.rollback()
                    return None

                cur.execute(
                    """
                    SELECT id
                    FROM prompt_versions
                    WHERE prompt_key = %s
                      AND COALESCE(metadata->>'status', 'candidate') = 'active'
                    ORDER BY created_at DESC
                    LIMIT 1
                    """,
                    (prompt_key,),
                )
                current_active = cur.fetchone()
                current_active_id = int(current_active["id"]) if current_active else None

                cur.execute(
                    """
                    UPDATE prompt_versions
                    SET metadata = COALESCE(metadata, '{}'::jsonb) || jsonb_build_object(
                        'status', 'candidate',
                        'status_reason', 'rollback_superseded',
                        'status_updated_at', NOW()
                    )
                    WHERE prompt_key = %s
                      AND id <> %s
                      AND COALESCE(metadata->>'status', 'candidate') = 'active'
                    """,
                    (prompt_key, target_id),
                )

                cur.execute(
                    """
                    UPDATE prompt_versions
                    SET metadata = COALESCE(metadata, '{}'::jsonb) || jsonb_build_object(
                        'status', 'active',
                        'status_reason', %s,
                        'status_updated_at', NOW(),
                        'rolled_back_at', NOW()
                    )
                    WHERE id = %s
                      AND prompt_key = %s
                    RETURNING id, prompt_key, version, metadata, created_at
                    """,
                    (reason, target_id, prompt_key),
                )
                restored = cur.fetchone()
                if not restored:
                    conn.rollback()
                    return None

                cur.execute(
                    """
                    INSERT INTO prompt_promotion_events (
                        prompt_key,
                        decision,
                        from_prompt_version_id,
                        to_prompt_version_id,
                        reason,
                        metadata
                    )
                    VALUES (%s, 'rolled_back', %s, %s, %s, %s)
                    """,
                    (
                        prompt_key,
                        current_active_id,
                        target_id,
                        reason,
                        self._to_jsonb({"source": "rollback_prompt_promotion"}),
                    ),
                )

            conn.commit()

        payload = dict(restored)
        payload["previous_active_prompt_version_id"] = current_active_id
        return payload
