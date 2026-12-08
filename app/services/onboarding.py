from __future__ import annotations

from typing import Any

from app.db import get_conn
from app.services.connections import connection_status_summary
from app.services.report_recipients import list_recipients
from app.services.teams import team_overview


def is_onboarding_done(user_id: int) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT onboarding_done FROM users WHERE id = ?",
            (int(user_id),),
        ).fetchone()
    if not row:
        return True
    return bool(row["onboarding_done"])


def dismiss_onboarding(user_id: int) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE users SET onboarding_done = 1 WHERE id = ?",
            (int(user_id),),
        )


def onboarding_state(user_id: int) -> dict[str, Any]:
    """가입 → 광고 연동 → 리포트 수신자 순의 고정 온보딩.

    팀은 선택. 광고 연동 + 수신자가 모두 되면 자동 완료.
    """
    uid = int(user_id)
    status = connection_status_summary(uid)
    team = team_overview(user_id=uid)
    recipients = list_recipients(user_id=uid)
    ads_ready = bool(
        (status.get("meta") or {}).get("connected")
        or (status.get("google_ads") or {}).get("connected")
    )
    google_needs_reconnect = bool((status.get("google_ads") or {}).get("needs_reconnect"))
    has_team = bool(team.get("has_team"))
    has_recipients = bool(recipients)
    done = is_onboarding_done(uid)
    # 핵심 두 단계(연동 + 수신자)가 끝나면 다시 안 띄움
    if not done and ads_ready and has_recipients:
        dismiss_onboarding(uid)
        done = True
    step = 1
    if ads_ready:
        step = 2
    if ads_ready and has_recipients:
        step = 3
    return {
        "show": not done,
        "step": step,
        "ads_ready": ads_ready,
        "has_team": has_team,
        "has_recipients": has_recipients,
        "google_needs_reconnect": google_needs_reconnect,
        "next_href": (
            "/reports"
            if ads_ready and not has_recipients
            else ("/" if ads_ready and has_recipients else "/connections")
        ),
        "next_label": (
            "리포트 수신자 설정"
            if ads_ready and not has_recipients
            else ("대시보드로" if ads_ready and has_recipients else "광고 계정 연동")
        ),
    }
