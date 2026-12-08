"""SEO Search Console sites, keywords, daily metrics, insights, actions."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from app.collectors import gsc as gsc_api
from app.db import get_conn, now_iso
from app.services.connections import get_connection, list_connections
from app.services.teams import get_active_team, team_member_ids


def _owner_ids(user_id: int) -> list[int]:
    return team_member_ids(user_id=user_id)


def list_sites_for_user(user_id: int) -> list[dict[str, Any]]:
    ids = _owner_ids(user_id)
    placeholders = ",".join("?" for _ in ids)
    with get_conn() as conn:
        rows = conn.execute(
            f"""
            SELECT s.*, c.label AS connection_label, c.status AS connection_status
            FROM seo_sites s
            LEFT JOIN ad_connections c ON c.id = s.connection_id
            WHERE s.user_id IN ({placeholders})
            ORDER BY s.id ASC
            """,
            (*ids,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_site(site_id: int, *, user_id: int) -> dict[str, Any] | None:
    ids = _owner_ids(user_id)
    placeholders = ",".join("?" for _ in ids)
    with get_conn() as conn:
        row = conn.execute(
            f"""
            SELECT s.*, c.label AS connection_label, c.refresh_token, c.access_token
            FROM seo_sites s
            LEFT JOIN ad_connections c ON c.id = s.connection_id
            WHERE s.id = ? AND s.user_id IN ({placeholders})
            """,
            (site_id, *ids),
        ).fetchone()
    return dict(row) if row else None


def upsert_sites_from_selection(
    user_id: int,
    connection_id: int,
    site_urls: list[str],
) -> list[dict[str, Any]]:
    """Activate selected GSC properties for a connection; deactivate omitted ones."""
    conn_row = get_connection(
        user_id, "google_search_console", connection_id=connection_id
    )
    if not conn_row:
        raise ValueError("Search Console 연결을 찾을 수 없습니다.")

    available = [
        str(a.get("site_url") if isinstance(a, dict) else a).strip()
        for a in (conn_row.get("meta") or {}).get("available_sites") or []
    ]
    available = [a for a in available if a]
    selected: list[str] = []
    for raw in site_urls:
        url = str(raw or "").strip()
        if not url:
            continue
        if available and url not in available:
            continue
        if url not in selected:
            selected.append(url)

    if not selected:
        raise ValueError("추적할 사이트를 하나 이상 선택하세요.")

    team = get_active_team(user_id=user_id)
    team_id = int(team["id"]) if team else None
    ts = now_iso()
    label_by_url = {
        str(a.get("site_url")): str(a.get("site_url"))
        for a in (conn_row.get("meta") or {}).get("available_sites") or []
        if isinstance(a, dict) and a.get("site_url")
    }

    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id, site_url FROM seo_sites WHERE connection_id = ?",
            (connection_id,),
        ).fetchall()
        by_url = {str(r["site_url"]): int(r["id"]) for r in existing}

        for url in selected:
            if url in by_url:
                conn.execute(
                    """
                    UPDATE seo_sites
                    SET status = 'active', team_id = ?, label = ?, updated_at = ?, last_error = NULL
                    WHERE id = ?
                    """,
                    (team_id, label_by_url.get(url) or url, ts, by_url[url]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO seo_sites (
                        user_id, team_id, connection_id, site_url, label,
                        status, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, 'active', ?, ?)
                    """,
                    (
                        user_id,
                        team_id,
                        connection_id,
                        url,
                        label_by_url.get(url) or url,
                        ts,
                        ts,
                    ),
                )

        # deactivate sites removed from selection for this connection
        for url, sid in by_url.items():
            if url not in selected:
                conn.execute(
                    "UPDATE seo_sites SET status = 'inactive', updated_at = ? WHERE id = ?",
                    (ts, sid),
                )

    from app.services.oauth import save_gsc_connection

    save_gsc_connection(
        user_id,
        {
            "refresh_token": conn_row.get("refresh_token"),
            "access_token": conn_row.get("access_token"),
            "available_sites": (conn_row.get("meta") or {}).get("available_sites") or [],
            "connection_key": conn_row.get("connection_key"),
            "label": conn_row.get("label"),
        },
        selected_site_urls=selected,
        status="connected",
        connection_key=str(conn_row.get("connection_key") or "default"),
        label=str(conn_row.get("label") or ""),
    )
    return [s for s in list_sites_for_user(user_id) if int(s["connection_id"]) == connection_id]


