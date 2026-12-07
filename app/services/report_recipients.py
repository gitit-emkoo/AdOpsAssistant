from __future__ import annotations

import re
from typing import Any

from app.config import get_settings
from app.db import get_conn, now_iso

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
EMAIL_MAX = 120


def _normalize_email(email: str | None) -> str:
    value = (email or "").strip().lower()
    if not value:
        raise ValueError("이메일 주소를 입력하세요.")
    if len(value) > EMAIL_MAX:
        raise ValueError("이메일이 너무 깁니다.")
    if not EMAIL_RE.match(value):
        raise ValueError("이메일 형식이 올바르지 않습니다.")
    return value


def list_recipients(*, user_id: int) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT id, user_id, email, created_at
            FROM report_email_recipients
            WHERE user_id = ?
            ORDER BY id ASC
            """,
            (int(user_id),),
        ).fetchall()
    return [dict(r) for r in rows]


def add_recipient(*, user_id: int, email: str) -> dict[str, Any]:
    normalized = _normalize_email(email)
    stamp = now_iso()
    with get_conn() as conn:
        existing = conn.execute(
            """
            SELECT id, user_id, email, created_at
            FROM report_email_recipients
            WHERE user_id = ? AND email = ?
            """,
            (int(user_id), normalized),
        ).fetchone()
        if existing:
            raise ValueError("이미 등록된 이메일입니다.")
        cur = conn.execute(
            """
            INSERT INTO report_email_recipients (user_id, email, created_at)
            VALUES (?, ?, ?)
            """,
            (int(user_id), normalized, stamp),
        )
        row = conn.execute(
            """
            SELECT id, user_id, email, created_at
            FROM report_email_recipients WHERE id = ?
            """,
            (cur.lastrowid,),
        ).fetchone()
    return dict(row)


def delete_recipient(*, user_id: int, recipient_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute(
            """
            DELETE FROM report_email_recipients
            WHERE id = ? AND user_id = ?
            """,
            (int(recipient_id), int(user_id)),
        )
        return cur.rowcount > 0


def ensure_default_recipient(*, user_id: int, email: str | None) -> list[dict[str, Any]]:
    """목록이 비어 있으면 로그인 이메일을 하나 넣어 둡니다."""
    items = list_recipients(user_id=user_id)
    if items:
        return items
    try:
        add_recipient(user_id=user_id, email=email or "")
    except ValueError:
        return []
    return list_recipients(user_id=user_id)


def resolve_recipients(*, user_id: int | None = None) -> list[str]:
    """발송용 수신자. 사용자 목록 → 없으면 전역 EMAIL_TO."""
    emails: list[str] = []
    seen: set[str] = set()

    with get_conn() as conn:
        if user_id is not None:
            rows = conn.execute(
                """
                SELECT email FROM report_email_recipients
                WHERE user_id = ?
                ORDER BY id ASC
                """,
                (int(user_id),),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT DISTINCT email FROM report_email_recipients
                ORDER BY email ASC
                """
            ).fetchall()

    for row in rows:
        value = (row["email"] or "").strip().lower()
        if value and value not in seen:
            seen.add(value)
            emails.append(value)

    if emails:
        return emails

    for value in get_settings().email_recipients:
        normalized = value.strip().lower()
        if normalized and normalized not in seen:
            seen.add(normalized)
            emails.append(normalized)
    return emails
