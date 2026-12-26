"""OAuth helpers for Meta, Google Ads, Search Console, GA4, X Ads, and TikTok Ads."""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlencode

import httpx

from app.config import Settings, get_settings
from app.services.connections import get_connection, upsert_connection

META_AUTH_URL = "https://www.facebook.com/v21.0/dialog/oauth"
META_TOKEN_URL = "https://graph.facebook.com/v21.0/oauth/access_token"
META_GRAPH = "https://graph.facebook.com/v21.0"

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_ADS_SCOPE = (
    "https://www.googleapis.com/auth/adwords openid email profile"
)
GOOGLE_GSC_SCOPE = (
    "https://www.googleapis.com/auth/webmasters.readonly openid email profile"
)
GOOGLE_GA4_SCOPE = (
    "https://www.googleapis.com/auth/analytics.readonly openid email profile"
)
GOOGLE_BUNDLE_SCOPE = (
    "https://www.googleapis.com/auth/adwords "
    "https://www.googleapis.com/auth/webmasters.readonly "
    "https://www.googleapis.com/auth/analytics.readonly "
    "openid email profile"
)
GOOGLE_ADS_SEARCH_URL = (
    "https://googleads.googleapis.com/v26/customers:listAccessibleCustomers"
)
PLATFORM_GSC = "google_search_console"
PLATFORM_GA4 = "google_analytics"
PLATFORM_X = "x_ads"
PLATFORM_TIKTOK = "tiktok_ads"

X_AUTH_URL = "https://twitter.com/i/oauth2/authorize"
X_TOKEN_URL = "https://api.x.com/2/oauth2/token"
X_SCOPE = "offline.access users.read ads.read"

TIKTOK_AUTH_URL = "https://business-api.tiktok.com/portal/auth"
TIKTOK_TOKEN_URL = (
    "https://business-api.tiktok.com/open_api/v1.3/oauth2/access_token/"
)


def _base_url(
    settings: Settings | None = None, *, base_url: str | None = None
) -> str:
    settings = settings or get_settings()
    raw = (base_url or settings.app_base_url or "http://localhost:8000").rstrip("/")
    return raw


def meta_redirect_uri(
    settings: Settings | None = None, *, base_url: str | None = None
) -> str:
    return f"{_base_url(settings, base_url=base_url)}/oauth/meta/callback"


def google_redirect_uri(
    settings: Settings | None = None, *, base_url: str | None = None
) -> str:
    return f"{_base_url(settings, base_url=base_url)}/oauth/google/callback"


def gsc_redirect_uri(
    settings: Settings | None = None, *, base_url: str | None = None
) -> str:
    return f"{_base_url(settings, base_url=base_url)}/oauth/gsc/callback"


def ga4_redirect_uri(
    settings: Settings | None = None, *, base_url: str | None = None
) -> str:
    return f"{_base_url(settings, base_url=base_url)}/oauth/ga4/callback"


def x_redirect_uri(
    settings: Settings | None = None, *, base_url: str | None = None
) -> str:
    return f"{_base_url(settings, base_url=base_url)}/oauth/x/callback"


def tiktok_redirect_uri(
    settings: Settings | None = None, *, base_url: str | None = None
) -> str:
    return f"{_base_url(settings, base_url=base_url)}/oauth/tiktok/callback"


def make_pkce_pair() -> tuple[str, str]:
    """Return (code_verifier, code_challenge) for S256 PKCE."""
    verifier = secrets.token_urlsafe(64)
    if len(verifier) > 128:
        verifier = verifier[:128]
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def meta_authorize_url(
    state: str,
    settings: Settings | None = None,
    *,
    base_url: str | None = None,
) -> str:
    settings = settings or get_settings()
    if not settings.meta_app_id:
        raise RuntimeError("META_APP_ID 가 없습니다.")
    params = {
        "client_id": settings.meta_app_id,
        "redirect_uri": meta_redirect_uri(settings, base_url=base_url),
        "state": state,
        "response_type": "code",
        "scope": "ads_read",
    }
    return f"{META_AUTH_URL}?{urlencode(params)}"


