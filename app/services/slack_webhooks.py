"""사용자별 Slack Incoming Webhook (이상감지 알림 2차 채널)."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlencode

import httpx

from app.config import Settings, get_settings
from app.db import get_conn, now_iso

WEBHOOK_RE = re.compile(
    r"^https://hooks\.slack\.com/(?:services/)?[A-Za-z0-9/_+-]+$"
)
WEBHOOK_MAX = 400
SLACK_AUTH_URL = "https://slack.com/oauth/v2/authorize"
SLACK_TOKEN_URL = "https://slack.com/api/oauth.v2.access"
SLACK_SCOPE = "incoming-webhook"


def _normalize_webhook(url: str | None) -> str:
    value = (url or "").strip()
    if not value:
        raise ValueError("Slack 연결 정보가 없습니다.")
    if len(value) > WEBHOOK_MAX:
        raise ValueError("Webhook URL이 너무 깁니다.")
    if not WEBHOOK_RE.match(value):
        raise ValueError("Slack Incoming Webhook URL만 저장할 수 있습니다.")
    return value


def _base_url(
    settings: Settings | None = None, *, base_url: str | None = None
) -> str:
    settings = settings or get_settings()
    return (base_url or settings.app_base_url or "http://localhost:8000").rstrip("/")


def slack_redirect_uri(
    settings: Settings | None = None, *, base_url: str | None = None
) -> str:
    return f"{_base_url(settings, base_url=base_url)}/oauth/slack/callback"


def slack_authorize_url(
    state: str,
    settings: Settings | None = None,
    *,
    base_url: str | None = None,
) -> str:
    settings = settings or get_settings()
    if not settings.slack_oauth_ready:
        raise RuntimeError("SLACK_CLIENT_ID/SECRET 가 없습니다.")
    params = {
        "client_id": settings.slack_client_id,
        "scope": SLACK_SCOPE,
        "redirect_uri": slack_redirect_uri(settings, base_url=base_url),
        "state": state,
    }
    return f"{SLACK_AUTH_URL}?{urlencode(params)}"


def exchange_slack_code(
    code: str,
    *,
    base_url: str | None = None,
    settings: Settings | None = None,
) -> dict[str, str]:
    settings = settings or get_settings()
    if not settings.slack_oauth_ready:
        raise RuntimeError("SLACK_CLIENT_ID/SECRET 가 없습니다.")
    redirect_uri = slack_redirect_uri(settings, base_url=base_url)
    with httpx.Client(timeout=20) as client:
        resp = client.post(
            SLACK_TOKEN_URL,
            data={
                "code": code,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
            auth=(settings.slack_client_id, settings.slack_client_secret),
        )
    try:
        payload = resp.json()
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError("Slack 응답을 읽지 못했습니다.") from exc
    if not payload.get("ok"):
        err = str(payload.get("error") or "slack_oauth_failed")
        raise RuntimeError(f"Slack 연동 실패: {err}")
    hook = payload.get("incoming_webhook") or {}
    webhook_url = _normalize_webhook(str(hook.get("url") or ""))
    team = payload.get("team") or {}
    return {
        "webhook_url": webhook_url,
        "channel_name": str(hook.get("channel") or "").strip(),
        "channel_id": str(hook.get("channel_id") or "").strip(),
        "team_name": str(team.get("name") or "").strip(),
        "team_id": str(team.get("id") or "").strip(),
    }


def get_webhook(*, user_id: int) -> str | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT webhook_url FROM alert_slack_webhooks WHERE user_id = ?",
            (int(user_id),),
        ).fetchone()
    if not row:
        return None
    value = (row["webhook_url"] or "").strip()
    return value or None


def webhook_status(*, user_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT webhook_url, channel_name, team_name
            FROM alert_slack_webhooks
            WHERE user_id = ?
            """,
            (int(user_id),),
        ).fetchone()
    if not row:
        return {
            "configured": False,
            "masked": "",
            "channel_name": "",
            "team_name": "",
        }
    url = (row["webhook_url"] or "").strip()
    return {
        "configured": bool(url),
        "masked": _mask(url) if url else "",
        "channel_name": (row["channel_name"] or "").strip(),
        "team_name": (row["team_name"] or "").strip(),
    }


def save_webhook(
    *,
    user_id: int,
    webhook_url: str,
    channel_name: str = "",
    team_name: str = "",
    team_id: str = "",
) -> dict[str, Any]:
    normalized = _normalize_webhook(webhook_url)
    stamp = now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO alert_slack_webhooks (
                user_id, webhook_url, channel_name, team_name, team_id, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                webhook_url = excluded.webhook_url,
                channel_name = excluded.channel_name,
                team_name = excluded.team_name,
                team_id = excluded.team_id,
                updated_at = excluded.updated_at
            """,
            (
                int(user_id),
                normalized,
                (channel_name or "").strip()[:80],
                (team_name or "").strip()[:80],
                (team_id or "").strip()[:40],
                stamp,
            ),
        )
    return webhook_status(user_id=user_id)


def clear_webhook(*, user_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM alert_slack_webhooks WHERE user_id = ?",
            (int(user_id),),
        )
        return cur.rowcount > 0


def _mask(url: str) -> str:
    # https://hooks.slack.com/services/T../B../xxx → 끝만 가림
    parts = url.rstrip("/").split("/")
    if len(parts) < 2:
        return "hooks.slack.com/…"
    secret = parts[-1]
    if len(secret) <= 4:
        masked = "****"
    else:
        masked = secret[:2] + "…" + secret[-2:]
    return "/".join(parts[:-1] + [masked])


def post_text(*, webhook_url: str, text: str) -> dict[str, Any]:
    if not webhook_url:
        return {"ok": False, "skipped": True, "reason": "no_webhook"}
    try:
        with httpx.Client(timeout=20) as client:
            resp = client.post(webhook_url, json={"text": text})
        if resp.status_code >= 400:
            return {
                "ok": False,
                "status": resp.status_code,
                "error": (resp.text or "")[:200],
            }
        return {"ok": True, "status": resp.status_code}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:240]}


def post_alert_message(
    *,
    webhook_url: str,
    app_name: str,
    alert_date: str,
    alerts: list[dict[str, Any]],
) -> dict[str, Any]:
    if not webhook_url:
        return {"ok": False, "skipped": True, "reason": "no_webhook"}
    lines = [f"*{app_name} 알림* · {alert_date} · {len(alerts)}건", ""]
    for i, a in enumerate(alerts, 1):
        title = str(a.get("title") or "")
        body = str(a.get("body") or "")
        lines.append(f"{i}. *{title}*")
        if body:
            lines.append(f"   {body}")
    return post_text(webhook_url=webhook_url, text="\n".join(lines))
