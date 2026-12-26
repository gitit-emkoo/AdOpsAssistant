"""Google Search Console (Webmasters) API helpers."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any
from urllib.parse import quote

import httpx

from app.collectors.http_client import make_client

from app.config import Settings, get_settings

GSC_SITES_URL = "https://www.googleapis.com/webmasters/v3/sites"
GSC_SEARCH_ANALYTICS = (
    "https://www.googleapis.com/webmasters/v3/sites/{site}/searchAnalytics/query"
)
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"


def gsc_data_date(*, lag_days: int = 3, today: date | None = None) -> date:
    """GSC Search Analytics typically lags 2–3 days."""
    base = today or date.today()
    return base - timedelta(days=max(1, lag_days))


def refresh_access_token(refresh_token: str, settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    with make_client(timeout=30) as client:
        resp = client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings.google_ads_client_id,
                "client_secret": settings.google_ads_client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
        data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"GSC access token 갱신 실패: {data}")
        token = data.get("access_token")
        if not token:
            raise RuntimeError(f"GSC access token 없음: {data}")
        return str(token)


def list_sites(access_token: str) -> list[dict[str, str]]:
    """Return Search Console properties visible to the token."""
    with make_client(timeout=30) as client:
        resp = client.get(
            GSC_SITES_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"GSC 사이트 목록 실패: {data}")
    out: list[dict[str, str]] = []
    for row in data.get("siteEntry") or []:
        url = str(row.get("siteUrl") or "").strip()
        if not url:
            continue
        out.append(
            {
                "site_url": url,
                "permission_level": str(row.get("permissionLevel") or ""),
            }
        )
    return out


def list_sites_with_refresh(
    refresh_token: str, settings: Settings | None = None
) -> list[dict[str, str]]:
    access = refresh_access_token(refresh_token, settings)
    return list_sites(access)


def _encode_site(site_url: str) -> str:
    return quote(site_url, safe="")


def search_analytics(
    access_token: str,
    site_url: str,
    *,
    start_date: str,
    end_date: str,
    dimensions: list[str] | None = None,
    row_limit: int = 25000,
    start_row: int = 0,
    dimension_filters: list[dict[str, str]] | None = None,
) -> list[dict[str, Any]]:
    body: dict[str, Any] = {
        "startDate": start_date,
        "endDate": end_date,
        "dimensions": dimensions or ["query"],
        "rowLimit": row_limit,
        "startRow": start_row,
    }
    if dimension_filters:
        body["dimensionFilterGroups"] = [{"filters": dimension_filters}]
    url = GSC_SEARCH_ANALYTICS.format(site=_encode_site(site_url))
    with make_client(timeout=60) as client:
        resp = client.post(
            url,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json=body,
        )
        data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"GSC Search Analytics 실패: {data}")
    rows_out: list[dict[str, Any]] = []
    dims = dimensions or ["query"]
    for row in data.get("rows") or []:
        keys = row.get("keys") or []
        item: dict[str, Any] = {
            "impressions": int(row.get("impressions") or 0),
            "clicks": int(row.get("clicks") or 0),
            "ctr": float(row.get("ctr") or 0),
            "position": float(row.get("position") or 0),
        }
        for i, name in enumerate(dims):
            item[name] = str(keys[i]) if i < len(keys) else ""
        rows_out.append(item)
    return rows_out


def fetch_query_day(
    refresh_token: str,
    site_url: str,
    metric_date: str,
    *,
    settings: Settings | None = None,
    with_page: bool = True,
) -> list[dict[str, Any]]:
    """One calendar day of query metrics; optionally attach top page per query."""
    access = refresh_access_token(refresh_token, settings)
    query_rows = search_analytics(
        access,
        site_url,
        start_date=metric_date,
        end_date=metric_date,
        dimensions=["query"],
        row_limit=25000,
    )
    if not with_page or not query_rows:
        return query_rows

    page_rows = search_analytics(
        access,
        site_url,
        start_date=metric_date,
        end_date=metric_date,
        dimensions=["query", "page"],
        row_limit=25000,
    )
    best_page: dict[str, tuple[int, str]] = {}
    for row in page_rows:
        q = str(row.get("query") or "")
        page = str(row.get("page") or "")
        clicks = int(row.get("clicks") or 0)
        if not q or not page:
            continue
        prev = best_page.get(q)
        if prev is None or clicks > prev[0]:
            best_page[q] = (clicks, page)

    for row in query_rows:
        q = str(row.get("query") or "")
        hit = best_page.get(q)
        row["top_page"] = hit[1] if hit else ""
    return query_rows


def fetch_query_insights(
    refresh_token: str,
    site_url: str,
    *,
    end_date: str,
    period_days: int = 28,
    settings: Settings | None = None,
    row_limit: int = 500,
) -> list[dict[str, Any]]:
    end = date.fromisoformat(end_date)
    start = end - timedelta(days=max(1, period_days) - 1)
    access = refresh_access_token(refresh_token, settings)
    return search_analytics(
        access,
        site_url,
        start_date=start.isoformat(),
        end_date=end.isoformat(),
        dimensions=["query"],
        row_limit=row_limit,
    )