def google_authorize_url(
    state: str,
    settings: Settings | None = None,
    *,
    base_url: str | None = None,
) -> str:
    settings = settings or get_settings()
    if not settings.google_ads_client_id:
        raise RuntimeError("GOOGLE_ADS_CLIENT_ID 가 없습니다.")
    params = {
        "client_id": settings.google_ads_client_id,
        "redirect_uri": google_redirect_uri(settings, base_url=base_url),
        "response_type": "code",
        "scope": GOOGLE_ADS_SCOPE,
        "access_type": "offline",
        # 다른 Google 계정 추가 시 계정 선택 화면 노출
        "prompt": "select_account consent",
        "include_granted_scopes": "true",
        "state": state,
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def gsc_authorize_url(
    state: str,
    settings: Settings | None = None,
    *,
    base_url: str | None = None,
) -> str:
    settings = settings or get_settings()
    if not settings.google_ads_client_id:
        raise RuntimeError("GOOGLE_ADS_CLIENT_ID 가 없습니다.")
    params = {
        "client_id": settings.google_ads_client_id,
        "redirect_uri": gsc_redirect_uri(settings, base_url=base_url),
        "response_type": "code",
        "scope": GOOGLE_GSC_SCOPE,
        "access_type": "offline",
        "prompt": "select_account consent",
        "include_granted_scopes": "true",
        "state": state,
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def ga4_authorize_url(
    state: str,
    settings: Settings | None = None,
    *,
    base_url: str | None = None,
) -> str:
    settings = settings or get_settings()
    if not settings.google_ads_client_id:
        raise RuntimeError("GOOGLE_ADS_CLIENT_ID 가 없습니다.")
    params = {
        "client_id": settings.google_ads_client_id,
        "redirect_uri": ga4_redirect_uri(settings, base_url=base_url),
        "response_type": "code",
        "scope": GOOGLE_GA4_SCOPE,
        "access_type": "offline",
        "prompt": "select_account consent",
        "include_granted_scopes": "true",
        "state": state,
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def google_bundle_authorize_url(
    state: str,
    settings: Settings | None = None,
    *,
    base_url: str | None = None,
) -> str:
    """One consent for Ads + Search Console + GA4 (same redirect as Ads)."""
    settings = settings or get_settings()
    if not settings.google_ads_client_id:
        raise RuntimeError("GOOGLE_ADS_CLIENT_ID 가 없습니다.")
    params = {
        "client_id": settings.google_ads_client_id,
        "redirect_uri": google_redirect_uri(settings, base_url=base_url),
        "response_type": "code",
        "scope": GOOGLE_BUNDLE_SCOPE,
        "access_type": "offline",
        "prompt": "select_account consent",
        "include_granted_scopes": "true",
        "state": state,
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def exchange_meta_code(
    code: str,
    settings: Settings | None = None,
    *,
    base_url: str | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    with httpx.Client(timeout=30) as client:
        short = client.get(
            META_TOKEN_URL,
            params={
                "client_id": settings.meta_app_id,
                "client_secret": settings.meta_app_secret,
                "redirect_uri": meta_redirect_uri(settings, base_url=base_url),
                "code": code,
            },
        )
        short.raise_for_status()
        short_data = short.json()
        access = short_data.get("access_token")
        if not access:
            raise RuntimeError(f"Meta 토큰 응답 오류: {short_data}")

        # long-lived (~60d)
        long = client.get(
            META_TOKEN_URL,
            params={
                "grant_type": "fb_exchange_token",
                "client_id": settings.meta_app_id,
                "client_secret": settings.meta_app_secret,
                "fb_exchange_token": access,
            },
        )
        long.raise_for_status()
        long_data = long.json()
        token = long_data.get("access_token") or access
        expires_in = int(long_data.get("expires_in") or short_data.get("expires_in") or 0)
        expires_at = None
        if expires_in:
            expires_at = (
                datetime.now(timezone.utc) + timedelta(seconds=expires_in)
            ).isoformat()

        accounts = _list_meta_ad_accounts(client, token, settings.meta_api_version)
        identity = {"id": "", "name": ""}
        try:
            me = client.get(
                f"{META_GRAPH}/me",
                params={"access_token": token, "fields": "id,name"},
            )
            if me.status_code < 400:
                identity = {
                    "id": str(me.json().get("id") or ""),
                    "name": str(me.json().get("name") or ""),
                }
        except Exception:  # noqa: BLE001
            pass
    return {
        "access_token": token,
        "expires_at": expires_at,
        "available_accounts": accounts,
        "connection_key": identity.get("id") or "default",
        "label": identity.get("name") or identity.get("id") or "Meta",
    }


def _list_meta_ad_accounts(
    client: httpx.Client, token: str, api_version: str
) -> list[dict[str, str]]:
    accounts: list[dict[str, str]] = []
    seen: set[str] = set()
    url = f"https://graph.facebook.com/{api_version}/me/adaccounts"
    params: dict[str, Any] = {
        "access_token": token,
        "fields": "id,account_id,name,account_status",
        "limit": 50,
    }
    while url:
        resp = client.get(url, params=params)
        if resp.status_code >= 400:
            break
        data = resp.json()
        for row in data.get("data") or []:
            aid = str(row.get("id") or "").strip()
            if not aid or aid in seen:
                continue
            seen.add(aid)
            accounts.append(
                {
                    "id": aid,
                    "account_id": str(row.get("account_id") or ""),
                    "name": str(row.get("name") or aid),
                }
            )
        next_url = (data.get("paging") or {}).get("next")
        url = next_url or ""
        params = {}
    return accounts


def refresh_meta_available_accounts(
    user_id: int, *, connection_id: int | None = None
) -> list[dict[str, str]]:
    """Re-fetch ad account id/name catalog for an existing Meta connection."""
    from app.services.connections import get_connection, list_connections

    if connection_id is not None:
        conn = get_connection(user_id, "meta", connection_id=connection_id)
        targets = [conn] if conn else []
    else:
        targets = list_connections(user_id, "meta")
    settings = get_settings()
    last: list[dict[str, str]] = []
    for conn in targets:
        if not conn or not conn.get("access_token"):
            continue
        try:
            with httpx.Client(timeout=30) as client:
                accounts = _list_meta_ad_accounts(
                    client, conn["access_token"], settings.meta_api_version
                )
        except Exception:  # noqa: BLE001
            continue
        if not accounts:
            continue
        extra = dict(conn.get("meta") or {})
        extra["available_accounts"] = accounts
        extra["available_count"] = len(accounts)
        selected = list(conn.get("account_ids_list") or [])
        upsert_connection(
            user_id,
            "meta",
            connection_key=str(conn.get("connection_key") or "default"),
            label=str(conn.get("label") or ""),
            access_token=conn.get("access_token"),
            expires_at=conn.get("expires_at"),
            account_ids=selected,
            status=conn.get("status") or "connected",
            meta_json=extra,
        )
        last = accounts
    return last


def save_meta_connection(
    user_id: int,
    payload: dict[str, Any],
    *,
    selected_account_ids: list[str] | None = None,
    status: str | None = None,
    connection_key: str | None = None,
    label: str | None = None,
) -> dict[str, Any]:
    available_raw = payload.get("available_accounts")
    if available_raw is None and payload.get("account_ids"):
        # backward compat: plain id list
        available_raw = [{"id": a, "name": a} for a in (payload.get("account_ids") or [])]
    available: list[dict[str, str]] = []
    for row in available_raw or []:
        if isinstance(row, str):
            available.append({"id": row, "name": row, "account_id": ""})
            continue
        aid = str(row.get("id") or "").strip()
        if not aid:
            continue
        available.append(
            {
                "id": aid,
                "account_id": str(row.get("account_id") or ""),
                "name": str(row.get("name") or aid),
            }
        )
    available_ids = {a["id"] for a in available}

    if selected_account_ids is not None:
        selected = []
        for raw in selected_account_ids:
            aid = str(raw or "").strip()
            if not aid:
                continue
            if not aid.startswith("act_"):
                aid = f"act_{aid}"
            if available_ids and aid not in available_ids:
                # allow act_123 vs 123 mismatch against available
                alt = aid.replace("act_", "", 1)
                match = next(
                    (
                        a["id"]
                        for a in available
                        if a["id"] == aid
                        or a["id"].endswith(alt)
                        or a.get("account_id") == alt
                    ),
                    None,
                )
                if match:
                    aid = match
                else:
                    continue
            if aid not in selected:
                selected.append(aid)
        if not selected:
            raise RuntimeError("수집할 Meta 광고 계정을 하나 이상 선택하세요.")
        final_status = status or "connected"
        account_ids = selected
    else:
        all_ids = [a["id"] for a in available]
        key0 = str(connection_key or payload.get("connection_key") or "default")
        existing = get_connection(user_id, "meta", connection_key=key0) or {}
        kept = [a for a in (existing.get("account_ids_list") or []) if a in all_ids]
        if kept:
            # Reconnecting the same login keeps the previous account selection.
            account_ids = kept
            final_status = status or "connected"
        elif len(all_ids) == 1:
            account_ids = all_ids
            final_status = status or "connected"
        else:
            account_ids = []
            final_status = status or ("pending_select" if all_ids else "connected")

    key = connection_key or payload.get("connection_key") or "default"
    display = label if label is not None else payload.get("label") or key
    return upsert_connection(
        user_id,
        "meta",
        connection_key=str(key),
        label=str(display or ""),
        access_token=payload.get("access_token"),
        refresh_token=None,
        expires_at=payload.get("expires_at"),
        account_ids=account_ids,
        status=final_status,
        meta_json={
            "account_count": len(account_ids),
            "available_accounts": available,
            "available_count": len(available),
        },
    )


def exchange_google_code(
    code: str,
    settings: Settings | None = None,
    *,
    base_url: str | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    with httpx.Client(timeout=30) as client:
        resp = client.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_ads_client_id,
                "client_secret": settings.google_ads_client_secret,
                "redirect_uri": google_redirect_uri(settings, base_url=base_url),
                "grant_type": "authorization_code",
            },
        )
        data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"Google 토큰 교환 실패: {data}")
        refresh = data.get("refresh_token")
        access = data.get("access_token")
        if not refresh:
            raise RuntimeError(
                "refresh_token이 없습니다. Google 동의 화면에서 다시 허용해 주세요."
            )
        customers = list_google_accessible_customers(refresh, settings)
        identity = {"id": "", "email": "", "name": ""}
        if access:
            try:
                with httpx.Client(timeout=20) as client:
                    info = client.get(
                        "https://openidconnect.googleapis.com/v1/userinfo",
                        headers={"Authorization": f"Bearer {access}"},
                    )
                    if info.status_code < 400:
                        data = info.json()
                        identity = {
                            "id": str(data.get("sub") or ""),
                            "email": str(data.get("email") or ""),
                            "name": str(data.get("name") or data.get("email") or ""),
                        }
            except Exception:  # noqa: BLE001
                pass
    return {
        "refresh_token": refresh,
        "access_token": access,
        "account_ids": customers,
        "available_customers": customers,
        "connection_key": identity.get("id")
        or identity.get("email")
        or "default",
        "label": identity.get("email")
        or identity.get("name")
        or identity.get("id")
        or "Google",
    }


def exchange_google_bundle_code(
    code: str,
    settings: Settings | None = None,
    *,
    base_url: str | None = None,
) -> dict[str, Any]:
    """Exchange one code for Ads + GSC + GA4 payloads (shared refresh token)."""
    from app.collectors.ga4 import list_properties
    from app.collectors.gsc import list_sites

    settings = settings or get_settings()
    warnings: list[str] = []
    with httpx.Client(timeout=30) as client:
        resp = client.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_ads_client_id,
                "client_secret": settings.google_ads_client_secret,
                "redirect_uri": google_redirect_uri(settings, base_url=base_url),
                "grant_type": "authorization_code",
            },
        )
        data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"Google 통합 토큰 교환 실패: {data}")
        refresh = data.get("refresh_token")
        access = data.get("access_token")
        if not refresh:
            raise RuntimeError(
                "refresh_token이 없습니다. Google 동의 화면에서 다시 허용해 주세요."
            )
        if not access:
            access = _google_access_token(refresh, settings)

        identity = {"id": "", "email": "", "name": ""}
        try:
            info = client.get(
                "https://openidconnect.googleapis.com/v1/userinfo",
                headers={"Authorization": f"Bearer {access}"},
            )
            if info.status_code < 400:
                body = info.json()
                identity = {
                    "id": str(body.get("sub") or ""),
                    "email": str(body.get("email") or ""),
                    "name": str(body.get("name") or body.get("email") or ""),
                }
        except Exception:  # noqa: BLE001
            pass

    customers: list[str] = []
    try:
        customers = list_google_accessible_customers(refresh, settings)
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"Ads 계정 목록: {str(exc)[:80]}")

    sites: list[Any] = []
    try:
        sites = list_sites(str(access))
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"Search Console: {str(exc)[:80]}")

    properties: list[Any] = []
    try:
        properties = list_properties(str(access))
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"GA4: {str(exc)[:80]}")

    key = identity.get("id") or identity.get("email") or "default"
    label = (
        identity.get("email")
        or identity.get("name")
        or identity.get("id")
        or "Google"
    )
    return {
        "refresh_token": refresh,
        "access_token": access,
        "account_ids": customers,
        "available_customers": customers,
        "available_sites": sites,
        "available_properties": properties,
        "connection_key": key,
        "label": label,
        "warnings": warnings,
    }


