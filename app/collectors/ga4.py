"""Google Analytics 4 — Admin property list + Data API last-7d summary."""

from __future__ import annotations

from typing import Any

import httpx

from app.collectors.http_client import make_client

from app.config import Settings, get_settings

ADMIN_SUMMARIES = "https://analyticsadmin.googleapis.com/v1beta/accountSummaries"
DATA_RUN_REPORT = (
    "https://analyticsdata.googleapis.com/v1beta/properties/{property_id}:runReport"
)


def _access_token(refresh_token: str, settings: Settings | None = None) -> str:
    from app.services.oauth import _google_access_token

    return _google_access_token(refresh_token, settings or get_settings())


def list_properties(access_token: str) -> list[dict[str, str]]:
    """Return [{property_id, display_name, account}]."""
    out: list[dict[str, str]] = []
    with make_client(timeout=30) as client:
        page_token = None
        while True:
            params: dict[str, Any] = {"pageSize": 200}
            if page_token:
                params["pageToken"] = page_token
            resp = client.get(
                ADMIN_SUMMARIES,
                headers={"Authorization": f"Bearer {access_token}"},
                params=params,
            )
            data = resp.json()
            if resp.status_code >= 400:
                raise RuntimeError(f"GA4 속성 목록 실패: {data}")
            for acct in data.get("accountSummaries") or []:
                account = str(acct.get("displayName") or acct.get("account") or "")
                for prop in acct.get("propertySummaries") or []:
                    raw = str(prop.get("property") or "")
                    # property is like "properties/123456"
                    pid = raw.split("/")[-1] if raw else ""
                    if not pid:
                        continue
                    out.append(
                        {
                            "property_id": pid,
                            "display_name": str(
                                prop.get("displayName") or f"Property {pid}"
                            ),
                            "account": account,
                        }
                    )
            page_token = data.get("nextPageToken")
            if not page_token:
                break
    return out


def fetch_last_7d_summary(
    refresh_token: str,
    property_id: str,
    settings: Settings | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    access = _access_token(refresh_token, settings)
    pid = str(property_id).strip()
    if pid.startswith("properties/"):
        pid = pid.split("/")[-1]
    url = DATA_RUN_REPORT.format(property_id=pid)
    body = {
        "dateRanges": [{"startDate": "7daysAgo", "endDate": "yesterday"}],
        "metrics": [{"name": "sessions"}, {"name": "activeUsers"}],
    }
    with make_client(timeout=30) as client:
        resp = client.post(
            url,
            headers={
                "Authorization": f"Bearer {access}",
                "Content-Type": "application/json",
            },
            json=body,
        )
        data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"GA4 리포트 실패: {data}")
    rows = data.get("rows") or []
    sessions = 0.0
    active_users = 0.0
    if rows:
        values = (rows[0].get("metricValues") or [])
        if len(values) >= 1:
            sessions = float(values[0].get("value") or 0)
        if len(values) >= 2:
            active_users = float(values[1].get("value") or 0)
    return {
        "property_id": pid,
        "sessions": sessions,
        "active_users": active_users,
        "start": "7daysAgo",
        "end": "yesterday",
    }
