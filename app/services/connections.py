"""Per-user ad platform connections (OAuth tokens). Supports multiple logins per platform."""

from __future__ import annotations

import json
import secrets
from datetime import datetime, timedelta
from typing import Any

from app.config import Settings, get_settings
from app.db import get_conn, now_iso, row_to_dict


def _split_accounts(raw: str) -> list[str]:
    ids: list[str] = []
    for part in (raw or "").replace(";", ",").split(","):
        value = part.strip()
        if value:
            ids.append(value)
    return ids


def _parse_json(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _enrich(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if not row:
        return None
    item = dict(row)
    item["account_ids_list"] = _split_accounts(item.get("account_ids") or "")
    item["meta"] = _parse_json(item.get("meta_json"))
    item["has_access_token"] = bool(item.get("access_token"))
    item["has_refresh_token"] = bool(item.get("refresh_token"))
    return item


def list_connections(
    user_id: int,
    platform: str | None = None,
    *,
    include_team: bool = False,
) -> list[dict[str, Any]]:
    user_ids = [int(user_id)]
    if include_team:
        from app.services.teams import team_member_ids

        user_ids = team_member_ids(user_id=user_id)
    placeholders = ",".join("?" for _ in user_ids)
    with get_conn() as conn:
        if platform:
            rows = conn.execute(
                f"""
                SELECT * FROM ad_connections
                WHERE user_id IN ({placeholders}) AND platform = ?
                ORDER BY id ASC
                """,
                (*user_ids, platform),
            ).fetchall()
        else:
            rows = conn.execute(
                f"""
                SELECT * FROM ad_connections
                WHERE user_id IN ({placeholders})
                ORDER BY platform, id ASC
                """,
                (*user_ids,),
            ).fetchall()
    return [_enrich(dict(r)) for r in rows if r]  # type: ignore[misc]


def get_connection(
    user_id: int,
    platform: str,
    *,
    connection_id: int | None = None,
    connection_key: str | None = None,
) -> dict[str, Any] | None:
    with get_conn() as conn:
        if connection_id is not None:
            row = conn.execute(
                """
                SELECT * FROM ad_connections
                WHERE id = ? AND user_id = ? AND platform = ?
                """,
                (connection_id, user_id, platform),
            ).fetchone()
        elif connection_key is not None:
            row = conn.execute(
                """
                SELECT * FROM ad_connections
                WHERE user_id = ? AND platform = ? AND connection_key = ?
                """,
                (user_id, platform, connection_key),
            ).fetchone()
        else:
            # 하위 호환: 첫 번째(가장 오래된) 연결
            row = conn.execute(
                """
                SELECT * FROM ad_connections
                WHERE user_id = ? AND platform = ?
                ORDER BY id ASC LIMIT 1
                """,
                (user_id, platform),
            ).fetchone()
    return _enrich(row_to_dict(row))


def upsert_connection(
    user_id: int,
    platform: str,
    *,
    connection_key: str = "default",
    label: str = "",
    access_token: str | None = None,
    refresh_token: str | None = None,
    expires_at: str | None = None,
    account_ids: str | list[str] | None = None,
    login_customer_id: str | None = None,
    status: str = "connected",
    meta_json: dict | None = None,
) -> dict[str, Any]:
    connection_key = (connection_key or "default").strip() or "default"
    label = label or ""
    if isinstance(account_ids, list):
        account_ids = ",".join(account_ids)
    account_ids = account_ids or ""
    login_customer_id = login_customer_id or ""
    now = now_iso()
    payload = json.dumps(meta_json or {}, ensure_ascii=False)
    with get_conn() as conn:
        existing = conn.execute(
            """
            SELECT id FROM ad_connections
            WHERE user_id = ? AND platform = ? AND connection_key = ?
            """,
            (user_id, platform, connection_key),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE ad_connections SET
                    label = CASE WHEN ? != '' THEN ? ELSE label END,
                    access_token = COALESCE(?, access_token),
                    refresh_token = COALESCE(?, refresh_token),
                    expires_at = ?,
                    account_ids = ?,
                    login_customer_id = ?,
                    status = ?,
                    meta_json = ?,
                    updated_at = ?
                WHERE user_id = ? AND platform = ? AND connection_key = ?
                """,
                (
                    label,
                    label,
                    access_token,
                    refresh_token,
                    expires_at,
                    account_ids,
                    login_customer_id,
                    status,
                    payload,
                    now,
                    user_id,
                    platform,
                    connection_key,
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO ad_connections (
                    user_id, platform, connection_key, label,
                    access_token, refresh_token, expires_at,
                    account_ids, login_customer_id, status, meta_json,
                    updated_at, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    platform,
                    connection_key,
                    label,
                    access_token,
                    refresh_token,
                    expires_at,
                    account_ids,
                    login_customer_id,
                    status,
                    payload,
                    now,
                    now,
                ),
            )
    return get_connection(user_id, platform, connection_key=connection_key) or {}


def delete_connection(
    user_id: int,
    platform: str,
    *,
    connection_id: int | None = None,
) -> bool:
    with get_conn() as conn:
        if connection_id is not None:
            cur = conn.execute(
                "DELETE FROM ad_connections WHERE id = ? AND user_id = ? AND platform = ?",
                (connection_id, user_id, platform),
            )
        else:
            cur = conn.execute(
                "DELETE FROM ad_connections WHERE user_id = ? AND platform = ?",
                (user_id, platform),
            )
        return cur.rowcount > 0


def save_oauth_state(
    user_id: int, platform: str, payload: dict[str, Any] | None = None
) -> str:
    state = secrets.token_urlsafe(24)
    # Google/Meta 동의 화면에서 계정·권한 선택이 길어질 수 있어 여유 있게 둠
    expires = (datetime.utcnow() + timedelta(minutes=60)).isoformat(timespec="seconds")
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO oauth_states (state, user_id, platform, payload, expires_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                state,
                user_id,
                platform,
                json.dumps(payload or {}, ensure_ascii=False),
                expires,
                now_iso(),
            ),
        )
    return state


def consume_oauth_state(state: str, platform: str) -> tuple[int, dict[str, Any]] | None:
    now = datetime.utcnow().isoformat(timespec="seconds")
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT user_id, expires_at, payload FROM oauth_states
            WHERE state = ? AND platform = ?
            """,
            (state, platform),
        ).fetchone()
        conn.execute("DELETE FROM oauth_states WHERE state = ?", (state,))
        if not row:
            return None
        if str(row["expires_at"]) < now:
            return None
        return int(row["user_id"]), _parse_json(row["payload"] if "payload" in row.keys() else "{}")


def recent_platform_connection(
    platform: str,
    *,
    within_minutes: int = 10,
    user_id: int | None = None,
) -> dict[str, Any] | None:
    """OAuth 콜백 중복 호출 시, 방금 저장된 연결이 있는지 확인."""
    cutoff = (datetime.utcnow() - timedelta(minutes=within_minutes)).isoformat(
        timespec="seconds"
    )
    with get_conn() as conn:
        if user_id is not None:
            row = conn.execute(
                """
                SELECT * FROM ad_connections
                WHERE platform = ? AND user_id = ? AND updated_at >= ?
                ORDER BY updated_at DESC LIMIT 1
                """,
                (platform, user_id, cutoff),
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT * FROM ad_connections
                WHERE platform = ? AND updated_at >= ?
                ORDER BY updated_at DESC LIMIT 1
                """,
                (platform, cutoff),
            ).fetchone()
    return dict(row) if row else None


def settings_from_connection(conn: dict[str, Any], base: Settings | None = None) -> Settings:
    """한 OAuth 연결 → Settings 오버레이."""
    settings = base or get_settings()
    updates: dict[str, Any] = {}
    platform = conn.get("platform")
    if platform == "meta" and conn.get("access_token"):
        updates["meta_access_token"] = conn["access_token"]
        if conn.get("account_ids"):
            updates["meta_ad_account_id"] = conn["account_ids"]
        if conn.get("expires_at"):
            updates["meta_token_expires_at"] = conn["expires_at"]
    if platform == "google_ads" and conn.get("refresh_token"):
        updates["google_ads_refresh_token"] = conn["refresh_token"]
        accounts = _split_accounts(conn.get("account_ids") or "")
        if accounts:
            updates["google_ads_customer_id"] = ",".join(accounts)
        if conn.get("login_customer_id"):
            updates["google_ads_login_customer_id"] = conn["login_customer_id"]
    if platform == "x_ads" and (conn.get("access_token") or conn.get("refresh_token")):
        if conn.get("access_token"):
            updates["x_access_token"] = conn["access_token"]
        if conn.get("refresh_token"):
            updates["x_refresh_token"] = conn["refresh_token"]
        accounts = _split_accounts(conn.get("account_ids") or "")
        if accounts:
            updates["x_ad_account_id"] = ",".join(accounts)
        if conn.get("expires_at"):
            updates["x_token_expires_at"] = conn["expires_at"]
    if platform == "tiktok_ads" and conn.get("access_token"):
        updates["tiktok_access_token"] = conn["access_token"]
        accounts = _split_accounts(conn.get("account_ids") or "")
        if accounts:
            updates["tiktok_advertiser_id"] = ",".join(accounts)
    if not updates:
        return settings
    return settings.model_copy(update=updates)


def _account_id_key(platform: str, account_id: str) -> str:
    raw = str(account_id or "").strip()
    if platform == "meta":
        return raw[4:] if raw.startswith("act_") else raw
    if platform == "google_ads":
        return raw.replace("-", "")
    return raw


def settings_for_platform_account(
    user_id: int | None,
    platform: str,
    account_id: str | None,
    *,
    base: Settings | None = None,
) -> Settings:
    """광고계정 ID에 맞는 OAuth 연결 Settings. 없으면 첫 연결/기본값."""
    settings = base or get_settings()
    if not user_id:
        return settings
    plat = (platform or "").strip().lower()
    if plat in {"google", "googleads"}:
        plat = "google_ads"
    if plat in {"facebook"}:
        plat = "meta"
    overlays = settings_overlays_for_platform(int(user_id), plat)
    if not overlays:
        return settings_for_user(int(user_id))
    wanted = _account_id_key(plat, account_id or "")
    if wanted:
        for overlay in overlays:
            ids: list[str] = []
            if plat == "meta":
                ids = list(overlay.meta_ad_account_ids)
            elif plat == "google_ads":
                ids = list(overlay.google_ads_customer_ids)
            elif plat == "x_ads":
                ids = list(getattr(overlay, "x_ad_account_ids", []) or [])
            elif plat == "tiktok_ads":
                ids = list(getattr(overlay, "tiktok_advertiser_ids", []) or [])
            keys = {_account_id_key(plat, i) for i in ids}
            if wanted in keys:
                return overlay
    return overlays[0]


def settings_overlays_for_platform(user_id: int | None, platform: str) -> list[Settings]:
    """수집용: 연결된 모든 로그인 Settings.

    사용자 스코프(user_id 있음)인데 연결이 없으면 빈 목록 — .env 운영자 토큰으로
    신규 계정 대시보드에 만료 경고가 뜨지 않게 한다.
    크론/전역(user_id 없음)만 .env 폴백.
    """
    base = get_settings()
    if not user_id:
        return [base]
    connected = [
        c
        for c in list_connections(user_id, platform, include_team=True)
        if c
        and c.get("status") == "connected"
        and (
            (platform == "meta" and c.get("access_token") and c.get("account_ids_list"))
            or (
                platform == "google_ads"
                and c.get("refresh_token")
                and c.get("account_ids_list")
            )
            or (
                platform == "google_search_console"
                and c.get("refresh_token")
            )
            or (
                platform == "x_ads"
                and (c.get("refresh_token") or c.get("access_token"))
                and c.get("account_ids_list")
            )
            or (
                platform == "tiktok_ads"
                and c.get("access_token")
                and c.get("account_ids_list")
            )
        )
    ]
    if not connected:
        return []
    if platform == "x_ads":
        overlays: list[Settings] = []
        for c in connected:
            try:
                from app.services.oauth import refresh_x_connection_tokens

                refreshed = refresh_x_connection_tokens(int(user_id), c, base)
                overlays.append(settings_from_connection(refreshed, base))
            except Exception:  # noqa: BLE001
                overlays.append(settings_from_connection(c, base))
        return overlays
    return [settings_from_connection(c, base) for c in connected]


def settings_for_user(user_id: int | None) -> Settings:
    """대시보드 등 단일 Settings가 필요할 때 — 연결 계정 ID를 합치고 토큰은 첫 연결.
    활성 팀이 있으면 팀원 광고 연동도 합친다.
    """
    settings = get_settings()
    if not user_id:
        return settings
    updates: dict[str, Any] = {}
    meta_conns = [
        c
        for c in list_connections(user_id, "meta", include_team=True)
        if c and c.get("status") == "connected" and c.get("access_token")
    ]
    if meta_conns:
        updates["meta_access_token"] = meta_conns[0]["access_token"]
        all_accounts: list[str] = []
        for c in meta_conns:
            all_accounts.extend(c.get("account_ids_list") or [])
        if all_accounts:
            # de-dupe
            seen: set[str] = set()
            uniq = []
            for a in all_accounts:
                if a not in seen:
                    seen.add(a)
                    uniq.append(a)
            updates["meta_ad_account_id"] = ",".join(uniq)
        if meta_conns[0].get("expires_at"):
            updates["meta_token_expires_at"] = meta_conns[0]["expires_at"]

    google_conns = [
        c
        for c in list_connections(user_id, "google_ads", include_team=True)
        if c and c.get("status") == "connected" and c.get("refresh_token")
    ]
    if google_conns:
        updates["google_ads_refresh_token"] = google_conns[0]["refresh_token"]
        all_cust: list[str] = []
        for c in google_conns:
            all_cust.extend(c.get("account_ids_list") or [])
        if all_cust:
            seen_c: set[str] = set()
            uniq_c = []
            for a in all_cust:
                if a not in seen_c:
                    seen_c.add(a)
                    uniq_c.append(a)
            updates["google_ads_customer_id"] = ",".join(uniq_c)
        if google_conns[0].get("login_customer_id"):
            updates["google_ads_login_customer_id"] = google_conns[0]["login_customer_id"]

    x_conns = [
        c
        for c in list_connections(user_id, "x_ads", include_team=True)
        if c
        and c.get("status") == "connected"
        and (c.get("access_token") or c.get("refresh_token"))
    ]
    if x_conns:
        if x_conns[0].get("access_token"):
            updates["x_access_token"] = x_conns[0]["access_token"]
        if x_conns[0].get("refresh_token"):
            updates["x_refresh_token"] = x_conns[0]["refresh_token"]
        all_x: list[str] = []
        for c in x_conns:
            all_x.extend(c.get("account_ids_list") or [])
        if all_x:
            seen_x: set[str] = set()
            uniq_x = []
            for a in all_x:
                if a not in seen_x:
                    seen_x.add(a)
                    uniq_x.append(a)
            updates["x_ad_account_id"] = ",".join(uniq_x)
        if x_conns[0].get("expires_at"):
            updates["x_token_expires_at"] = x_conns[0]["expires_at"]

    tt_conns = [
        c
        for c in list_connections(user_id, "tiktok_ads", include_team=True)
        if c and c.get("status") == "connected" and c.get("access_token")
    ]
    if tt_conns:
        updates["tiktok_access_token"] = tt_conns[0]["access_token"]
        all_tt: list[str] = []
        for c in tt_conns:
            all_tt.extend(c.get("account_ids_list") or [])
        if all_tt:
            seen_tt: set[str] = set()
            uniq_tt = []
            for a in all_tt:
                if a not in seen_tt:
                    seen_tt.add(a)
                    uniq_tt.append(a)
            updates["tiktok_advertiser_id"] = ",".join(uniq_tt)
    if not updates:
        return settings
    return settings.model_copy(update=updates)


def _connection_card(conn: dict[str, Any], platform: str) -> dict[str, Any]:
    extra = conn.get("meta") or {}
    if platform == "meta":
        available = extra.get("available_accounts") or []
        if not available and conn.get("account_ids_list"):
            available = [{"id": a, "name": a} for a in conn["account_ids_list"]]
        normalized = []
        for row in available:
            if isinstance(row, str):
                normalized.append({"id": row, "name": row, "account_id": ""})
                continue
            aid = str((row or {}).get("id") or "").strip()
            if not aid:
                continue
            normalized.append(
                {
                    "id": aid,
                    "account_id": str((row or {}).get("account_id") or ""),
                    "name": str((row or {}).get("name") or aid),
                }
            )
        selected = conn.get("account_ids_list") or []
        name_by_id = {a["id"]: a.get("name") or a["id"] for a in normalized}
        return {
            "id": conn.get("id"),
            "connection_key": conn.get("connection_key") or "default",
            "label": conn.get("label") or conn.get("connection_key") or "Meta",
            "status": conn.get("status") or "disconnected",
            "expires_at": conn.get("expires_at"),
            "account_ids": selected,
            "selected_accounts": [
                {"id": aid, "name": name_by_id.get(aid, aid)} for aid in selected
            ],
            "available_accounts": normalized,
            "needs_select": bool(
                conn.get("access_token")
                and (
                    conn.get("status") == "pending_select"
                    or normalized
                )
            ),
        }

    available = extra.get("available_customers") or []
    if not available and conn.get("account_ids_list"):
        available = list(conn.get("account_ids_list") or [])
    selected = conn.get("account_ids_list") or []
    status = conn.get("status") or "disconnected"
    return {
        "id": conn.get("id"),
        "connection_key": conn.get("connection_key") or "default",
        "label": conn.get("label") or conn.get("connection_key") or "Google",
        "status": status,
        "account_ids": selected,
        "available_customers": available,
        "login_customer_id": conn.get("login_customer_id") or "",
        "needs_reconnect": status == "needs_reconnect",
        "auth_error": str(extra.get("auth_error") or ""),
        "needs_select": bool(
            conn.get("refresh_token")
            and status != "needs_reconnect"
            and (status == "pending_select" or available)
        ),
    }


def _gsc_connection_card(conn: dict[str, Any]) -> dict[str, Any]:
    extra = conn.get("meta") or {}
    available = extra.get("available_sites") or []
    normalized: list[dict[str, str]] = []
    for row in available:
        if isinstance(row, str):
            url = row.strip()
            if url:
                normalized.append({"site_url": url, "permission_level": ""})
            continue
        url = str(row.get("site_url") or "").strip()
        if not url:
            continue
        normalized.append(
            {
                "site_url": url,
                "permission_level": str(row.get("permission_level") or ""),
            }
        )
    selected = list(conn.get("account_ids_list") or [])
    status = conn.get("status") or "disconnected"
    return {
        "id": conn.get("id"),
        "connection_key": conn.get("connection_key") or "default",
        "label": conn.get("label") or conn.get("connection_key") or "Search Console",
        "status": status,
        "account_ids": selected,
        "selected_sites": selected,
        "available_sites": normalized,
        "needs_reconnect": status == "needs_reconnect",
        "auth_error": str((conn.get("meta") or {}).get("auth_error") or ""),
        "needs_select": bool(
            conn.get("refresh_token")
            and status != "needs_reconnect"
            and (status == "pending_select" or normalized)
        ),
    }


def _ga4_connection_card(conn: dict[str, Any]) -> dict[str, Any]:
    extra = conn.get("meta") or {}
    available = extra.get("available_properties") or []
    normalized: list[dict[str, str]] = []
    for row in available:
        if not isinstance(row, dict):
            continue
        pid = str(row.get("property_id") or "").strip()
        if not pid:
            continue
        normalized.append(
            {
                "property_id": pid,
                "display_name": str(row.get("display_name") or pid),
                "account": str(row.get("account") or ""),
            }
        )
    selected = list(conn.get("account_ids_list") or [])
    status = conn.get("status") or "disconnected"
    return {
        "id": conn.get("id"),
        "connection_key": conn.get("connection_key") or "default",
        "label": conn.get("label") or conn.get("connection_key") or "Google Analytics",
        "status": status,
        "account_ids": selected,
        "selected_properties": selected,
        "available_properties": normalized,
        "metrics_7d": extra.get("metrics_7d") or {},
        "needs_reconnect": status == "needs_reconnect",
        "auth_error": str((conn.get("meta") or {}).get("auth_error") or ""),
        "needs_select": bool(
            conn.get("refresh_token")
            and status != "needs_reconnect"
            and (status == "pending_select" or normalized)
        ),
    }


def _x_connection_card(conn: dict[str, Any]) -> dict[str, Any]:
    extra = conn.get("meta") or {}
    available = extra.get("available_accounts") or []
    if not available and conn.get("account_ids_list"):
        available = [
            {"account_id": a, "name": a} for a in conn["account_ids_list"]
        ]
    normalized: list[dict[str, str]] = []
    for row in available:
        if isinstance(row, str):
            normalized.append({"account_id": row, "name": row})
            continue
        if not isinstance(row, dict):
            continue
        aid = str(row.get("account_id") or row.get("id") or "").strip()
        if not aid:
            continue
        normalized.append(
            {
                "account_id": aid,
                "name": str(row.get("name") or aid),
                "timezone": str(row.get("timezone") or ""),
                "currency": str(row.get("currency") or ""),
            }
        )
    selected = list(conn.get("account_ids_list") or [])
    status = conn.get("status") or "disconnected"
    return {
        "id": conn.get("id"),
        "connection_key": conn.get("connection_key") or "default",
        "label": conn.get("label") or conn.get("connection_key") or "X Ads",
        "status": status,
        "account_ids": selected,
        "selected_accounts": selected,
        "available_accounts": normalized,
        "needs_reconnect": status == "needs_reconnect",
        "auth_error": str(extra.get("auth_error") or ""),
        "needs_select": bool(
            (conn.get("refresh_token") or conn.get("access_token"))
            and status != "needs_reconnect"
            and (status == "pending_select" or normalized)
        ),
    }


def _tiktok_connection_card(conn: dict[str, Any]) -> dict[str, Any]:
    extra = conn.get("meta") or {}
    available = extra.get("available_accounts") or []
    if not available and conn.get("account_ids_list"):
        available = [
            {"account_id": a, "name": a} for a in conn["account_ids_list"]
        ]
    normalized: list[dict[str, str]] = []
    for row in available:
        if isinstance(row, str):
            normalized.append({"account_id": row, "name": row})
            continue
        if not isinstance(row, dict):
            continue
        aid = str(
            row.get("account_id") or row.get("advertiser_id") or row.get("id") or ""
        ).strip()
        if not aid:
            continue
        normalized.append(
            {
                "account_id": aid,
                "name": str(row.get("name") or aid),
                "timezone": str(row.get("timezone") or ""),
                "currency": str(row.get("currency") or ""),
            }
        )
    selected = list(conn.get("account_ids_list") or [])
    status = conn.get("status") or "disconnected"
    return {
        "id": conn.get("id"),
        "connection_key": conn.get("connection_key") or "default",
        "label": conn.get("label") or conn.get("connection_key") or "TikTok Ads",
        "status": status,
        "account_ids": selected,
        "selected_accounts": selected,
        "available_accounts": normalized,
        "needs_reconnect": status == "needs_reconnect",
        "auth_error": str(extra.get("auth_error") or ""),
        "needs_select": bool(
            conn.get("access_token")
            and status != "needs_reconnect"
            and (status == "pending_select" or normalized)
        ),
    }


def connection_status_summary(user_id: int) -> dict[str, Any]:
    settings = get_settings()
    meta_list = list_connections(user_id, "meta")
    google_list = list_connections(user_id, "google_ads")
    gsc_list = list_connections(user_id, "google_search_console")
    ga4_list = list_connections(user_id, "google_analytics")
    x_list = list_connections(user_id, "x_ads")
    tt_list = list_connections(user_id, "tiktok_ads")
    meta_cards = [_connection_card(c, "meta") for c in meta_list if c]
    google_cards = [_connection_card(c, "google_ads") for c in google_list if c]
    gsc_cards = [_gsc_connection_card(c) for c in gsc_list if c]
    ga4_cards = [_ga4_connection_card(c) for c in ga4_list if c]
    x_cards = [_x_connection_card(c) for c in x_list if c]
    tt_cards = [_tiktok_connection_card(c) for c in tt_list if c]
    meta_ready = any(c.get("status") == "connected" and c.get("account_ids") for c in meta_cards)
    google_ready = any(
        c.get("status") == "connected" and c.get("account_ids") for c in google_cards
    )
    google_needs_reconnect = any(c.get("needs_reconnect") for c in google_cards)
    gsc_ready = any(
        c.get("status") == "connected" and c.get("account_ids") for c in gsc_cards
    )
    gsc_needs_reconnect = any(c.get("status") == "needs_reconnect" for c in gsc_cards)
    ga4_ready = any(
        c.get("status") == "connected" and c.get("account_ids") for c in ga4_cards
    )
    ga4_needs_reconnect = any(c.get("status") == "needs_reconnect" for c in ga4_cards)
    x_ready = any(
        c.get("status") == "connected" and c.get("account_ids") for c in x_cards
    )
    x_needs_reconnect = any(c.get("needs_reconnect") for c in x_cards)
    tt_ready = any(
        c.get("status") == "connected" and c.get("account_ids") for c in tt_cards
    )
    tt_needs_reconnect = any(c.get("needs_reconnect") for c in tt_cards)

    def _platform_status(
        *,
        ready: bool,
        cards: list[dict[str, Any]],
        needs_reconnect: bool = False,
    ) -> str:
        if ready:
            return "connected"
        if needs_reconnect:
            return "needs_reconnect"
        if any(c.get("status") == "pending_select" for c in cards):
            return "pending_select"
        return "disconnected"

    return {
        "meta": {
            "connected": meta_ready,
            "connections": meta_cards,
            "account_ids": [a for c in meta_cards for a in (c.get("account_ids") or [])],
            "status": _platform_status(ready=meta_ready, cards=meta_cards),
            "env_fallback": settings.meta_configured and not meta_ready,
            "needs_reconnect": False,
        },
        "google_ads": {
            "connected": google_ready,
            "connections": google_cards,
            "account_ids": [a for c in google_cards for a in (c.get("account_ids") or [])],
            "status": _platform_status(
                ready=google_ready,
                cards=google_cards,
                needs_reconnect=google_needs_reconnect,
            ),
            "env_fallback": settings.google_ads_configured and not google_ready and not google_needs_reconnect,
            "needs_reconnect": google_needs_reconnect,
        },
        "google_search_console": {
            "connected": gsc_ready,
            "connections": gsc_cards,
            "account_ids": [a for c in gsc_cards for a in (c.get("account_ids") or [])],
            "status": _platform_status(
                ready=gsc_ready,
                cards=gsc_cards,
                needs_reconnect=gsc_needs_reconnect,
            ),
            "env_fallback": False,
            "needs_reconnect": gsc_needs_reconnect,
        },
        "google_analytics": {
            "connected": ga4_ready,
            "connections": ga4_cards,
            "account_ids": [a for c in ga4_cards for a in (c.get("account_ids") or [])],
            "status": _platform_status(
                ready=ga4_ready,
                cards=ga4_cards,
                needs_reconnect=ga4_needs_reconnect,
            ),
            "env_fallback": False,
            "needs_reconnect": ga4_needs_reconnect,
        },
        "x_ads": {
            "connected": x_ready,
            "connections": x_cards,
            "account_ids": [a for c in x_cards for a in (c.get("account_ids") or [])],
            "status": _platform_status(
                ready=x_ready,
                cards=x_cards,
                needs_reconnect=x_needs_reconnect,
            ),
            "env_fallback": settings.x_configured and not x_ready,
            "needs_reconnect": x_needs_reconnect,
        },
        "tiktok_ads": {
            "connected": tt_ready,
            "connections": tt_cards,
            "account_ids": [a for c in tt_cards for a in (c.get("account_ids") or [])],
            "status": _platform_status(
                ready=tt_ready,
                cards=tt_cards,
                needs_reconnect=tt_needs_reconnect,
            ),
            "env_fallback": settings.tiktok_configured and not tt_ready,
            "needs_reconnect": tt_needs_reconnect,
        },
        "meta_app_ready": settings.meta_app_credentials_ready,
        "google_oauth_ready": bool(
            settings.google_ads_client_id and settings.google_ads_client_secret
        ),
        "x_oauth_ready": settings.x_oauth_ready,
        "tiktok_oauth_ready": settings.tiktok_oauth_ready,
    }


def mark_connection_needs_reconnect(
    user_id: int,
    platform: str,
    *,
    connection_id: int | None = None,
    error: str = "",
) -> int:
    """Mark OAuth connection(s) as needing reconnect (e.g. invalid_grant)."""
    ts = now_iso()
    msg = (error or "")[:400]
    with get_conn() as conn:
        if connection_id is not None:
            rows = conn.execute(
                """
                SELECT id, meta_json FROM ad_connections
                WHERE id = ? AND user_id = ? AND platform = ?
                """,
                (connection_id, user_id, platform),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, meta_json FROM ad_connections
                WHERE user_id = ? AND platform = ?
                """,
                (user_id, platform),
            ).fetchall()
        updated = 0
        for row in rows:
            extra = _parse_json(row["meta_json"] if "meta_json" in row.keys() else "{}")
            extra["auth_error"] = msg
            extra["auth_error_at"] = ts
            conn.execute(
                """
                UPDATE ad_connections
                SET status = 'needs_reconnect', meta_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (json.dumps(extra, ensure_ascii=False), ts, int(row["id"])),
            )
            updated += 1
    return updated


def clear_connection_auth_error(
    user_id: int,
    platform: str,
    *,
    connection_id: int | None = None,
) -> None:
    with get_conn() as conn:
        if connection_id is not None:
            rows = conn.execute(
                """
                SELECT id, meta_json, account_ids, status FROM ad_connections
                WHERE id = ? AND user_id = ? AND platform = ?
                """,
                (connection_id, user_id, platform),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, meta_json, account_ids, status FROM ad_connections
                WHERE user_id = ? AND platform = ?
                """,
                (user_id, platform),
            ).fetchall()
        for row in rows:
            extra = _parse_json(row["meta_json"] if "meta_json" in row.keys() else "{}")
            extra.pop("auth_error", None)
            extra.pop("auth_error_at", None)
            accounts = str(row["account_ids"] or "").strip()
            new_status = "connected" if accounts else "pending_select"
            conn.execute(
                """
                UPDATE ad_connections
                SET status = ?, meta_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_status, json.dumps(extra, ensure_ascii=False), now_iso(), int(row["id"])),
            )


def is_google_auth_error(exc: BaseException | str) -> bool:
    text = str(exc).lower()
    return any(
        token in text
        for token in (
            "invalid_grant",
            "token has been expired",
            "token has been revoked",
            "refresh token is invalid",
            "token has been expired or revoked",
        )
    )


def probe_google_connections(user_id: int, *, platform: str = "google_ads") -> list[dict[str, Any]]:
    """Refresh-token health check. Marks dead tokens as needs_reconnect."""
    from app.services.oauth import _google_access_token

    settings = get_settings()
    results: list[dict[str, Any]] = []
    for conn in list_connections(user_id, platform):
        if not conn or not conn.get("refresh_token"):
            continue
        cid = int(conn["id"])
        try:
            _google_access_token(str(conn["refresh_token"]), settings)
            if conn.get("status") == "needs_reconnect":
                clear_connection_auth_error(user_id, platform, connection_id=cid)
            results.append({"id": cid, "ok": True})
        except Exception as exc:  # noqa: BLE001
            if is_google_auth_error(exc) or "invalid_grant" in str(exc).lower():
                mark_connection_needs_reconnect(
                    user_id, platform, connection_id=cid, error=str(exc)[:300]
                )
                results.append({"id": cid, "ok": False, "error": str(exc)[:200]})
            else:
                results.append({"id": cid, "ok": False, "soft_error": str(exc)[:200]})
    return results


def mark_google_auth_failures_from_errors(user_id: int, errors: list[str] | None) -> bool:
    """If live fetch errors look like dead Google OAuth, flip connection status."""
    notes = errors or []
    if not any(is_google_auth_error(e) or "invalid_grant" in str(e).lower() for e in notes):
        return False
    hit = next(
        (e for e in notes if is_google_auth_error(e) or "invalid_grant" in str(e).lower()),
        "Google OAuth token invalid",
    )
    return mark_connection_needs_reconnect(user_id, "google_ads", error=str(hit)) > 0