def save_google_bundle_connections(
    user_id: int, payload: dict[str, Any]
) -> dict[str, Any]:
    """Persist the same Google login across Ads, Search Console, and GA4 rows."""
    ads = save_google_connection(user_id, payload)
    gsc = save_gsc_connection(user_id, payload)
    ga4 = save_ga4_connection(user_id, payload)
    return {
        "google_ads": ads,
        "google_search_console": gsc,
        "google_analytics": ga4,
        "warnings": list(payload.get("warnings") or []),
    }


def _google_access_token(refresh_token: str, settings: Settings) -> str:
    with httpx.Client(timeout=30) as client:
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
            raise RuntimeError(f"Google access token 갱신 실패: {data}")
        return data["access_token"]


def list_google_accessible_customers(
    refresh_token: str, settings: Settings | None = None
) -> list[str]:
    settings = settings or get_settings()
    access = _google_access_token(refresh_token, settings)
    headers = {
        "Authorization": f"Bearer {access}",
        "Content-Type": "application/json",
    }
    if settings.google_ads_developer_token:
        headers["developer-token"] = settings.google_ads_developer_token
    with httpx.Client(timeout=30) as client:
        resp = client.get(GOOGLE_ADS_SEARCH_URL, headers=headers)
        data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"Google Ads 계정 목록 실패: {json.dumps(data)[:400]}")
    names = data.get("resourceNames") or []
    # customers/1234567890
    out: list[str] = []
    for name in names:
        cid = str(name).split("/")[-1]
        if cid and cid not in out:
            out.append(cid)
    return out


