"""사용자별 Slack Incoming Webhook (이상감지 알림 2차 채널)."""

from __future__ import annotations

import re
from typing import Any

import httpx

from app.db import get_conn, now_iso

WEBHOOK_RE = re.compile(r"^https://hooks\.slack\.com/services/[A-Za-z0-9/_+-]+$")
WEBHOOK_MAX = 300


def _normalize_webhook(url: str | None) -> str:
    value = (url or "").strip()
    if not value:
        raise ValueError("Slack Incoming Webhook URL을 입력하세요.")
    if len(value) > WEBHOOK_MAX:
        raise ValueError("Webhook URL이 너무 깁니다.")
    if not WEBHOOK_RE.match(value):
        raise ValueError("hooks.slack.com Incoming Webhook URL만 사용할 수 있습니다.")
    return value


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
    url = get_webhook(user_id=user_id)
    return {
        "configured": bool(url),
        "masked": _mask(url) if url else "",
    }


def save_webhook(*, user_id: int, webhook_url: str) -> dict[str, Any]:
    normalized = _normalize_webhook(webhook_url)
    stamp = now_iso()
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO alert_slack_webhooks (user_id, webhook_url, updated_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                webhook_url = excluded.webhook_url,
                updated_at = excluded.updated_at
            """,
            (int(user_id), normalized, stamp),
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
    text = "\n".join(lines)
    payload = {"text": text}
    try:
        with httpx.Client(timeout=20) as client:
            resp = client.post(webhook_url, json=payload)
        if resp.status_code >= 400:
            return {
                "ok": False,
                "status": resp.status_code,
                "error": (resp.text or "")[:200],
            }
        return {"ok": True, "status": resp.status_code}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)[:240]}
