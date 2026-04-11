from typing import Any

import psycopg


class DiscoveryRepositoryMixin:
    def save_discovery_run(
        self,
        niche: str,
        signals: list[dict[str, Any]],
        clusters: list[dict[str, Any]],
        opportunities: list[dict[str, Any]],
    ) -> dict[str, Any]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                source_ids: dict[tuple[str, str], int] = {}
                for signal in signals:
                    source_name = signal.get("source", "unknown")
                    source_url = signal.get("source_url", "")
                    key = (source_name, source_url)
                    source_id = source_ids.get(key)
                    if source_id is None:
                        cur.execute(
                            """
                            INSERT INTO signal_sources (name, base_url, source_type, metadata)
                            VALUES (%s, %s, %s, %s)
                            ON CONFLICT (name, base_url)
                            DO UPDATE SET source_type = EXCLUDED.source_type
                            RETURNING id
                            """,
                            (
                                source_name,
                                source_url,
                                signal.get("source_type", "public_web"),
                                self._to_jsonb(signal.get("source_metadata", {})),
                            ),
                        )
                        source_id = int(cur.fetchone()[0])
                        source_ids[key] = source_id

                    cur.execute(
                        """
                        INSERT INTO signal_items (source_id, external_id, title, body, url, collected_at, metadata)
                        VALUES (%s, %s, %s, %s, %s, NOW(), %s)
                        """,
                        (
                            source_id,
                            signal.get("external_id"),
                            signal.get("title", ""),
                            signal.get("text", ""),
                            signal.get("url", ""),
                            self._to_jsonb({"niche": niche}),
                        ),
                    )

                cluster_id_by_key: dict[str, int] = {}
                for cluster in clusters:
                    cluster_key = cluster["cluster_key"]
                    cur.execute(
                        """
                        INSERT INTO clusters (niche, cluster_key, label, pain_summary, evidence_count, evidence)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        ON CONFLICT (niche, cluster_key)
                        DO UPDATE
                        SET
                            label = EXCLUDED.label,
                            pain_summary = EXCLUDED.pain_summary,
                            evidence_count = EXCLUDED.evidence_count,
                            evidence = EXCLUDED.evidence
                        RETURNING id
                        """,
                        (
                            niche,
                            cluster_key,
                            cluster.get("label", cluster_key),
                            cluster.get("pain_summary", ""),
                            cluster.get("signal_count", 0),
                            self._to_jsonb(cluster.get("evidence", [])),
                        ),
                    )
                    cluster_id_by_key[cluster_key] = int(cur.fetchone()[0])

                inserted_opportunity_ids: list[int] = []
                for opportunity in opportunities:
                    cluster_id = cluster_id_by_key.get(opportunity["cluster_key"])
                    cur.execute(
                        """
                        INSERT INTO opportunities (
                            niche, cluster_id, title, pain_statement, promise, score_total, score_components, status
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                        """,
                        (
                            niche,
                            cluster_id,
                            opportunity["title"],
                            opportunity["pain_statement"],
                            opportunity["promise"],
                            opportunity["total_score"],
                            self._to_jsonb(opportunity["score_components"]),
                            "pending_review",
                        ),
                    )
                    inserted_opportunity_ids.append(int(cur.fetchone()[0]))

            conn.commit()

        return {"opportunity_ids": inserted_opportunity_ids}

    def list_pending_opportunities(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    SELECT id, title, pain_statement, promise, score_total, status, created_at
                    FROM opportunities
                    WHERE status = 'pending_review'
                    ORDER BY score_total DESC, created_at DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
                return [dict(row) for row in cur.fetchall()]

    def approve_opportunity(self, opportunity_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    UPDATE opportunities
                    SET status = 'approved', updated_at = NOW()
                    WHERE id = %s
                    RETURNING id, status, updated_at
                    """,
                    (opportunity_id,),
                )
                row = cur.fetchone()
            conn.commit()
        return dict(row) if row else None

    def list_approved_opportunities(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    SELECT id, niche, title, pain_statement, promise, score_total, score_components, status, created_at
                    FROM opportunities
                    WHERE status = 'approved'
                    ORDER BY score_total DESC, created_at DESC
                    LIMIT %s
                    """,
                    (limit,),
                )
                return [dict(row) for row in cur.fetchall()]

    def get_approved_opportunity(self, opportunity_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    SELECT id, niche, title, pain_statement, promise, score_total, score_components, status, created_at
                    FROM opportunities
                    WHERE id = %s AND status = 'approved'
                    LIMIT 1
                    """,
                    (opportunity_id,),
                )
                row = cur.fetchone()
        return dict(row) if row else None