def save_google_connection(
    user_id: int,
    payload: dict[str, Any],
    *,
    selected_customer_id: str | None = None,
    selected_customer_ids: list[str] | None = None,
    login_customer_id: str | None = None,
    status: str | None = None,
    connection_key: str | None = None,
    label: str | None = None,
) -> dict[str, Any]:
    available = [
        str(a).strip().replace("-", "")
        for a in (payload.get("available_customers") or payload.get("account_ids") or [])
        if str(a).strip()
    ]
    seen: set[str] = set()
    available_unique: list[str] = []
    for cid in available:
        if cid not in seen:
            seen.add(cid)
            available_unique.append(cid)
    available = available_unique

    if selected_customer_ids is not None:
        selected = []
        for raw in selected_customer_ids:
            cid = str(raw or "").strip().replace("-", "")
            if not cid:
                continue
            if available and cid not in available:
                continue
            if cid not in selected:
                selected.append(cid)
        if not selected:
            raise RuntimeError("수집할 Google Ads 고객을 하나 이상 선택하세요.")
        accounts = selected
        final_status = status or "connected"
    elif selected_customer_id:
        cid = selected_customer_id.strip().replace("-", "")
        accounts = [cid] if cid else []
        final_status = status or "connected"
    else:
        key0 = str(connection_key or payload.get("connection_key") or "default")
        existing = get_connection(user_id, "google_ads", connection_key=key0) or {}
        kept = [a for a in (existing.get("account_ids_list") or []) if a in available]
        if kept:
            accounts = kept
            final_status = status or "connected"
        elif len(available) == 1:
            accounts = available
            final_status = status or "connected"
        else:
            accounts = []
            final_status = status or ("pending_select" if available else "connected")

    key = connection_key or payload.get("connection_key") or "default"
    display = label if label is not None else payload.get("label") or key
    return upsert_connection(
        user_id,
        "google_ads",
        connection_key=str(key),
        label=str(display or ""),
        access_token=payload.get("access_token"),
        refresh_token=payload.get("refresh_token"),
        expires_at=None,
        account_ids=accounts,
        login_customer_id=login_customer_id or "",
        status=final_status,
        meta_json={
            "account_count": len(accounts),
            "available_customers": available,
            "available_count": len(available),
        },
    )


