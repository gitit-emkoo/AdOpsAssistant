"""TikTok Marketing API v1.3 — advertisers, campaigns, daily stats."""

from __future__ import annotations

import json
from typing import Any

import httpx

from app.collectors.http_client import make_client

from app.collectors.types import AdMetrics
from app.config import Settings, get_settings

API = "https://business-api.tiktok.com/open_api/v1.3"


def _headers(access_token: str) -> dict[str, str]:
    return {"Access-Token": access_token}


def _raise_tiktok(data: dict[str, Any], what: str) -> None:
    code = data.get("code")
    if code in (0, "0", None) and "data" in data:
        return
    if code == 0:
        return
    msg = data.get("message") or data
    raise RuntimeError(f"TikTok {what} 실패: {msg}")


def list_advertisers(access_token: str, settings: Settings | None = None) -> list[dict[str, str]]:
    settings = settings or get_settings()
    params: dict[str, Any] = {}
    if settings.tiktok_app_id and settings.tiktok_app_secret:
        params["app_id"] = settings.tiktok_app_id
        params["secret"] = settings.tiktok_app_secret
    with make_client(timeout=30) as client:
        resp = client.get(
            f"{API}/oauth2/advertiser/get/",
            headers=_headers(access_token),
            params=params,
        )
        data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"TikTok 광고주 목록 실패: {data}")
        _raise_tiktok(data, "광고주 목록")
        rows = (data.get("data") or {}).get("list") or []
    out: list[dict[str, str]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        aid = str(row.get("advertiser_id") or "").strip()
        if not aid:
            continue
        out.append(
            {
                "account_id": aid,
                "name": str(row.get("advertiser_name") or aid),
                "currency": str(row.get("currency") or ""),
                "timezone": str(row.get("timezone") or ""),
            }
        )
    return out


def _advertiser_info(
    client: httpx.Client,
    access_token: str,
    advertiser_ids: list[str],
) -> dict[str, dict[str, str]]:
    if not advertiser_ids:
        return {}
    resp = client.get(
        f"{API}/advertiser/info/",
        headers=_headers(access_token),
        params={"advertiser_ids": json.dumps(advertiser_ids)},
    )
    data = resp.json()
    if resp.status_code >= 400 or data.get("code") not in (0, "0"):
        return {}
    out: dict[str, dict[str, str]] = {}
    for row in (data.get("data") or {}).get("list") or []:
        if not isinstance(row, dict):
            continue
        aid = str(row.get("advertiser_id") or "").strip()
        if not aid:
            continue
        out[aid] = {
            "account_id": aid,
            "name": str(row.get("name") or row.get("advertiser_name") or aid),
            "currency": str(row.get("currency") or ""),
            "timezone": str(row.get("timezone") or ""),
        }
    return out


def _list_campaigns(
    client: httpx.Client,
    access_token: str,
    advertiser_id: str,
    *,
    primary_status: str | None = None,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    page = 1
    while True:
        params: dict[str, Any] = {
            "advertiser_id": advertiser_id,
            "page": page,
            "page_size": 100,
            "fields": json.dumps(
                [
                    "campaign_id",
                    "campaign_name",
                    "operation_status",
                    "secondary_status",
                    "objective_type",
                    "create_time",
                    "modify_time",
                ]
            ),
        }
        if primary_status:
            params["filtering"] = json.dumps(
                {"primary_status": primary_status}
            )
        resp = client.get(
            f"{API}/campaign/get/",
            headers=_headers(access_token),
            params=params,
        )
        data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"TikTok 캠페인 목록 실패 ({advertiser_id}): {data}")
        _raise_tiktok(data, f"캠페인 목록 ({advertiser_id})")
        body = data.get("data") or {}
        out.extend(body.get("list") or [])
        page_info = body.get("page_info") or {}
        total_page = int(page_info.get("total_page") or 1)
        if page >= total_page:
            break
        page += 1
    return out


def _fetch_campaign_report(
    client: httpx.Client,
    access_token: str,
    advertiser_id: str,
    metric_date: str,
) -> dict[str, dict[str, float]]:
    """campaign_id -> metrics for a single day."""
    params = {
        "advertiser_id": advertiser_id,
        "report_type": "BASIC",
        "data_level": "AUCTION_CAMPAIGN",
        "dimensions": json.dumps(["campaign_id"]),
        "metrics": json.dumps(
            [
                "spend",
                "impressions",
                "clicks",
                "conversion",
                "app_install",
                "total_purchase_value",
            ]
        ),
        "start_date": metric_date,
        "end_date": metric_date,
        "page_size": 1000,
        "page": 1,
    }
    result: dict[str, dict[str, float]] = {}
    page = 1
    while True:
        params["page"] = page
        resp = client.get(
            f"{API}/report/integrated/get/",
            headers=_headers(access_token),
            params=params,
        )
        data = resp.json()
        if resp.status_code >= 400:
            # fallback without purchase value / install
            params["metrics"] = json.dumps(
                ["spend", "impressions", "clicks", "conversion"]
            )
            resp = client.get(
                f"{API}/report/integrated/get/",
                headers=_headers(access_token),
                params=params,
            )
            data = resp.json()
            if resp.status_code >= 400:
                raise RuntimeError(f"TikTok 리포트 실패 ({advertiser_id}): {data}")
        _raise_tiktok(data, f"리포트 ({advertiser_id})")
        body = data.get("data") or {}
        for row in body.get("list") or []:
            if not isinstance(row, dict):
                continue
            dims = row.get("dimensions") or {}
            mets = row.get("metrics") or {}
            cid = str(dims.get("campaign_id") or "").strip()
            if not cid:
                continue

            def _f(key: str) -> float:
                try:
                    return float(mets.get(key) or 0)
                except (TypeError, ValueError):
                    return 0.0

            result[cid] = {
                "spend": _f("spend"),
                "impressions": _f("impressions"),
                "clicks": _f("clicks"),
                "conversions": _f("conversion"),
                "installs": _f("app_install"),
                "conversion_value": _f("total_purchase_value"),
            }
        page_info = body.get("page_info") or {}
        total_page = int(page_info.get("total_page") or 1)
        if page >= total_page:
            break
        page += 1
    return result


def fetch_tiktok_ads_metrics(metric_date: str, settings: Settings) -> list[AdMetrics]:
    access = (settings.tiktok_access_token or "").strip()
    if not access:
        raise RuntimeError("TikTok access_token이 없습니다.")
    account_ids = settings.tiktok_advertiser_ids
    if not account_ids:
        return []
    items: list[AdMetrics] = []
    with make_client(timeout=60) as client:
        for advertiser_id in account_ids:
            camps = _list_campaigns(client, access, advertiser_id)
            name_by_id = {
                str(c.get("campaign_id")): str(c.get("campaign_name") or c.get("campaign_id"))
                for c in camps
                if c.get("campaign_id")
            }
            stats = _fetch_campaign_report(client, access, advertiser_id, metric_date)
            for cid, m in stats.items():
                spend = float(m.get("spend") or 0)
                impressions = int(m.get("impressions") or 0)
                clicks = int(m.get("clicks") or 0)
                if spend <= 0 and impressions <= 0 and clicks <= 0:
                    continue
                items.append(
                    AdMetrics(
                        platform="tiktok_ads",
                        metric_date=metric_date,
                        spend=round(spend, 2),
                        impressions=impressions,
                        clicks=clicks,
                        conversions=float(m.get("conversions") or 0),
                        conversion_value=float(m.get("conversion_value") or 0),
                        installs=float(m.get("installs") or 0),
                        source="live",
                        entity_id=cid,
                        entity_name=name_by_id.get(cid) or cid,
                        entity_type="campaign",
                        account_id=advertiser_id,
                    )
                )
    return items


def fetch_tiktok_active_campaigns(
    metric_date: str, settings: Settings
) -> list[dict[str, Any]]:
    access = (settings.tiktok_access_token or "").strip()
    if not access:
        raise RuntimeError("TikTok access_token이 없습니다.")
    account_ids = settings.tiktok_advertiser_ids
    if not account_ids:
        return []
    items: list[dict[str, Any]] = []
    with make_client(timeout=60) as client:
        info = _advertiser_info(client, access, account_ids)
        for advertiser_id in account_ids:
            account = info.get(advertiser_id) or {
                "account_id": advertiser_id,
                "name": advertiser_id,
            }
            # STATUS_DELIVERY_OK ≈ currently delivering
            try:
                camps = _list_campaigns(
                    client,
                    access,
                    advertiser_id,
                    primary_status="STATUS_DELIVERY_OK",
                )
            except Exception:  # noqa: BLE001
                camps = [
                    c
                    for c in _list_campaigns(client, access, advertiser_id)
                    if str(c.get("operation_status") or "").upper()
                    in {"ENABLE", "ENABLE_STATUS", "STATUS_ENABLE"}
                ]
            ids = [str(c.get("campaign_id") or "") for c in camps if c.get("campaign_id")]
            stats = _fetch_campaign_report(client, access, advertiser_id, metric_date)
            for c in camps:
                cid = str(c.get("campaign_id") or "")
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
                        "platform": "tiktok_ads",
                        "account_id": advertiser_id,
                        "account_name": account.get("name") or advertiser_id,
                        "campaign_id": cid,
                        "name": str(c.get("campaign_name") or cid),
                        "status": str(
                            c.get("secondary_status")
                            or c.get("operation_status")
                            or "ACTIVE"
                        ),
                        "start_date": None,
                        "end_date": None,
                        "metric_date": metric_date,
                        "spend": round(spend, 2),
                        "impressions": impressions,
                        "clicks": clicks,
                        "conversions": round(conversions, 2),
                        "installs": round(installs, 2),
                        "conversion_value": float(m.get("conversion_value") or 0),
                    }
                )
            # silence unused ids when empty delivery filter returns none
            _ = ids
    return items
