"""이상감지·캠페인 시작/종료 알림 (메일 + 슬랙 Incoming Webhook).

30분마다 점검 → 새로 잡힌 이상만 전달.
(같은 이상 fingerprint는 재발송하지 않음. 카카오 알림톡은 중계사 이후.)
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.config import Settings, get_settings
from app.db import get_conn, now_iso
from app.services.emailer import send_email
from app.services.report_recipients import ensure_default_recipient, resolve_recipients
from app.services.slack_webhooks import get_webhook, post_alert_message


# 지출 급변: 전일 지출이 이 금액 이상일 때만 (원)
SPEND_FLOOR = 10_000.0
# 전일 대비 증감률
SPEND_SPIKE_PCT = 0.50
SPEND_DROP_PCT = 0.50


def _today(settings: Settings) -> date:
    try:
        return datetime.now(ZoneInfo(settings.timezone)).date()
    except Exception:  # noqa: BLE001
        return date.today()


def _platform_label(platform: str) -> str:
    p = (platform or "").lower()
    if p in {"meta", "facebook"}:
        return "Meta"
    if p in {"google_ads", "google"}:
        return "Google"
    if p in {"x_ads", "x", "twitter"}:
        return "X"
    if p in {"tiktok_ads", "tiktok"}:
        return "TikTok"
    return platform or "Ads"


def _camp_key(platform: str, campaign_id: str) -> str:
    return f"{platform}|{campaign_id}"


_SENTINEL_PLATFORM = "_init"
_SENTINEL_ID = "_"


def _load_prev_campaigns(user_id: int) -> tuple[dict[str, dict[str, Any]], bool]:
    """returns (campaigns, initialized)."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT platform, campaign_id, campaign_name, status, snapshot_date
            FROM campaign_status_snapshots
            WHERE user_id = ?
            """,
            (int(user_id),),
        ).fetchall()
    out: dict[str, dict[str, Any]] = {}
    initialized = False
    for row in rows:
        if row["platform"] == _SENTINEL_PLATFORM and row["campaign_id"] == _SENTINEL_ID:
            initialized = True
            continue
        key = _camp_key(row["platform"], row["campaign_id"])
        out[key] = dict(row)
        initialized = True
    return out, initialized


def _save_campaign_snapshot(
    user_id: int,
    items: list[dict[str, Any]],
    snapshot_date: str,
) -> None:
    stamp = now_iso()
    with get_conn() as conn:
        conn.execute(
            "DELETE FROM campaign_status_snapshots WHERE user_id = ?",
            (int(user_id),),
        )
        conn.execute(
            """
            INSERT INTO campaign_status_snapshots (
                user_id, platform, campaign_id, campaign_name, status,
                snapshot_date, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(user_id),
                _SENTINEL_PLATFORM,
                _SENTINEL_ID,
                "",
                "init",
                snapshot_date,
                stamp,
            ),
        )
        for item in items:
            platform = str(item.get("platform") or "")
            cid = str(item.get("campaign_id") or "")
            if not platform or not cid:
                continue
            conn.execute(
                """
                INSERT INTO campaign_status_snapshots (
                    user_id, platform, campaign_id, campaign_name, status,
                    snapshot_date, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    int(user_id),
                    platform,
                    cid,
                    str(item.get("name") or "")[:200],
                    str(item.get("status") or "")[:40],
                    snapshot_date,
                    stamp,
                ),
            )


def _insert_alert(
    *,
    user_id: int,
    alert_type: str,
    fingerprint: str,
    title: str,
    body: str,
    alert_date: str,
    payload: dict[str, Any] | None = None,
) -> bool:
    """신규면 True, 이미 있으면 False."""
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO alert_events (
                user_id, alert_type, fingerprint, title, body, payload_json,
                alert_date, emailed_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, ?)
            """,
            (
                int(user_id),
                alert_type,
                fingerprint[:220],
                title[:200],
                body[:2000],
                json.dumps(payload or {}, ensure_ascii=False),
                alert_date,
                now_iso(),
            ),
        )
        return cur.rowcount > 0


