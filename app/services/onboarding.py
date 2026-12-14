from __future__ import annotations

from typing import Any

from app.db import get_conn
from app.services.business_profile import is_profile_done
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
    """사업 프로필 → 광고 연동 → 리포트 수신자.

    팀은 선택. 연동 + 수신자가 모두 되면 카드 자동 완료.
    """
    uid = int(user_id)
    profile_ready = is_profile_done(uid)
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
    if not done and profile_ready and ads_ready and has_recipients:
        dismiss_onboarding(uid)
        done = True

    if not profile_ready:
        step = 1
        next_href = "/onboarding/profile"
        next_label = "사업 정보 입력"
    elif not ads_ready:
        step = 2
        next_href = "/connections?tab=google&onboarding=1"
        next_label = "Google 광고 연동"
    elif not has_recipients:
        step = 3
        next_href = "/reports"
        next_label = "리포트 메일 받을 주소"
    else:
        step = 4
        next_href = "/"
        next_label = "대시보드로"

    steps = [
        {
            "id": 1,
            "label": "사업·목표",
            "hint": "완료" if profile_ready else "맞춤 숫자",
            "done": profile_ready,
            "href": "/onboarding/profile",
        },
        {
            "id": 2,
            "label": "광고 연동",
            "hint": "완료" if ads_ready else "Google 권장",
            "done": ads_ready,
            "href": "/connections?tab=google&onboarding=1",
        },
        {
            "id": 3,
            "label": "리포트 메일",
            "hint": "완료" if has_recipients else "수신 주소",
            "done": has_recipients,
            "href": "/reports",
        },
    ]

    return {
        "show": not done,
        "step": step,
        "profile_ready": profile_ready,
        "ads_ready": ads_ready,
        "has_team": has_team,
        "has_recipients": has_recipients,
        "google_needs_reconnect": google_needs_reconnect,
        "next_href": next_href,
        "next_label": next_label,
        "total_steps": 3,
        "steps": steps,
    }
