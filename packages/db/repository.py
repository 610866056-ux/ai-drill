from typing import Any

import psycopg

from packages.config.settings import Settings


class DatabaseUnavailableError(RuntimeError):
    pass


class OpportunityRepository:
    def __init__(self, settings: Settings):
        self.settings = settings

    def _connect(self) -> psycopg.Connection:
        try:
            return psycopg.connect(self.settings.postgres_dsn, autocommit=False)
        except Exception as exc:
            raise DatabaseUnavailableError(str(exc)) from exc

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
                                signal.get("source_metadata", {}),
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
                            {"niche": niche},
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
                            cluster.get("evidence", []),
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
                            opportunity["score_components"],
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

    def save_offer_forge_assets(
        self,
        opportunity_id: int,
        offer_draft: dict[str, Any],
        outreach_asset: dict[str, Any],
    ) -> dict[str, int]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO offers (opportunity_id, name, pricing_ladder, scope, exclusions, cta, status)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        opportunity_id,
                        offer_draft.get("offer_name", "Offer Draft"),
                        offer_draft.get("pricing_ladder", []),
                        offer_draft.get("scope", ""),
                        offer_draft.get("exclusions", ""),
                        offer_draft.get("cta", ""),
                        "draft",
                    ),
                )
                offer_id = int(cur.fetchone()[0])

                cur.execute(
                    """
                    INSERT INTO campaigns (offer_id, channel, status, cadence)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        offer_id,
                        outreach_asset.get("channel", "email"),
                        "draft",
                        {
                            "follow_up_cadence": outreach_asset.get("follow_up_cadence", []),
                            "messages": outreach_asset.get("messages", []),
                            "lead_profile": outreach_asset.get("lead_profile", ""),
                            "personalization_tokens": outreach_asset.get("personalization_tokens", []),
                        },
                    ),
                )
                campaign_id = int(cur.fetchone()[0])

            conn.commit()

        return {"offer_id": offer_id, "campaign_id": campaign_id}

    def create_order(
        self,
        offer_id: int,
        client_name: str,
        intake_payload: dict[str, Any],
        status: str = "new",
    ) -> dict[str, Any]:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    INSERT INTO orders (offer_id, client_name, status, intake_payload)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id, offer_id, client_name, status, intake_payload, created_at
                    """,
                    (offer_id, client_name, status, intake_payload),
                )
                row = cur.fetchone()
            conn.commit()
        return dict(row)

    def list_orders(self, limit: int = 20, statuses: list[str] | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                if statuses:
                    cur.execute(
                        """
                        SELECT id, offer_id, client_name, status, intake_payload, created_at, updated_at
                        FROM orders
                        WHERE status = ANY(%s)
                        ORDER BY created_at DESC
                        LIMIT %s
                        """,
                        (statuses, limit),
                    )
                else:
                    cur.execute(
                        """
                        SELECT id, offer_id, client_name, status, intake_payload, created_at, updated_at
                        FROM orders
                        ORDER BY created_at DESC
                        LIMIT %s
                        """,
                        (limit,),
                    )
                return [dict(row) for row in cur.fetchall()]

    def get_order(self, order_id: int) -> dict[str, Any] | None:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    SELECT
                        o.id,
                        o.offer_id,
                        o.client_name,
                        o.status,
                        o.intake_payload,
                        o.created_at,
                        o.updated_at,
                        ofr.name AS offer_name,
                        ofr.scope AS offer_scope,
                        ofr.exclusions AS offer_exclusions,
                        ofr.cta AS offer_cta,
                        op.id AS opportunity_id,
                        op.niche AS opportunity_niche,
                        op.title AS opportunity_title,
                        op.pain_statement AS opportunity_pain_statement,
                        op.promise AS opportunity_promise,
                        op.score_total AS opportunity_score_total
                    FROM orders o
                    LEFT JOIN offers ofr ON o.offer_id = ofr.id
                    LEFT JOIN opportunities op ON ofr.opportunity_id = op.id
                    WHERE o.id = %s
                    LIMIT 1
                    """,
                    (order_id,),
                )
                row = cur.fetchone()
        return dict(row) if row else None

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
                    (prompt_key, version, body, metadata),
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
                        metadata,
                    ),
                )
                eval_result_id = int(cur.fetchone()[0])
            conn.commit()

        return {
            "prompt_version_id": prompt_version_id,
            "eval_result_id": eval_result_id,
        }