def detect_campaign_lifecycle(
    user_id: int,
    items: list[dict[str, Any]],
    *,
    alert_date: str,
) -> tuple[list[dict[str, Any]], bool]:
    """이전 스냅샷과 비교해 시작/종료 이벤트 생성. 첫 스냅샷은 알림 없이 저장만.

    returns (created_alerts, prev_had_campaigns)
    prev_had_campaigns: 직전 스냅샷에 실제 집행 캠페인이 있었는지
    """
    prev, initialized = _load_prev_campaigns(user_id)
    current: dict[str, dict[str, Any]] = {}
    for item in items:
        platform = str(item.get("platform") or "")
        cid = str(item.get("campaign_id") or "")
        if not platform or not cid:
            continue
        current[_camp_key(platform, cid)] = item

    created: list[dict[str, Any]] = []
    if not initialized:
        _save_campaign_snapshot(user_id, list(current.values()), alert_date)
        return created, False

    prev_had_campaigns = bool(prev)

    for key, item in current.items():
        if key in prev:
            continue
        platform = str(item.get("platform") or "")
        name = str(item.get("name") or item.get("campaign_id") or "")
        title = f"광고 시작 · {_platform_label(platform)}"
        body = f"「{name}」 캠페인이 집행 중으로 감지되었습니다."
        fp = f"{alert_date}|campaign_started|{key}"
        if _insert_alert(
            user_id=user_id,
            alert_type="campaign_started",
            fingerprint=fp,
            title=title,
            body=body,
            alert_date=alert_date,
            payload={"platform": platform, "campaign_id": item.get("campaign_id"), "name": name},
        ):
            created.append({"type": "campaign_started", "title": title, "body": body})

    for key, old in prev.items():
        if key in current:
            continue
        platform = str(old.get("platform") or "")
        name = str(old.get("campaign_name") or old.get("campaign_id") or "")
        title = f"광고 종료 · {_platform_label(platform)}"
        body = f"「{name}」 캠페인이 집행 목록에서 빠졌습니다. (일시중지·종료·기간 만료 가능)"
        fp = f"{alert_date}|campaign_ended|{key}"
        if _insert_alert(
            user_id=user_id,
            alert_type="campaign_ended",
            fingerprint=fp,
            title=title,
            body=body,
            alert_date=alert_date,
            payload={
                "platform": platform,
                "campaign_id": old.get("campaign_id"),
                "name": name,
            },
        ):
            created.append({"type": "campaign_ended", "title": title, "body": body})

    _save_campaign_snapshot(user_id, list(current.values()), alert_date)
    return created, prev_had_campaigns