def list_keywords(site_id: int, *, user_id: int, active_only: bool = True) -> list[dict[str, Any]]:
    site = get_site(site_id, user_id=user_id)
    if not site:
        return []
    with get_conn() as conn:
        if active_only:
            rows = conn.execute(
                """
                SELECT * FROM seo_tracked_keywords
                WHERE site_id = ? AND active = 1
                ORDER BY keyword COLLATE NOCASE ASC
                """,
                (site_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM seo_tracked_keywords
                WHERE site_id = ?
                ORDER BY active DESC, keyword COLLATE NOCASE ASC
                """,
                (site_id,),
            ).fetchall()
    return [dict(r) for r in rows]


def add_keyword(
    site_id: int,
    keyword: str,
    *,
    user_id: int,
    target_url: str = "",
) -> dict[str, Any]:
    site = get_site(site_id, user_id=user_id)
    if not site:
        raise ValueError("사이트를 찾을 수 없습니다.")
    kw = " ".join((keyword or "").split()).strip().lower()
    if not kw:
        raise ValueError("검색어를 입력하세요.")
    if len(kw) > 200:
        raise ValueError("검색어가 너무 깁니다.")
    target = (target_url or "").strip()
    ts = now_iso()
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id FROM seo_tracked_keywords WHERE site_id = ? AND keyword = ?",
            (site_id, kw),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE seo_tracked_keywords
                SET active = 1, target_url = CASE WHEN ? != '' THEN ? ELSE target_url END,
                    updated_at = ?
                WHERE id = ?
                """,
                (target, target, ts, int(existing["id"])),
            )
            kid = int(existing["id"])
        else:
            cur = conn.execute(
                """
                INSERT INTO seo_tracked_keywords (
                    site_id, user_id, keyword, target_url, active, created_at, updated_at
                ) VALUES (?, ?, ?, ?, 1, ?, ?)
                """,
                (site_id, user_id, kw, target, ts, ts),
            )
            kid = int(cur.lastrowid)
        row = conn.execute(
            "SELECT * FROM seo_tracked_keywords WHERE id = ?", (kid,)
        ).fetchone()
    return dict(row) if row else {}


def deactivate_keyword(keyword_id: int, *, user_id: int) -> bool:
    ids = _owner_ids(user_id)
    placeholders = ",".join("?" for _ in ids)
    ts = now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            f"""
            UPDATE seo_tracked_keywords
            SET active = 0, updated_at = ?
            WHERE id = ? AND user_id IN ({placeholders})
            """,
            (ts, keyword_id, *ids),
        )
        return cur.rowcount > 0


def default_metric_date() -> str:
    return gsc_api.gsc_data_date(lag_days=3).isoformat()


def list_daily_rows(
    site_id: int,
    *,
    user_id: int,
    metric_date: str | None = None,
) -> list[dict[str, Any]]:
    site = get_site(site_id, user_id=user_id)
    if not site:
        return []
    day = metric_date or latest_metric_date(site_id) or default_metric_date()
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT d.*, k.target_url, k.active AS keyword_active,
                   (
                     SELECT a.title FROM seo_actions a
                     WHERE a.keyword_id = d.keyword_id AND a.metric_date = d.metric_date
                     ORDER BY a.id DESC LIMIT 1
                   ) AS latest_action
            FROM seo_keyword_daily d
            JOIN seo_tracked_keywords k ON k.id = d.keyword_id
            WHERE d.site_id = ? AND d.metric_date = ?
            ORDER BY d.impressions DESC, d.keyword COLLATE NOCASE ASC
            """,
            (site_id, day),
        ).fetchall()
    return [dict(r) for r in rows]


def latest_metric_date(site_id: int) -> str | None:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT metric_date FROM seo_keyword_daily
            WHERE site_id = ?
            ORDER BY metric_date DESC LIMIT 1
            """,
            (site_id,),
        ).fetchone()
    return str(row["metric_date"]) if row else None


