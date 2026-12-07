from __future__ import annotations

import secrets
import string
from typing import Any

from app.db import get_conn, now_iso

CODE_ALPHABET = string.ascii_uppercase + string.digits


def _new_invite_code(length: int = 8) -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))


def _user_email(conn, user_id: int) -> str:
    row = conn.execute("SELECT email FROM users WHERE id = ?", (int(user_id),)).fetchone()
    return str(row["email"]) if row else ""


def list_teams_for_user(*, user_id: int) -> list[dict[str, Any]]:
    uid = int(user_id)
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT t.*, m.role,
                   (SELECT COUNT(*) FROM team_members tm WHERE tm.team_id = t.id) AS member_count
            FROM teams t
            JOIN team_members m ON m.team_id = t.id
            WHERE m.user_id = ?
            ORDER BY t.id ASC
            """,
            (uid,),
        ).fetchall()
        active = conn.execute(
            "SELECT active_team_id FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
    active_id = int(active["active_team_id"]) if active and active["active_team_id"] else None
    items = []
    for r in rows:
        item = dict(r)
        item["is_active"] = active_id == int(item["id"])
        items.append(item)
    return items


def get_active_team(*, user_id: int) -> dict[str, Any] | None:
    teams = list_teams_for_user(user_id=user_id)
    if not teams:
        return None
    for t in teams:
        if t.get("is_active"):
            return t
    # 활성 팀이 없으면 첫 팀으로 고정
    first = teams[0]
    set_active_team(user_id=user_id, team_id=int(first["id"]))
    first["is_active"] = True
    return first


def set_active_team(*, user_id: int, team_id: int | None) -> dict[str, Any] | None:
    uid = int(user_id)
    with get_conn() as conn:
        if team_id is None:
            conn.execute(
                "UPDATE users SET active_team_id = NULL WHERE id = ?",
                (uid,),
            )
            return None
        member = conn.execute(
            "SELECT 1 FROM team_members WHERE team_id = ? AND user_id = ?",
            (int(team_id), uid),
        ).fetchone()
        if not member:
            raise ValueError("해당 팀의 멤버가 아닙니다.")
        conn.execute(
            "UPDATE users SET active_team_id = ? WHERE id = ?",
            (int(team_id), uid),
        )
        row = conn.execute("SELECT * FROM teams WHERE id = ?", (int(team_id),)).fetchone()
    return dict(row) if row else None


def team_member_ids(*, user_id: int) -> list[int]:
    """활성 팀이 있으면 팀원 user_id 목록, 없으면 본인만."""
    team = get_active_team(user_id=user_id)
    if not team:
        return [int(user_id)]
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT user_id FROM team_members WHERE team_id = ? ORDER BY user_id",
            (int(team["id"]),),
        ).fetchall()
    ids = [int(r["user_id"]) for r in rows]
    return ids or [int(user_id)]


def team_overview(*, user_id: int) -> dict[str, Any]:
    teams = list_teams_for_user(user_id=user_id)
    active = next((t for t in teams if t.get("is_active")), None)
    members: list[dict[str, Any]] = []
    if active:
        with get_conn() as conn:
            rows = conn.execute(
                """
                SELECT m.user_id, m.role, m.joined_at, u.email
                FROM team_members m
                JOIN users u ON u.id = m.user_id
                WHERE m.team_id = ?
                ORDER BY m.id ASC
                """,
                (int(active["id"]),),
            ).fetchall()
            members = [dict(r) for r in rows]
    return {
        "teams": teams,
        "active": active,
        "members": members,
        "has_team": bool(active),
    }


def create_team(*, user_id: int, name: str) -> dict[str, Any]:
    uid = int(user_id)
    clean = (name or "").strip() or "우리 팀"
    if len(clean) > 40:
        clean = clean[:40]
    stamp = now_iso()
    with get_conn() as conn:
        for _ in range(8):
            code = _new_invite_code()
            exists = conn.execute(
                "SELECT 1 FROM teams WHERE invite_code = ?",
                (code,),
            ).fetchone()
            if exists:
                continue
            cur = conn.execute(
                """
                INSERT INTO teams (name, invite_code, created_by, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (clean, code, uid, stamp),
            )
            team_id = int(cur.lastrowid)
            conn.execute(
                """
                INSERT INTO team_members (team_id, user_id, role, joined_at)
                VALUES (?, ?, 'owner', ?)
                """,
                (team_id, uid, stamp),
            )
            conn.execute(
                "UPDATE users SET active_team_id = ? WHERE id = ?",
                (team_id, uid),
            )
            row = conn.execute("SELECT * FROM teams WHERE id = ?", (team_id,)).fetchone()
            item = dict(row)
            item["role"] = "owner"
            item["is_active"] = True
            item["member_count"] = 1
            return item
    raise ValueError("초대 코드 생성에 실패했습니다. 다시 시도하세요.")


