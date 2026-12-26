"""X (Twitter) Ads API — accounts, campaigns, daily stats."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from app.collectors.http_client import make_client

from app.collectors.types import AdMetrics
from app.config import Settings, get_settings

ADS_API = "https://ads-api.x.com/12"
TOKEN_URL = "https://api.x.com/2/oauth2/token"


def _auth_header(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


def refresh_access_token(
    refresh_token: str,
    settings: Settings | None = None,
) -> dict[str, str]:
    settings = settings or get_settings()
    if not (settings.x_client_id and settings.x_client_secret):
        raise RuntimeError("X_CLIENT_ID / X_CLIENT_SECRET 이 없습니다.")
    with make_client(timeout=30) as client:
        resp = client.post(
            TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": settings.x_client_id,
            },
            auth=(settings.x_client_id, settings.x_client_secret),
        )
        data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"X 토큰 갱신 실패: {data}")
    access = str(data.get("access_token") or "")
    if not access:
        raise RuntimeError("X access_token이 비어 있습니다.")
    return {
        "access_token": access,
        "refresh_token": str(data.get("refresh_token") or refresh_token),
        "expires_in": str(data.get("expires_in") or ""),
    }


def _ensure_access(settings: Settings) -> str:
    token = (settings.x_access_token or "").strip()
    if token:
        return token
    refresh = (settings.x_refresh_token or "").strip()
    if not refresh:
        raise RuntimeError("X access/refresh 토큰이 없습니다.")
    renewed = refresh_access_token(refresh, settings)
    return renewed["access_token"]


def list_accounts(access_token: str) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    cursor = None
    with make_client(timeout=30) as client:
        while True:
            params: dict[str, Any] = {"count": 200, "with_total_count": "true"}
            if cursor:
                params["cursor"] = cursor
            resp = client.get(
                f"{ADS_API}/accounts",
                headers=_auth_header(access_token),
                params=params,
            )
            data = resp.json()
            if resp.status_code >= 400:
                raise RuntimeError(f"X Ads 계정 목록 실패: {data}")
            for row in data.get("data") or []:
                aid = str(row.get("id") or "").strip()
                if not aid:
                    continue
                out.append(
                    {
                        "account_id": aid,
                        "name": str(row.get("name") or aid),
                        "timezone": str(row.get("timezone") or "UTC"),
                        "currency": str(row.get("currency") or ""),
                    }
                )
            cursor = (data.get("next_cursor") if isinstance(data, dict) else None) or None
            if not cursor:
                break
    return out


def _account_timezone(account: dict[str, Any] | None) -> str:
    if not account:
        return "UTC"
    return str(account.get("timezone") or "UTC")


def _day_bounds(metric_date: str, tz_name: str) -> tuple[str, str]:
    """Return ISO start/end for DAY granularity (end exclusive)."""
    day = date.fromisoformat(metric_date)
    try:
        tz = ZoneInfo(tz_name)
    except Exception:  # noqa: BLE001
        tz = timezone.utc
    start = datetime(day.year, day.month, day.day, tzinfo=tz)
    end = start + timedelta(days=1)
    return (
        start.isoformat(timespec="seconds"),
        end.isoformat(timespec="seconds"),
    )


def _list_campaigns(
    client: httpx.Client,
    access_token: str,
    account_id: str,
    *,
    with_draft: bool = False,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    cursor = None
    while True:
        params: dict[str, Any] = {"count": 200, "with_deleted": "false"}
        if with_draft:
            params["with_draft"] = "true"
        if cursor:
            params["cursor"] = cursor
        resp = client.get(
            f"{ADS_API}/accounts/{account_id}/campaigns",
            headers=_auth_header(access_token),
            params=params,
        )
        data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"X 캠페인 목록 실패 ({account_id}): {data}")
        out.extend(data.get("data") or [])
        cursor = data.get("next_cursor")
        if not cursor:
            break
    return out


def _fetch_campaign_stats(
    client: httpx.Client,
    access_token: str,
    account_id: str,
    campaign_ids: list[str],
    metric_date: str,
    tz_name: str,
) -> dict[str, dict[str, float]]:
    """entity_id -> {spend, impressions, clicks, conversions, installs}."""
    if not campaign_ids:
        return {}
    start_time, end_time = _day_bounds(metric_date, tz_name)
    result: dict[str, dict[str, float]] = {}
    # Sync stats: max 20 entities / request
    for i in range(0, len(campaign_ids), 20):
        chunk = campaign_ids[i : i + 20]
        params = {
            "entity": "CAMPAIGN",
            "entity_ids": ",".join(chunk),
            "start_time": start_time,
            "end_time": end_time,
            "granularity": "TOTAL",
            "placement": "ALL_ON_TWITTER",
            "metric_groups": "BILLING,ENGAGEMENT,WEB_CONVERSION,MOBILE_CONVERSION",
        }
        resp = client.get(
            f"{ADS_API}/stats/accounts/{account_id}",
            headers=_auth_header(access_token),
            params=params,
        )
        data = resp.json()
        if resp.status_code >= 400:
            # MOBILE_CONVERSION alone restriction — retry without it
            params["metric_groups"] = "BILLING,ENGAGEMENT,WEB_CONVERSION"
            resp = client.get(
                f"{ADS_API}/stats/accounts/{account_id}",
                headers=_auth_header(access_token),
                params=params,
            )
            data = resp.json()
            if resp.status_code >= 400:
                raise RuntimeError(f"X 통계 실패 ({account_id}): {data}")
        for row in data.get("data") or []:
            cid = str(row.get("id") or "").strip()
            metrics = row.get("id_data") or row.get("idData") or []
            if not metrics and isinstance(row.get("data"), list):
                metrics = row.get("data") or []
            # X often returns: {"id": "...", "id_data":[{"metrics":{...}}]}
            metric_blob: dict[str, Any] = {}
            if isinstance(metrics, list) and metrics:
                metric_blob = metrics[0].get("metrics") or metrics[0] or {}
            elif isinstance(row.get("metrics"), dict):
                metric_blob = row["metrics"]
            spend_micro = float(
                metric_blob.get("billed_charge_local_micro")
                or metric_blob.get("billed_charge_local_micro".upper())
                or 0
            )
            # arrays vs scalars
            def _num(key: str) -> float:
                raw = metric_blob.get(key)
                if isinstance(raw, list):
                    return float(sum(float(x or 0) for x in raw))
                return float(raw or 0)

            impressions = _num("impressions")
            clicks = _num("clicks") + _num("url_clicks") + _num("app_clicks")
            conversions = (
                _num("conversion_purchases")
                + _num("conversion_sign_ups")
                + _num("conversion_site_visits")
            )
            installs = _num("mobile_conversion_installs") + _num(
                "mobile_conversion_installs_post_view"
            )
            if not cid:
                continue
            result[cid] = {
                "spend": spend_micro / 1_000_000.0,
                "impressions": impressions,
                "clicks": clicks,
                "conversions": conversions,
                "installs": installs,
            }
    return result


def fetch_x_ads_metrics(metric_date: str, settings: Settings) -> list[AdMetrics]:
    access = _ensure_access(settings)
    account_ids = settings.x_ad_account_ids
    if not account_ids:
        return []
    items: list[AdMetrics] = []
    with make_client(timeout=60) as client:
        # timezone from accounts list once
        accounts = {a["account_id"]: a for a in list_accounts(access)}
        for account_id in account_ids:
            camps = _list_campaigns(client, access, account_id)
            ids = [str(c.get("id") or "") for c in camps if c.get("id")]
            tz = _account_timezone(accounts.get(account_id))
            stats = _fetch_campaign_stats(
                client, access, account_id, ids, metric_date, tz
            )
            name_by_id = {
                str(c.get("id")): str(c.get("name") or c.get("id")) for c in camps
            }
            for cid, m in stats.items():
                spend = float(m.get("spend") or 0)
                impressions = int(m.get("impressions") or 0)
                clicks = int(m.get("clicks") or 0)
                if spend <= 0 and impressions <= 0 and clicks <= 0:
                    continue
                items.append(
                    AdMetrics(
                        platform="x_ads",
                        metric_date=metric_date,
                        spend=round(spend, 2),
                        impressions=impressions,
                        clicks=clicks,
                        conversions=float(m.get("conversions") or 0),
                        conversion_value=0.0,
                        installs=float(m.get("installs") or 0),
                        source="live",
                        entity_id=cid,
                        entity_name=name_by_id.get(cid) or cid,
                        entity_type="campaign",
                        account_id=account_id,
                    )
                )
    return items


def fetch_x_active_campaigns(metric_date: str, settings: Settings) -> list[dict[str, Any]]:
    access = _ensure_access(settings)
    account_ids = settings.x_ad_account_ids
    if not account_ids:
        return []
    items: list[dict[str, Any]] = []
    with make_client(timeout=60) as client:
        accounts = {a["account_id"]: a for a in list_accounts(access)}
        for account_id in account_ids:
            account = accounts.get(account_id) or {"account_id": account_id, "name": account_id}
            camps = _list_campaigns(client, access, account_id)
            # ACTIVE / SERVING-ish entity status
            running = []
            for c in camps:
                status = str(c.get("entity_status") or c.get("status") or "").upper()
                if status in {"ACTIVE", "RUNNING", "SERVING", "PAUSED"}:
                    # keep ACTIVE for active board; PAUSED still may show spend today
                    if status == "PAUSED":
                        continue
                    running.append(c)
            ids = [str(c.get("id") or "") for c in running if c.get("id")]
            tz = _account_timezone(account)
            stats = _fetch_campaign_stats(
                client, access, account_id, ids, metric_date, tz
            )
            for c in running:
                cid = str(c.get("id") or "")
                if not cid:
                    continue
                m = stats.get(cid) or {}
                spend = float(m.get("spend") or 0)
                clicks = int(m.get("clicks") or 0)
                impressions = int(m.get("impressions") or 0)
                installs = float(m.get("installs") or 0)
                conversions = float(m.get("conversions") or 0)
                items.append(
                    {
                        "platform": "x_ads",
                        "account_id": account_id,
                        "account_name": account.get("name") or account_id,
                        "campaign_id": cid,
                        "name": str(c.get("name") or cid),
                        "status": str(c.get("entity_status") or c.get("status") or "ACTIVE"),
                        "start_date": (str(c.get("start_time") or "")[:10] or None),
                        "end_date": (str(c.get("end_time") or "")[:10] or None),
                        "metric_date": metric_date,
                        "spend": round(spend, 2),
                        "impressions": impressions,
                        "clicks": clicks,
                        "conversions": round(conversions, 2),
                        "installs": round(installs, 2),
                        "conversion_value": 0.0,
                    }
                )
    return items