def upsert_daily_row(
    *,
    site_id: int,
    keyword_id: int,
    metric_date: str,
    keyword: str,
    impressions: int,
    clicks: int,
    ctr: float,
    position: float,
    top_page: str = "",
    engine: str = "google",
) -> None:
    ts = now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO seo_keyword_daily (
                site_id, keyword_id, metric_date, engine, keyword,
                impressions, clicks, ctr, position, top_page, fetched_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(site_id, keyword_id, metric_date, engine) DO UPDATE SET
                keyword = excluded.keyword,
                impressions = excluded.impressions,
                clicks = excluded.clicks,
                ctr = excluded.ctr,
                position = excluded.position,
                top_page = excluded.top_page,
                fetched_at = excluded.fetched_at
            """,
            (
                site_id,
                keyword_id,
                metric_date,
                engine,
                keyword,
                impressions,
                clicks,
                ctr,
                position,
                top_page or "",
                ts,
            ),
        )


def replace_query_insights(
    site_id: int,
    rows: list[dict[str, Any]],
    *,
    period_days: int = 28,
) -> None:
    ts = now_iso()
    with get_conn() as conn:
        conn.execute(
            "DELETE FROM seo_query_insights WHERE site_id = ? AND period_days = ?",
            (site_id, period_days),
        )
        for row in rows:
            query = str(row.get("query") or "").strip()
            if not query:
                continue
            conn.execute(
                """
                INSERT INTO seo_query_insights (
                    site_id, query, page, period_days,
                    impressions, clicks, ctr, position, refreshed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    site_id,
                    query.lower(),
                    str(row.get("page") or ""),
                    period_days,
                    int(row.get("impressions") or 0),
                    int(row.get("clicks") or 0),
                    float(row.get("ctr") or 0),
                    float(row.get("position") or 0),
                    ts,
                ),
            )


def discover_keywords(site_id: int, *, user_id: int, limit: int = 30) -> list[dict[str, Any]]:
    site = get_site(site_id, user_id=user_id)
    if not site:
        return []
    tracked = {k["keyword"] for k in list_keywords(site_id, user_id=user_id)}
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM seo_query_insights
            WHERE site_id = ? AND period_days = 28
            ORDER BY impressions DESC
            LIMIT 200
            """,
            (site_id,),
        ).fetchall()
    if not rows:
        return []

    avg_ctr = 0.0
    total_imp = sum(int(r["impressions"] or 0) for r in rows)
    total_clicks = sum(int(r["clicks"] or 0) for r in rows)
    if total_imp > 0:
        avg_ctr = total_clicks / total_imp

    suggestions: list[dict[str, Any]] = []
    for r in rows:
        q = str(r["query"] or "")
        if not q or q in tracked:
            continue
        impressions = int(r["impressions"] or 0)
        clicks = int(r["clicks"] or 0)
        ctr = float(r["ctr"] or 0)
        position = float(r["position"] or 0)
        reasons: list[str] = []
        if impressions >= 20:
            reasons.append("노출 상위·미추적")
        if avg_ctr > 0 and ctr < avg_ctr * 0.7 and impressions >= 10:
            reasons.append("CTR 낮음")
        if 4.0 <= position <= 15.0:
            reasons.append("순위 4~15")
        if not reasons:
            if impressions < 5:
                continue
            reasons.append("노출 있음")
        suggestions.append(
            {
                "query": q,
                "impressions": impressions,
                "clicks": clicks,
                "ctr": ctr,
                "position": position,
                "reasons": reasons,
            }
        )
        if len(suggestions) >= limit:
            break
    return suggestions


def create_seo_action(
    *,
    user_id: int,
    site_id: int,
    title: str,
    keyword_id: int | None = None,
    metric_date: str | None = None,
    notes: str = "",
    create_task: bool = True,
) -> dict[str, Any]:
    site = get_site(site_id, user_id=user_id)
    if not site:
        raise ValueError("사이트를 찾을 수 없습니다.")
    title = (title or "").strip()
    if not title:
        raise ValueError("조치 제목을 입력하세요.")

    keyword_label = ""
    if keyword_id:
        with get_conn() as conn:
            kw = conn.execute(
                "SELECT keyword FROM seo_tracked_keywords WHERE id = ? AND site_id = ?",
                (keyword_id, site_id),
            ).fetchone()
        if kw:
            keyword_label = str(kw["keyword"])

    task_id = None
    if create_task:
        from app.services.tasks import create_task

        task_title = title
        if keyword_label and keyword_label not in title:
            task_title = f"[SEO] {keyword_label} · {title}"
        elif not title.startswith("[SEO]"):
            task_title = f"[SEO] {title}"
        note_bits = [f"사이트: {site.get('site_url')}"]
        if notes:
            note_bits.append(notes)
        visibility = "team" if get_active_team(user_id=user_id) else "personal"
        task = create_task(
            task_title,
            category="schedule",
            due_date=date.today().isoformat(),
            notes="\n".join(note_bits),
            visibility=visibility,
            user_id=user_id,
        )
        task_id = int(task["id"])

    ts = now_iso()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO seo_actions (
                site_id, keyword_id, user_id, metric_date, title, notes, task_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                site_id,
                keyword_id,
                user_id,
                metric_date,
                title,
                notes or "",
                task_id,
                ts,
            ),
        )
        aid = int(cur.lastrowid)
        row = conn.execute("SELECT * FROM seo_actions WHERE id = ?", (aid,)).fetchone()
    return dict(row) if row else {}


def list_actions_for_date(
    site_id: int, *, user_id: int, metric_date: str
) -> list[dict[str, Any]]:
    if not get_site(site_id, user_id=user_id):
        return []
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM seo_actions
            WHERE site_id = ? AND metric_date = ?
            ORDER BY id DESC
            """,
            (site_id, metric_date),
        ).fetchall()
    return [dict(r) for r in rows]