def exchange_gsc_code(
    code: str,
    settings: Settings | None = None,
    *,
    base_url: str | None = None,
) -> dict[str, Any]:
    from app.collectors.gsc import list_sites

    settings = settings or get_settings()
    with httpx.Client(timeout=30) as client:
        resp = client.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_ads_client_id,
                "client_secret": settings.google_ads_client_secret,
                "redirect_uri": gsc_redirect_uri(settings, base_url=base_url),
                "grant_type": "authorization_code",
            },
        )
        data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"GSC 토큰 교환 실패: {data}")
        refresh = data.get("refresh_token")
        access = data.get("access_token")
        if not refresh:
            raise RuntimeError(
                "refresh_token이 없습니다. Google 동의 화면에서 다시 허용해 주세요."
            )
        if not access:
            access = _google_access_token(refresh, settings)
        sites = list_sites(str(access))
        identity = {"id": "", "email": "", "name": ""}
        try:
            info = client.get(
                "https://openidconnect.googleapis.com/v1/userinfo",
                headers={"Authorization": f"Bearer {access}"},
            )
            if info.status_code < 400:
                body = info.json()
                identity = {
                    "id": str(body.get("sub") or ""),
                    "email": str(body.get("email") or ""),
                    "name": str(body.get("name") or body.get("email") or ""),
                }
        except Exception:  # noqa: BLE001
            pass
    return {
        "refresh_token": refresh,
        "access_token": access,
        "available_sites": sites,
        "connection_key": identity.get("id")
        or identity.get("email")
        or "default",
        "label": identity.get("email")
        or identity.get("name")
        or identity.get("id")
        or "Search Console",
    }


def save_gsc_connection(
    user_id: int,
    payload: dict[str, Any],
    *,
    selected_site_urls: list[str] | None = None,
    status: str | None = None,
    connection_key: str | None = None,
    label: str | None = None,
) -> dict[str, Any]:
    available_raw = payload.get("available_sites") or []
    available: list[dict[str, str]] = []
    for row in available_raw:
        if isinstance(row, str):
            url = row.strip()
            if url:
                available.append({"site_url": url, "permission_level": ""})
            continue
        url = str(row.get("site_url") or "").strip()
        if not url:
            continue
        available.append(
            {
                "site_url": url,
                "permission_level": str(row.get("permission_level") or ""),
            }
        )
    available_urls = {a["site_url"] for a in available}

    if selected_site_urls is not None:
        selected: list[str] = []
        for raw in selected_site_urls:
            url = str(raw or "").strip()
            if not url:
                continue
            if available_urls and url not in available_urls:
                continue
            if url not in selected:
                selected.append(url)
        if not selected:
            raise RuntimeError("추적할 Search Console 사이트를 하나 이상 선택하세요.")
        sites = selected
        final_status = status or "connected"
    else:
        if len(available) == 1:
            sites = [available[0]["site_url"]]
            final_status = status or "connected"
        else:
            sites = []
            final_status = status or ("pending_select" if available else "connected")

    key = connection_key or payload.get("connection_key") or "default"
    display = label if label is not None else payload.get("label") or key
    return upsert_connection(
        user_id,
        PLATFORM_GSC,
        connection_key=str(key),
        label=str(display or ""),
        access_token=payload.get("access_token"),
        refresh_token=payload.get("refresh_token"),
        expires_at=None,
        account_ids=sites,
        login_customer_id="",
        status=final_status,
        meta_json={
            "account_count": len(sites),
            "available_sites": available,
            "available_count": len(available),
        },
    )


