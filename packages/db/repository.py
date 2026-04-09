from typing import Any

import psycopg
from psycopg.types.json import Jsonb

from packages.config.settings import Settings


class DatabaseUnavailableError(RuntimeError):
    pass


def _to_jsonb(value: Any) -> Jsonb:
    return Jsonb(value)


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
                                _to_jsonb(signal.get("source_metadata", {})),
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
                            _to_jsonb({"niche": niche}),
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
                            _to_jsonb(cluster.get("evidence", [])),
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
                            _to_jsonb(opportunity["score_components"]),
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
                        _to_jsonb(offer_draft.get("pricing_ladder", [])),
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
                        _to_jsonb({
                            "follow_up_cadence": outreach_asset.get("follow_up_cadence", []),
                            "messages": outreach_asset.get("messages", []),
                            "lead_profile": outreach_asset.get("lead_profile", ""),
                            "personalization_tokens": outreach_asset.get("personalization_tokens", []),
                        }),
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
                    (offer_id, client_name, status, _to_jsonb(intake_payload)),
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
                    (prompt_key, version, body, _to_jsonb(metadata)),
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
                        _to_jsonb(metadata),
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
                        _to_jsonb(metadata),
                    ),
                )
                eval_result_id = int(cur.fetchone()[0])
            conn.commit()
        return {"eval_result_id": eval_result_id}


    def get_dashboard_snapshot(self, window_days: int = 7) -> dict[str, dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    SELECT
                        COUNT(*) FILTER (WHERE status = 'pending_review')::int AS pending_opportunities,
                        COUNT(*) FILTER (WHERE status = 'approved')::int AS approved_opportunities
                    FROM opportunities
                    """
                )
                opportunity_pipeline = dict(cur.fetchone() or {})

                cur.execute(
                    """
                    SELECT
                        COUNT(*) FILTER (WHERE status = 'draft')::int AS draft_offers,
                        COUNT(*)::int AS total_offers
                    FROM offers
                    """
                )
                offer_pipeline = dict(cur.fetchone() or {})

                cur.execute(
                    """
                    SELECT
                        COUNT(*) FILTER (WHERE status = 'new')::int AS new_orders,
                        COUNT(*) FILTER (WHERE status = 'in_progress')::int AS in_progress_orders,
                        COUNT(*) FILTER (WHERE status = 'in_review')::int AS in_review_orders,
                        COUNT(*)::int AS total_orders
                    FROM orders
                    """
                )
                order_pipeline = dict(cur.fetchone() or {})

                cur.execute(
                    """
                    SELECT
                        (SELECT COUNT(*)::int FROM opportunities WHERE created_at >= NOW() - make_interval(days => %s)) AS opportunities_found,
                        (SELECT COUNT(*)::int FROM opportunities WHERE status = 'approved' AND updated_at >= NOW() - make_interval(days => %s)) AS opportunities_approved,
                        (SELECT COUNT(*)::int FROM offers WHERE created_at >= NOW() - make_interval(days => %s)) AS offers_created,
                        (SELECT COUNT(*)::int FROM orders WHERE created_at >= NOW() - make_interval(days => %s)) AS orders_created,
                        (SELECT COUNT(*)::int FROM deliverables WHERE created_at >= NOW() - make_interval(days => %s)) AS deliverables_created,
                        (SELECT COUNT(*)::int FROM prompt_versions WHERE created_at >= NOW() - make_interval(days => %s)) AS prompt_versions_created,
                        (
                            SELECT ROUND(AVG(EXTRACT(EPOCH FROM (d.created_at - o.created_at)) / 3600.0)::numeric, 2)
                            FROM deliverables d
                            JOIN orders o ON o.id = d.order_id
                            WHERE d.created_at >= NOW() - make_interval(days => %s)
                        ) AS avg_delivery_hours
                    """,
                    (
                        window_days,
                        window_days,
                        window_days,
                        window_days,
                        window_days,
                        window_days,
                        window_days,
                    ),
                )
                weekly = dict(cur.fetchone() or {})

        pipeline = {
            'opportunities': opportunity_pipeline,
            'offers': offer_pipeline,
            'orders': order_pipeline,
        }
        return {'pipeline': pipeline, 'weekly': weekly}


    def get_recent_eval_summary(self, window_days: int = 14) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    SELECT
                        workflow_name,
                        COUNT(*)::int AS eval_count,
                        ROUND(AVG(score)::numeric, 2) AS avg_score,
                        MAX(created_at) AS latest_eval_at
                    FROM eval_results
                    WHERE created_at >= NOW() - make_interval(days => %s)
                    GROUP BY workflow_name
                    ORDER BY avg_score DESC NULLS LAST, eval_count DESC
                    """,
                    (window_days,),
                )
                return [dict(row) for row in cur.fetchall()]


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

                prompt_key = target['prompt_key']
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
                        _to_jsonb(metadata or {}),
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
                        _to_jsonb({"source": "rollback_prompt_promotion"}),
                    ),
                )

            conn.commit()

        payload = dict(restored)
        payload["previous_active_prompt_version_id"] = current_active_id
        return payload