def _connection_for_site(site: dict[str, Any]) -> dict[str, Any] | None:
    cid = site.get("connection_id")
    if not cid:
        return None
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM ad_connections WHERE id = ?", (int(cid),)
        ).fetchone()
    return dict(row) if row else None


def sync_site(
    site_id: int,
    *,
    user_id: int | None = None,
    metric_date: str | None = None,
) -> dict[str, Any]:
    """Pull one day of tracked-keyword metrics + refresh 28d insights."""
    with get_conn() as conn:
        site_row = conn.execute(
            "SELECT * FROM seo_sites WHERE id = ?", (site_id,)
        ).fetchone()
    if not site_row:
        raise ValueError("사이트를 찾을 수 없습니다.")
    site = dict(site_row)
    if user_id is not None and int(site["user_id"]) not in set(_owner_ids(user_id)):
        raise ValueError("사이트 권한이 없습니다.")

    connection = _connection_for_site(site)
    if not connection or not connection.get("refresh_token"):
        raise RuntimeError("Search Console 토큰이 없습니다. 다시 연결하세요.")

    day = metric_date or default_metric_date()
    site_url = str(site["site_url"])
    refresh = str(connection["refresh_token"])

    try:
        day_rows = gsc_api.fetch_query_day(refresh, site_url, day)
        by_query = {str(r.get("query") or "").lower(): r for r in day_rows}

        keywords = []
        with get_conn() as conn:
            keywords = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT * FROM seo_tracked_keywords
                    WHERE site_id = ? AND active = 1
                    """,
                    (site_id,),
                ).fetchall()
            ]

        for kw in keywords:
            key = str(kw["keyword"]).lower()
            hit = by_query.get(key)
            if hit:
                upsert_daily_row(
                    site_id=site_id,
                    keyword_id=int(kw["id"]),
                    metric_date=day,
                    keyword=key,
                    impressions=int(hit.get("impressions") or 0),
                    clicks=int(hit.get("clicks") or 0),
                    ctr=float(hit.get("ctr") or 0),
                    position=float(hit.get("position") or 0),
                    top_page=str(hit.get("top_page") or ""),
                )
            else:
                upsert_daily_row(
                    site_id=site_id,
                    keyword_id=int(kw["id"]),
                    metric_date=day,
                    keyword=key,
                    impressions=0,
                    clicks=0,
                    ctr=0.0,
                    position=0.0,
                    top_page="",
                )

        insight_rows = gsc_api.fetch_query_insights(
            refresh, site_url, end_date=day, period_days=28
        )
        replace_query_insights(site_id, insight_rows, period_days=28)

        ts = now_iso()
        with get_conn() as conn:
            conn.execute(
                """
                UPDATE seo_sites
                SET last_synced_at = ?, last_error = NULL, updated_at = ?, status = 'active'
                WHERE id = ?
                """,
                (ts, ts, site_id),
            )
        return {
            "ok": True,
            "site_id": site_id,
            "metric_date": day,
            "keywords": len(keywords),
            "insight_rows": len(insight_rows),
        }
    except Exception as exc:  # noqa: BLE001
        ts = now_iso()
        with get_conn() as conn:
            conn.execute(
                """
                UPDATE seo_sites
                SET last_error = ?, updated_at = ?, status = 'error'
                WHERE id = ?
                """,
                (str(exc)[:400], ts, site_id),
            )
        raise


def sync_all_sites(*, metric_date: str | None = None) -> dict[str, Any]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id FROM seo_sites WHERE status != 'inactive' ORDER BY id ASC"
        ).fetchall()
    results: list[dict[str, Any]] = []
    ok = 0
    for row in rows:
        sid = int(row["id"])
        try:
            results.append(sync_site(sid, metric_date=metric_date))
            ok += 1
        except Exception as exc:  # noqa: BLE001
            results.append({"ok": False, "site_id": sid, "error": str(exc)[:300]})
    return {
        "ok": ok == len(rows),
        "synced": ok,
        "total": len(rows),
        "metric_date": metric_date or default_metric_date(),
        "results": results,
    }


def seo_page_context(user_id: int, *, site_id: int | None = None, metric_date: str | None = None) -> dict[str, Any]:
    sites = [s for s in list_sites_for_user(user_id) if s.get("status") != "inactive"]
    gsc_conns = list_connections(user_id, "google_search_console", include_team=True)
    connected = any(
        c.get("status") == "connected" and (c.get("account_ids_list") or c.get("refresh_token"))
        for c in gsc_conns
    )

    active_site = None
    if site_id:
        active_site = next((s for s in sites if int(s["id"]) == int(site_id)), None)
    if active_site is None and sites:
        active_site = sites[0]

    day = metric_date
    daily: list[dict[str, Any]] = []
    keywords: list[dict[str, Any]] = []
    discoveries: list[dict[str, Any]] = []
    if active_site:
        day = day or latest_metric_date(int(active_site["id"])) or default_metric_date()
        daily = list_daily_rows(int(active_site["id"]), user_id=user_id, metric_date=day)
        keywords = list_keywords(int(active_site["id"]), user_id=user_id)
        discoveries = discover_keywords(int(active_site["id"]), user_id=user_id)

    # fill table with tracked keywords even if no daily row yet
    if active_site and keywords:
        have = {int(r["keyword_id"]) for r in daily}
        for kw in keywords:
            if int(kw["id"]) in have:
                continue
            daily.append(
                {
                    "engine": "google",
                    "keyword": kw["keyword"],
                    "keyword_id": kw["id"],
                    "impressions": None,
                    "clicks": None,
                    "ctr": None,
                    "position": None,
                    "top_page": "",
                    "target_url": kw.get("target_url") or "",
                    "metric_date": day,
                    "latest_action": None,
                    "missing": True,
                }
            )

    prev_day = None
    next_day = None
    if day:
        d = date.fromisoformat(day)
        prev_day = (d - timedelta(days=1)).isoformat()
        nxt = d + timedelta(days=1)
        if nxt <= gsc_api.gsc_data_date(lag_days=3):
            next_day = nxt.isoformat()

    return {
        "sites": sites,
        "active_site": active_site,
        "metric_date": day,
        "default_metric_date": default_metric_date(),
        "prev_day": prev_day,
        "next_day": next_day,
        "daily": daily,
        "keywords": keywords,
        "discoveries": discoveries,
        "gsc_connected": connected,
        "gsc_connections": gsc_conns,
        "alerts": [
            s.get("last_error")
            for s in sites
            if s.get("last_error") and s.get("status") == "error"
        ],
    }