def exchange_ga4_code(
    code: str,
    settings: Settings | None = None,
    *,
    base_url: str | None = None,
) -> dict[str, Any]:
    from app.collectors.ga4 import list_properties

    settings = settings or get_settings()
    with httpx.Client(timeout=30) as client:
        resp = client.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_ads_client_id,
                "client_secret": settings.google_ads_client_secret,
                "redirect_uri": ga4_redirect_uri(settings, base_url=base_url),
                "grant_type": "authorization_code",
            },
        )
        data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"GA4 토큰 교환 실패: {data}")
        refresh = data.get("refresh_token")
        access = data.get("access_token")
        if not refresh:
            raise RuntimeError(
                "refresh_token이 없습니다. Google 동의 화면에서 다시 허용해 주세요."
            )
        if not access:
            access = _google_access_token(refresh, settings)
        properties = list_properties(str(access))
        identity = {"id": "", "email": "", "name": ""}
        try:
            info = client.get(
                "https://openidconnect.googleapis.com/v1/userinfo",
                headers={"Authorization": f"Bearer {access}"},
            )
            if info.status_code < 400:
                body = info.json()
                identity = {
                    "id": str(body.get("sub") or ""),
                    "email": str(body.get("email") or ""),
                    "name": str(body.get("name") or body.get("email") or ""),
                }
        except Exception:  # noqa: BLE001
            pass
    return {
        "refresh_token": refresh,
        "access_token": access,
        "available_properties": properties,
        "connection_key": identity.get("id")
        or identity.get("email")
        or "default",
        "label": identity.get("email")
        or identity.get("name")
        or identity.get("id")
        or "Google Analytics",
    }


def save_ga4_connection(
    user_id: int,
    payload: dict[str, Any],
    *,
    selected_property_ids: list[str] | None = None,
    status: str | None = None,
    connection_key: str | None = None,
    label: str | None = None,
) -> dict[str, Any]:
    available_raw = payload.get("available_properties") or []
    available: list[dict[str, str]] = []
    for row in available_raw:
        if not isinstance(row, dict):
            continue
        pid = str(row.get("property_id") or "").strip()
        if not pid:
            continue
        available.append(
            {
                "property_id": pid,
                "display_name": str(row.get("display_name") or pid),
                "account": str(row.get("account") or ""),
            }
        )
    available_ids = {a["property_id"] for a in available}

    if selected_property_ids is not None:
        selected: list[str] = []
        for raw in selected_property_ids:
            pid = str(raw or "").strip()
            if not pid:
                continue
            if available_ids and pid not in available_ids:
                continue
            if pid not in selected:
                selected.append(pid)
        if not selected:
            raise RuntimeError("추적할 GA4 속성을 하나 이상 선택하세요.")
        props = selected
        final_status = status or "connected"
    else:
        if len(available) == 1:
            props = [available[0]["property_id"]]
            final_status = status or "connected"
        else:
            props = []
            final_status = status or ("pending_select" if available else "connected")

    key = connection_key or payload.get("connection_key") or "default"
    display = label if label is not None else payload.get("label") or key
    # Keep available list when re-selecting from existing connection meta
    if not available and payload.get("available_properties"):
        available = list(payload.get("available_properties") or [])
    return upsert_connection(
        user_id,
        PLATFORM_GA4,
        connection_key=str(key),
        label=str(display or ""),
        access_token=payload.get("access_token"),
        refresh_token=payload.get("refresh_token"),
        expires_at=None,
        account_ids=props,
        login_customer_id="",
        status=final_status,
        meta_json={
            "account_count": len(props),
            "available_properties": available,
            "available_count": len(available),
        },
    )


