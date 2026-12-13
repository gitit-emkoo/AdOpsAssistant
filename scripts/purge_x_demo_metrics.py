"""Remove fake/demo X (and TikTok) metric rows that caused false alerts."""

from __future__ import annotations

from app.db import get_conn


def main() -> None:
    with get_conn() as conn:
        cur = conn.execute(
            """
            DELETE FROM metric_snapshots
            WHERE platform IN ('x_ads', 'tiktok_ads')
              AND (
                COALESCE(entity_id, '') = '__empty__'
                OR raw_json LIKE '%"source": "demo"%'
                OR raw_json LIKE '%"source":"demo"%'
                OR COALESCE(entity_id, '') LIKE 'demo-%'
              )
            """
        )
        removed = cur.rowcount
        # also drop leftover spend_drop alerts for those platforms (today/yesterday style)
        cur2 = conn.execute(
            """
            DELETE FROM alert_events
            WHERE fingerprint LIKE '%|spend_drop|x_ads'
               OR fingerprint LIKE '%|spend_spike|x_ads'
               OR fingerprint LIKE '%|ctr_soft|x_ads'
               OR fingerprint LIKE '%|spend_drop|tiktok_ads'
               OR fingerprint LIKE '%|spend_spike|tiktok_ads'
               OR fingerprint LIKE '%|ctr_soft|tiktok_ads'
            """
        )
        alerts = cur2.rowcount
    print(f"purged_metrics={removed} purged_alerts={alerts}")


if __name__ == "__main__":
    main()
