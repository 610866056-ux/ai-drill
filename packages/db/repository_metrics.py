from typing import Any

import psycopg


class MetricsRepositoryMixin:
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
            "opportunities": opportunity_pipeline,
            "offers": offer_pipeline,
            "orders": order_pipeline,
        }
        return {"pipeline": pipeline, "weekly": weekly}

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