def x_authorize_url(
    state: str,
    code_challenge: str,
    settings: Settings | None = None,
    *,
    base_url: str | None = None,
) -> str:
    settings = settings or get_settings()
    if not settings.x_client_id:
        raise RuntimeError("X_CLIENT_ID 가 없습니다.")
    params = {
        "response_type": "code",
        "client_id": settings.x_client_id,
        "redirect_uri": x_redirect_uri(settings, base_url=base_url),
        "scope": X_SCOPE,
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    return f"{X_AUTH_URL}?{urlencode(params)}"


def _x_expires_at(expires_in: Any) -> str | None:
    try:
        seconds = int(expires_in or 0)
    except (TypeError, ValueError):
        return None
    if seconds <= 0:
        return None
    return (
        datetime.now(timezone.utc) + timedelta(seconds=max(seconds - 60, 30))
    ).isoformat(timespec="seconds")


def exchange_x_code(
    code: str,
    code_verifier: str,
    settings: Settings | None = None,
    *,
    base_url: str | None = None,
) -> dict[str, Any]:
    from app.collectors.x_ads import list_accounts

    settings = settings or get_settings()
    if not (settings.x_client_id and settings.x_client_secret):
        raise RuntimeError("X_CLIENT_ID / X_CLIENT_SECRET 이 없습니다.")
    with httpx.Client(timeout=30) as client:
        resp = client.post(
            X_TOKEN_URL,
            data={
                "code": code,
                "grant_type": "authorization_code",
                "client_id": settings.x_client_id,
                "redirect_uri": x_redirect_uri(settings, base_url=base_url),
                "code_verifier": code_verifier,
            },
            auth=(settings.x_client_id, settings.x_client_secret),
        )
        data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"X 토큰 교환 실패: {data}")
        access = str(data.get("access_token") or "")
        refresh = str(data.get("refresh_token") or "")
        if not access:
            raise RuntimeError("X access_token이 비어 있습니다.")
        if not refresh:
            raise RuntimeError(
                "refresh_token이 없습니다. X 앱에 offline.access 스코프를 확인하세요."
            )
        identity = {"id": "", "username": "", "name": ""}
        try:
            me = client.get(
                "https://api.x.com/2/users/me",
                headers={"Authorization": f"Bearer {access}"},
                params={"user.fields": "name,username"},
            )
            if me.status_code < 400:
                body = (me.json() or {}).get("data") or {}
                identity = {
                    "id": str(body.get("id") or ""),
                    "username": str(body.get("username") or ""),
                    "name": str(body.get("name") or ""),
                }
        except Exception:  # noqa: BLE001
            pass
        accounts = list_accounts(access)
    label = (
        f"@{identity['username']}"
        if identity.get("username")
        else identity.get("name")
        or identity.get("id")
        or "X Ads"
    )
    return {
        "access_token": access,
        "refresh_token": refresh,
        "expires_at": _x_expires_at(data.get("expires_in")),
        "available_accounts": accounts,
        "connection_key": identity.get("id")
        or identity.get("username")
        or "default",
        "label": label,
        "identity": identity,
    }


def save_x_connection(
    user_id: int,
    payload: dict[str, Any],
    *,
    selected_account_ids: list[str] | None = None,
    status: str | None = None,
    connection_key: str | None = None,
    label: str | None = None,
) -> dict[str, Any]:
    available_raw = payload.get("available_accounts") or []
    available: list[dict[str, str]] = []
    for row in available_raw:
        if not isinstance(row, dict):
            continue
        aid = str(row.get("account_id") or row.get("id") or "").strip()
        if not aid:
            continue
        available.append(
            {
                "account_id": aid,
                "name": str(row.get("name") or aid),
                "timezone": str(row.get("timezone") or ""),
                "currency": str(row.get("currency") or ""),
            }
        )
    available_ids = {a["account_id"] for a in available}

    if selected_account_ids is not None:
        selected: list[str] = []
        for raw in selected_account_ids:
            aid = str(raw or "").strip()
            if not aid:
                continue
            if available_ids and aid not in available_ids:
                continue
            if aid not in selected:
                selected.append(aid)
        if not selected:
            raise RuntimeError("추적할 X Ads 계정을 하나 이상 선택하세요.")
        accounts = selected
        final_status = status or "connected"
    else:
        if len(available) == 1:
            accounts = [available[0]["account_id"]]
            final_status = status or "connected"
        else:
            accounts = []
            final_status = status or ("pending_select" if available else "connected")

    key = connection_key or payload.get("connection_key") or "default"
    display = label if label is not None else payload.get("label") or key
    if not available and payload.get("available_accounts"):
        available = list(payload.get("available_accounts") or [])
    return upsert_connection(
        user_id,
        PLATFORM_X,
        connection_key=str(key),
        label=str(display or ""),
        access_token=payload.get("access_token"),
        refresh_token=payload.get("refresh_token"),
        expires_at=payload.get("expires_at"),
        account_ids=accounts,
        login_customer_id="",
        status=final_status,
        meta_json={
            "account_count": len(accounts),
            "available_accounts": available,
            "available_count": len(available),
            "identity": payload.get("identity") or {},
        },
    )


