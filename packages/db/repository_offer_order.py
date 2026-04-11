from typing import Any

import psycopg


class OfferOrderRepositoryMixin:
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
                        self._to_jsonb(offer_draft.get("pricing_ladder", [])),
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
                        self._to_jsonb(
                            {
                                "follow_up_cadence": outreach_asset.get("follow_up_cadence", []),
                                "messages": outreach_asset.get("messages", []),
                                "lead_profile": outreach_asset.get("lead_profile", ""),
                                "personalization_tokens": outreach_asset.get("personalization_tokens", []),
                            }
                        ),
                    ),
                )
                campaign_id = int(cur.fetchone()[0])

                cur.execute(
                    """
                    INSERT INTO leads (
                        campaign_id, channel, contact_name, contact_identifier, company, fit_score, status, metadata
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        campaign_id,
                        outreach_asset.get("channel", "email"),
                        "",
                        f"auto-lead-{campaign_id}",
                        "",
                        65.0,
                        "discovered",
                        self._to_jsonb(
                            {
                                "seeded_by": "offer_forge_workflow",
                                "lead_profile": outreach_asset.get("lead_profile", ""),
                                "personalization_tokens": outreach_asset.get("personalization_tokens", []),
                                "offer_name": offer_draft.get("offer_name", ""),
                            }
                        ),
                    ),
                )
                lead_id = int(cur.fetchone()[0])

            conn.commit()

        return {"offer_id": offer_id, "campaign_id": campaign_id, "lead_id": lead_id}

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
                    (offer_id, client_name, status, self._to_jsonb(intake_payload)),
                )
                row = cur.fetchone()
            conn.commit()
        return dict(row)

    def list_offers(self, limit: int = 20, statuses: list[str] | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                if statuses:
                    cur.execute(
                        """
                        SELECT
                            ofr.id,
                            ofr.opportunity_id,
                            ofr.name,
                            ofr.cta,
                            ofr.status,
                            ofr.created_at,
                            op.title AS opportunity_title,
                            op.niche AS opportunity_niche
                        FROM offers ofr
                        LEFT JOIN opportunities op ON ofr.opportunity_id = op.id
                        WHERE ofr.status = ANY(%s)
                        ORDER BY ofr.created_at DESC
                        LIMIT %s
                        """,
                        (statuses, limit),
                    )
                else:
                    cur.execute(
                        """
                        SELECT
                            ofr.id,
                            ofr.opportunity_id,
                            ofr.name,
                            ofr.cta,
                            ofr.status,
                            ofr.created_at,
                            op.title AS opportunity_title,
                            op.niche AS opportunity_niche
                        FROM offers ofr
                        LEFT JOIN opportunities op ON ofr.opportunity_id = op.id
                        ORDER BY ofr.created_at DESC
                        LIMIT %s
                        """,
                        (limit,),
                    )
                return [dict(row) for row in cur.fetchall()]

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

    def list_leads(self, limit: int = 20, statuses: list[str] | None = None) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                if statuses:
                    cur.execute(
                        """
                        SELECT id, campaign_id, channel, contact_name, contact_identifier, company, fit_score, status, metadata, created_at, updated_at
                        FROM leads
                        WHERE status = ANY(%s)
                        ORDER BY created_at DESC
                        LIMIT %s
                        """,
                        (statuses, limit),
                    )
                else:
                    cur.execute(
                        """
                        SELECT id, campaign_id, channel, contact_name, contact_identifier, company, fit_score, status, metadata, created_at, updated_at
                        FROM leads
                        ORDER BY created_at DESC
                        LIMIT %s
                        """,
                        (limit,),
                    )
                return [dict(row) for row in cur.fetchall()]

    def update_lead_status(self, lead_id: int, status: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    UPDATE leads
                    SET status = %s, updated_at = NOW()
                    WHERE id = %s
                    RETURNING id, status, updated_at
                    """,
                    (status, lead_id),
                )
                row = cur.fetchone()
            conn.commit()
        return dict(row) if row else None

    def update_campaign_status(self, campaign_id: int, status: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    UPDATE campaigns
                    SET status = %s, updated_at = NOW()
                    WHERE id = %s
                    RETURNING id, status, updated_at
                    """,
                    (status, campaign_id),
                )
                row = cur.fetchone()
            conn.commit()
        return dict(row) if row else None

    def update_order_status(self, order_id: int, status: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute(
                    """
                    UPDATE orders
                    SET status = %s, updated_at = NOW()
                    WHERE id = %s
                    RETURNING id, status, updated_at
                    """,
                    (status, order_id),
                )
                row = cur.fetchone()
            conn.commit()
        return dict(row) if row else None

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