def join_team(*, user_id: int, invite_code: str) -> dict[str, Any]:
    uid = int(user_id)
    code = (invite_code or "").strip().upper()
    if not code:
        raise ValueError("초대 코드를 입력하세요.")
    stamp = now_iso()
    with get_conn() as conn:
        team = conn.execute(
            "SELECT * FROM teams WHERE invite_code = ?",
            (code,),
        ).fetchone()
        if not team:
            raise ValueError("초대 코드를 찾을 수 없습니다.")
        team_id = int(team["id"])
        already = conn.execute(
            "SELECT 1 FROM team_members WHERE team_id = ? AND user_id = ?",
            (team_id, uid),
        ).fetchone()
        if not already:
            conn.execute(
                """
                INSERT INTO team_members (team_id, user_id, role, joined_at)
                VALUES (?, ?, 'member', ?)
                """,
                (team_id, uid, stamp),
            )
        conn.execute(
            "UPDATE users SET active_team_id = ? WHERE id = ?",
            (team_id, uid),
        )
        item = dict(team)
        item["role"] = "owner" if int(team["created_by"]) == uid else "member"
        item["is_active"] = True
        return item


def leave_team(*, user_id: int, team_id: int) -> bool:
    uid = int(user_id)
    tid = int(team_id)
    with get_conn() as conn:
        member = conn.execute(
            "SELECT role FROM team_members WHERE team_id = ? AND user_id = ?",
            (tid, uid),
        ).fetchone()
        if not member:
            return False
        # 혼자 남은 owner면 팀 삭제
        count = conn.execute(
            "SELECT COUNT(*) AS c FROM team_members WHERE team_id = ?",
            (tid,),
        ).fetchone()
        members_left = int(count["c"]) if count else 0
        conn.execute(
            "DELETE FROM team_members WHERE team_id = ? AND user_id = ?",
            (tid, uid),
        )
        # 내 팀 공유 할 일은 개인으로 되돌림
        conn.execute(
            """
            UPDATE tasks
            SET visibility = 'personal', team_id = NULL, updated_at = ?
            WHERE user_id = ? AND team_id = ?
            """,
            (now_iso(), uid, tid),
        )
        active = conn.execute(
            "SELECT active_team_id FROM users WHERE id = ?",
            (uid,),
        ).fetchone()
        if active and active["active_team_id"] and int(active["active_team_id"]) == tid:
            conn.execute(
                "UPDATE users SET active_team_id = NULL WHERE id = ?",
                (uid,),
            )
        if members_left <= 1:
            conn.execute("DELETE FROM team_members WHERE team_id = ?", (tid,))
            conn.execute(
                """
                UPDATE tasks
                SET visibility = 'personal', team_id = NULL, updated_at = ?
                WHERE team_id = ?
                """,
                (now_iso(), tid),
            )
            conn.execute("DELETE FROM teams WHERE id = ?", (tid,))
        return True


def user_in_team(*, user_id: int, team_id: int) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM team_members WHERE team_id = ? AND user_id = ?",
            (int(team_id), int(user_id)),
        ).fetchone()
    return bool(row)


def can_access_task(*, user_id: int, task: dict[str, Any]) -> bool:
    if int(task.get("user_id") or 0) == int(user_id):
        return True
    if (task.get("visibility") or "personal") != "team":
        return False
    team_id = task.get("team_id")
    if not team_id:
        return False
    return user_in_team(user_id=user_id, team_id=int(team_id))