def refresh_x_connection_tokens(
    user_id: int,
    conn: dict[str, Any],
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Rotate X access/refresh tokens and persist. Returns updated connection."""
    from app.collectors.x_ads import refresh_access_token

    settings = settings or get_settings()
    refresh = str(conn.get("refresh_token") or "").strip()
    if not refresh:
        raise RuntimeError("X refresh_token이 없습니다.")
    renewed = refresh_access_token(refresh, settings)
    extra = dict(conn.get("meta") or {})
    return upsert_connection(
        user_id,
        PLATFORM_X,
        connection_key=str(conn.get("connection_key") or "default"),
        label=str(conn.get("label") or ""),
        access_token=renewed["access_token"],
        refresh_token=renewed["refresh_token"],
        expires_at=_x_expires_at(renewed.get("expires_in")),
        account_ids=conn.get("account_ids") or "",
        login_customer_id=conn.get("login_customer_id") or "",
        status=str(conn.get("status") or "connected"),
        meta_json=extra,
    )


def tiktok_authorize_url(
    state: str,
    settings: Settings | None = None,
    *,
    base_url: str | None = None,
) -> str:
    settings = settings or get_settings()
    if not settings.tiktok_app_id:
        raise RuntimeError("TIKTOK_APP_ID 가 없습니다.")
    params = {
        "app_id": settings.tiktok_app_id,
        "state": state,
        "redirect_uri": tiktok_redirect_uri(settings, base_url=base_url),
    }
    return f"{TIKTOK_AUTH_URL}?{urlencode(params)}"


def exchange_tiktok_code(
    auth_code: str,
    settings: Settings | None = None,
) -> dict[str, Any]:
    from app.collectors.tiktok_ads import list_advertisers

    settings = settings or get_settings()
    if not (settings.tiktok_app_id and settings.tiktok_app_secret):
        raise RuntimeError("TIKTOK_APP_ID / TIKTOK_APP_SECRET 이 없습니다.")
    with httpx.Client(timeout=30) as client:
        resp = client.post(
            TIKTOK_TOKEN_URL,
            headers={"Content-Type": "application/json"},
            json={
                "app_id": settings.tiktok_app_id,
                "secret": settings.tiktok_app_secret,
                "auth_code": auth_code,
            },
        )
        data = resp.json()
        if resp.status_code >= 400:
            raise RuntimeError(f"TikTok 토큰 교환 실패: {data}")
        if data.get("code") not in (0, "0"):
            raise RuntimeError(f"TikTok 토큰 교환 실패: {data.get('message') or data}")
        body = data.get("data") or {}
        access = str(body.get("access_token") or "")
        if not access:
            raise RuntimeError("TikTok access_token이 비어 있습니다.")
        advertiser_ids = [
            str(a).strip() for a in (body.get("advertiser_ids") or []) if str(a).strip()
        ]
    accounts: list[dict[str, str]] = []
    try:
        accounts = list_advertisers(access, settings)
    except Exception:  # noqa: BLE001
        accounts = [
            {"account_id": aid, "name": aid, "currency": "", "timezone": ""}
            for aid in advertiser_ids
        ]
    if not accounts and advertiser_ids:
        accounts = [
            {"account_id": aid, "name": aid, "currency": "", "timezone": ""}
            for aid in advertiser_ids
        ]
    key = advertiser_ids[0] if advertiser_ids else (
        accounts[0]["account_id"] if accounts else "default"
    )
    label = (
        accounts[0]["name"]
        if accounts
        else (f"TikTok {key}" if key != "default" else "TikTok Ads")
    )
    return {
        "access_token": access,
        "available_accounts": accounts,
        "advertiser_ids": advertiser_ids,
        "connection_key": str(key),
        "label": label,
        "scope": body.get("scope") or [],
    }


def save_tiktok_connection(
    user_id: int,
    payload: dict[str, Any],
    *,
    selected_account_ids: list[str] | None = None,
    status: str | None = None,
    connection_key: str | None = None,
    label: str | None = None,
) -> dict[str, Any]:
    available_raw = payload.get("available_accounts") or []
    available: list[dict[str, str]] = []
    for row in available_raw:
        if not isinstance(row, dict):
            continue
        aid = str(row.get("account_id") or row.get("advertiser_id") or "").strip()
        if not aid:
            continue
        available.append(
            {
                "account_id": aid,
                "name": str(row.get("name") or aid),
                "currency": str(row.get("currency") or ""),
                "timezone": str(row.get("timezone") or ""),
            }
        )
    available_ids = {a["account_id"] for a in available}

    if selected_account_ids is not None:
        selected: list[str] = []
        for raw in selected_account_ids:
            aid = str(raw or "").strip()
            if not aid:
                continue
            if available_ids and aid not in available_ids:
                continue
            if aid not in selected:
                selected.append(aid)
        if not selected:
            raise RuntimeError("추적할 TikTok 광고주를 하나 이상 선택하세요.")
        accounts = selected
        final_status = status or "connected"
    else:
        if len(available) == 1:
            accounts = [available[0]["account_id"]]
            final_status = status or "connected"
        else:
            accounts = []
            final_status = status or ("pending_select" if available else "connected")

    key = connection_key or payload.get("connection_key") or "default"
    display = label if label is not None else payload.get("label") or key
    if not available and payload.get("available_accounts"):
        available = list(payload.get("available_accounts") or [])
    return upsert_connection(
        user_id,
        PLATFORM_TIKTOK,
        connection_key=str(key),
        label=str(display or ""),
        access_token=payload.get("access_token"),
        refresh_token=None,
        expires_at=None,
        account_ids=accounts,
        login_customer_id="",
        status=final_status,
        meta_json={
            "account_count": len(accounts),
            "available_accounts": available,
            "available_count": len(available),
            "scope": payload.get("scope") or [],
        },
    )