def detect_metric_anomalies(
    user_id: int,
    *,
    alert_date: str,
    settings: Settings | None = None,
) -> list[dict[str, Any]]:
    """metric_snapshots 기준 전일 vs 그전날 지출 급변."""
    settings = settings or get_settings()
    today = date.fromisoformat(alert_date) if alert_date else _today(settings)
    d1 = (today - timedelta(days=1)).isoformat()
    d0 = (today - timedelta(days=2)).isoformat()

    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT platform, metric_date,
                   SUM(spend) AS spend, SUM(clicks) AS clicks, SUM(impressions) AS impressions,
                   SUM(CASE WHEN COALESCE(entity_id, '') = '__empty__' THEN 0 ELSE 1 END) AS real_rows
            FROM metric_snapshots
            WHERE user_id = ? AND metric_date IN (?, ?)
            GROUP BY platform, metric_date
            """,
            (int(user_id), d0, d1),
        ).fetchall()

    by_plat: dict[str, dict[str, dict[str, float]]] = {}
    for row in rows:
        plat = str(row["platform"] or "")
        md = str(row["metric_date"] or "")
        # 빈 수집 마커(__empty__)만 있는 날은 "관측된 0원"이 아니라 공백으로 취급
        if int(row["real_rows"] or 0) <= 0:
            continue
        by_plat.setdefault(plat, {})[md] = {
            "spend": float(row["spend"] or 0),
            "clicks": float(row["clicks"] or 0),
            "impressions": float(row["impressions"] or 0),
        }

    demo_plats: set[str] = set()
    with get_conn() as conn:
        demo_rows = conn.execute(
            """
            SELECT DISTINCT platform FROM metric_snapshots
            WHERE user_id = ? AND metric_date IN (?, ?)
              AND platform IN ('x_ads', 'tiktok_ads')
              AND COALESCE(entity_id, '') != '__empty__'
              AND (
                raw_json LIKE '%"source": "demo"%'
                OR raw_json LIKE '%"source":"demo"%'
                OR COALESCE(entity_id, '') LIKE 'demo-%'
              )
            """,
            (int(user_id), d0, d1),
        ).fetchall()
    demo_plats = {str(r["platform"] or "") for r in demo_rows}

    created: list[dict[str, Any]] = []
    for plat, days in by_plat.items():
        if plat in demo_plats:
            continue
        # 전일/그전날 중 하루라도 실데이터 공백이면 0원으로 오인하지 않음
        if d1 not in days or d0 not in days:
            continue
        a = days[d1]
        b = days[d0]
        spend1 = float(a["spend"])
        spend0 = float(b["spend"])
        if spend1 < SPEND_FLOOR and spend0 < SPEND_FLOOR:
            continue

        label = _platform_label(plat)
        if spend0 > 0:
            delta = (spend1 - spend0) / spend0
            if delta >= SPEND_SPIKE_PCT:
                pct = int(round(delta * 100))
                title = f"지출 급증 · {label}"
                body = (
                    f"{d1} 지출 ₩{spend1:,.0f} (전일 ₩{spend0:,.0f}, +{pct}%). "
                    "캠페인·소재를 점검해 보세요."
                )
                fp = f"{alert_date}|spend_spike|{plat}"
                if _insert_alert(
                    user_id=user_id,
                    alert_type="spend_spike",
                    fingerprint=fp,
                    title=title,
                    body=body,
                    alert_date=alert_date,
                    payload={"platform": plat, "spend": spend1, "prev_spend": spend0, "pct": pct},
                ):
                    created.append({"type": "spend_spike", "title": title, "body": body})
            elif delta <= -SPEND_DROP_PCT:
                pct = int(round(abs(delta) * 100))
                title = f"지출 급감 · {label}"
                body = (
                    f"{d1} 지출 ₩{spend1:,.0f} (전일 ₩{spend0:,.0f}, -{pct}%). "
                    "예산·상태·승인 여부를 확인해 보세요."
                )
                fp = f"{alert_date}|spend_drop|{plat}"
                if _insert_alert(
                    user_id=user_id,
                    alert_type="spend_drop",
                    fingerprint=fp,
                    title=title,
                    body=body,
                    alert_date=alert_date,
                    payload={"platform": plat, "spend": spend1, "prev_spend": spend0, "pct": pct},
                ):
                    created.append({"type": "spend_drop", "title": title, "body": body})

        clicks1 = float(a.get("clicks") or 0)
        clicks0 = float(b.get("clicks") or 0)
        if (
            spend1 >= SPEND_FLOOR
            and clicks0 >= 30
            and clicks1 < clicks0 * 0.6
            and spend1 >= spend0 * 0.9
        ):
            title = f"클릭↓ · 비용 유지 · {label}"
            body = (
                f"클릭 {clicks0:.0f}→{clicks1:.0f}인데 지출은 유지/상승입니다. "
                "소재 피로 가능성을 점검해 보세요."
            )
            fp = f"{alert_date}|ctr_soft|{plat}"
            if _insert_alert(
                user_id=user_id,
                alert_type="ctr_soft",
                fingerprint=fp,
                title=title,
                body=body,
                alert_date=alert_date,
                payload={"platform": plat, "clicks": clicks1, "prev_clicks": clicks0},
            ):
                created.append({"type": "ctr_soft", "title": title, "body": body})

    return created


_NO_RUNNING_FP = "no_running|idle"


def _clear_no_running_lock(user_id: int) -> None:
    """집행이 다시 잡히면 idle 알림 fingerprint를 지워 다음 중단 때 다시 알릴 수 있게 함."""
    with get_conn() as conn:
        conn.execute(
            "DELETE FROM alert_events WHERE user_id = ? AND fingerprint = ?",
            (int(user_id), _NO_RUNNING_FP),
        )


def detect_no_running(
    user_id: int,
    items: list[dict[str, Any]],
    *,
    alert_date: str,
    had_prev: bool,
) -> list[dict[str, Any]]:
    """직전에는 집행 캠페인이 있었는데 오늘은 0건일 때만 (전이 1회).

    빈 스냅샷만 있는 상태에서는 매일 반복 발송하지 않습니다.
    """
    if items:
        _clear_no_running_lock(user_id)
        return []
    if not had_prev:
        return []
    title = "집행 중 광고 없음"
    body = "직전까지 보이던 집행 캠페인이 지금은 없습니다. 일시중지·예산·연동을 확인해 보세요."
    # 날짜를 fingerprint에 넣지 않아, 다시 집행이 잡히기 전까지 중복 메일 방지
    if _insert_alert(
        user_id=user_id,
        alert_type="no_running",
        fingerprint=_NO_RUNNING_FP,
        title=title,
        body=body,
        alert_date=alert_date,
    ):
        return [{"type": "no_running", "title": title, "body": body}]
    return []


def _pending_channel_alerts(
    user_id: int,
    alert_date: str,
    *,
    channel: str,
) -> list[dict[str, Any]]:
    col = "emailed_at" if channel == "email" else "slacked_at"
    with get_conn() as conn:
        rows = conn.execute(
            f"""
            SELECT id, alert_type, title, body, alert_date, created_at
            FROM alert_events
            WHERE user_id = ? AND alert_date = ? AND {col} IS NULL
            ORDER BY id ASC
            """,
            (int(user_id), alert_date),
        ).fetchall()
    return [dict(r) for r in rows]


def _claim_channel(ids: list[int], *, channel: str) -> tuple[list[int], str]:
    """Atomically claim pending alerts before sending.

    Only rows still unsent are claimed, so two overlapping runs cannot
    send the same alert twice. Returns (claimed_ids, claim_stamp).
    """
    col = "emailed_at" if channel == "email" else "slacked_at"
    stamp = now_iso()
    claimed: list[int] = []
    with get_conn() as conn:
        for i in ids:
            cur = conn.execute(
                f"UPDATE alert_events SET {col} = ? WHERE id = ? AND {col} IS NULL",
                (stamp, int(i)),
            )
            if cur.rowcount > 0:
                claimed.append(int(i))
    return claimed, stamp


def _release_channel(ids: list[int], *, channel: str, stamp: str) -> None:
    """Undo a claim after a failed send so the next run retries."""
    if not ids:
        return
    col = "emailed_at" if channel == "email" else "slacked_at"
    with get_conn() as conn:
        conn.executemany(
            f"UPDATE alert_events SET {col} = NULL WHERE id = ? AND {col} = ?",
            [(int(i), stamp) for i in ids],
        )


def _build_email(app_name: str, alert_date: str, alerts: list[dict[str, Any]]) -> tuple[str, str, str]:
    subject = f"[{app_name}] 오늘 알림 {len(alerts)}건 · {alert_date}"
    lines = [f"{app_name} 알림 ({alert_date})", ""]
    for i, a in enumerate(alerts, 1):
        lines.append(f"{i}. {a['title']}")
        lines.append(f"   {a['body']}")
        lines.append("")
    lines.append("대시보드에서 상태를 확인해 주세요.")
    text = "\n".join(lines)

    items_html = "".join(
        f"<li style='margin:0 0 12px;'><strong>{_esc(a['title'])}</strong>"
        f"<div style='color:#555;margin-top:4px;'>{_esc(a['body'])}</div></li>"
        for a in alerts
    )
    html = f"""
    <div style="font-family:sans-serif;line-height:1.5;color:#141a29;">
      <h2 style="margin:0 0 8px;">{_esc(app_name)} 알림</h2>
      <p style="margin:0 0 16px;color:#6b7385;">{_esc(alert_date)} · {len(alerts)}건</p>
      <ul style="padding-left:18px;margin:0;">{items_html}</ul>
      <p style="margin:20px 0 0;color:#6b7385;font-size:13px;">
        이상감지·광고 시작/종료 알림입니다. (슬랙 Incoming Webhook 연동 시 동일 내용 전달)
      </p>
    </div>
    """
    return subject, html, text


def _esc(value: str) -> str:
    return (
        str(value or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _user_email(user_id: int) -> str | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT email FROM users WHERE id = ?",
            (int(user_id),),
        ).fetchone()
    if not row:
        return None
    value = (row["email"] or "").strip()
    return value or None


def run_alerts_for_user(
    *,
    user_id: int,
    send: bool = True,
    settings: Settings | None = None,
) -> dict[str, Any]:
    from app.services.active_ads import get_active_ads

    settings = settings or get_settings()
    alert_date = _today(settings).isoformat()

    board = get_active_ads(force_refresh=True, user_id=user_id)
    items = list(board.get("items") or [])
    errors = list(board.get("errors") or [])
    source = str(board.get("source") or "")

    created: list[dict[str, Any]] = []
    # API/토큰 오류·부분 실패·stale 캐시로 목록이 비거나 줄어든 채 스냅샷을 덮으면
    # '광고 종료/시작' 오탐이 반복됨 → 이 경우 수명주기 감지만 건너뜀
    lifecycle_unreliable = bool(errors) or source in {"stale_cache"}
    if not lifecycle_unreliable:
        life, prev_had_campaigns = detect_campaign_lifecycle(
            user_id, items, alert_date=alert_date
        )
        created.extend(life)
        # 개별 종료 알림이 있으면 '집행 없음' 요약은 생략
        if not any(c.get("type") == "campaign_ended" for c in life):
            created.extend(
                detect_no_running(
                    user_id,
                    items,
                    alert_date=alert_date,
                    had_prev=prev_had_campaigns,
                )
            )
    created.extend(detect_metric_anomalies(user_id, alert_date=alert_date, settings=settings))

    pending_email = _pending_channel_alerts(user_id, alert_date, channel="email")
    pending_slack = _pending_channel_alerts(user_id, alert_date, channel="slack")
    email_result: dict[str, Any] = {"ok": False, "skipped": True, "reason": "no_pending"}
    slack_result: dict[str, Any] = {"ok": False, "skipped": True, "reason": "no_pending"}

    if send:
        if pending_email:
            claimed, stamp = _claim_channel(
                [int(a["id"]) for a in pending_email], channel="email"
            )
            to_send = [a for a in pending_email if int(a["id"]) in claimed]
            if not to_send:
                email_result = {"ok": True, "skipped": True, "reason": "already_claimed"}
            else:
                ensure_default_recipient(user_id=user_id, email=_user_email(user_id))
                recipients = resolve_recipients(user_id=user_id)
                subject, html, text = _build_email(settings.app_name, alert_date, to_send)
                email_result = send_email(
                    subject,
                    html,
                    text_body=text,
                    settings=settings,
                    recipients=recipients,
                    category="alert",
                )
                if not email_result.get("ok"):
                    _release_channel(claimed, channel="email", stamp=stamp)
        else:
            email_result = {"ok": True, "skipped": True, "reason": "nothing_to_send"}

        webhook = get_webhook(user_id=user_id)
        if pending_slack and webhook:
            claimed, stamp = _claim_channel(
                [int(a["id"]) for a in pending_slack], channel="slack"
            )
            to_send = [a for a in pending_slack if int(a["id"]) in claimed]
            if not to_send:
                slack_result = {"ok": True, "skipped": True, "reason": "already_claimed"}
            else:
                slack_result = post_alert_message(
                    webhook_url=webhook,
                    app_name=settings.app_name,
                    alert_date=alert_date,
                    alerts=to_send,
                )
                if not slack_result.get("ok"):
                    _release_channel(claimed, channel="slack", stamp=stamp)
        elif pending_slack and not webhook:
            slack_result = {"ok": True, "skipped": True, "reason": "no_webhook"}
        else:
            slack_result = {"ok": True, "skipped": True, "reason": "nothing_to_send"}
    else:
        email_result = {
            "ok": True,
            "skipped": True,
            "reason": "no-send",
            "pending": len(pending_email),
        }
        slack_result = {
            "ok": True,
            "skipped": True,
            "reason": "no-send",
            "pending": len(pending_slack),
        }

    return {
        "ok": True,
        "user_id": user_id,
        "alert_date": alert_date,
        "active_count": len(items),
        "fetch_errors": errors[:5],
        "created": created,
        "pending": len(pending_email),
        "pending_slack": len(pending_slack),
        "email": email_result,
        "slack": slack_result,
    }


def run_alerts_all_users(*, send: bool = True) -> dict[str, Any]:
    from app.services.auth_tokens import list_user_ids

    results = []
    for uid in list_user_ids():
        try:
            results.append(run_alerts_for_user(user_id=uid, send=send))
        except Exception as exc:  # noqa: BLE001
            results.append({"user_id": uid, "ok": False, "error": str(exc)[:240]})
    ok_n = sum(1 for r in results if r.get("ok"))
    return {"ok": ok_n == len(results) if results else True, "users": len(results), "results": results}
