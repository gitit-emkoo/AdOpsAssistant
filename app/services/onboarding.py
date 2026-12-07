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
    uid = int(user_id)
    status = connection_status_summary(uid)
    team = team_overview(user_id=uid)
    recipients = list_recipients(user_id=uid)
    ads_ready = bool(
        (status.get("meta") or {}).get("connected")
        or (status.get("google_ads") or {}).get("connected")
    )
    has_team = bool(team.get("has_team"))
    has_recipients = bool(recipients)
    done = is_onboarding_done(uid)
    # 광고 연동이 되면 자동으로 끝낸 것으로 본다 (나중에 다시 안 띄움)
    if not done and ads_ready:
        dismiss_onboarding(uid)
        done = True
    return {
        "show": not done,
        "ads_ready": ads_ready,
        "has_team": has_team,
        "has_recipients": has_recipients,
    }
