from __future__ import annotations

from typing import Any

from app.db import get_conn, now_iso

STICKY_COLORS = ("yellow", "pink", "blue")
BODY_MAX = 500


def _normalize_color(color: str | None) -> str:
    value = (color or "yellow").strip().lower()
    return value if value in STICKY_COLORS else "yellow"


def _normalize_body(body: str | None) -> str:
    text = (body or "").strip()
    if len(text) > BODY_MAX:
        text = text[:BODY_MAX]
    return text


def list_notes(*, user_id: int) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM sticky_notes
            WHERE user_id = ?
            ORDER BY sort_order ASC, id ASC
            """,
            (int(user_id),),
        ).fetchall()
    return [dict(r) for r in rows]


def reorder_notes(*, user_id: int, ordered_ids: list[int]) -> list[dict[str, Any]]:
    uid = int(user_id)
    requested = [int(x) for x in ordered_ids]
    with get_conn() as conn:
        owned = {
            int(r["id"])
            for r in conn.execute(
                "SELECT id FROM sticky_notes WHERE user_id = ?",
                (uid,),
            ).fetchall()
        }
        final = [nid for nid in requested if nid in owned]
        final.extend(nid for nid in owned if nid not in final)
        stamp = now_iso()
        for order, nid in enumerate(final):
            conn.execute(
                """
                UPDATE sticky_notes
                SET sort_order = ?, updated_at = ?
                WHERE id = ? AND user_id = ?
                """,
                (order, stamp, nid, uid),
            )
    return list_notes(user_id=uid)


def create_note(
    *,
    user_id: int,
    body: str = "",
    color: str = "yellow",
) -> dict[str, Any]:
    uid = int(user_id)
    clean_body = _normalize_body(body)
    clean_color = _normalize_color(color)
    stamp = now_iso()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COALESCE(MIN(sort_order), 0) - 1 AS next_order FROM sticky_notes WHERE user_id = ?",
            (uid,),
        ).fetchone()
        sort_order = int(row["next_order"] if row else 0)
        cur = conn.execute(
            """
            INSERT INTO sticky_notes (user_id, body, color, sort_order, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (uid, clean_body, clean_color, sort_order, stamp, stamp),
        )
        note_id = int(cur.lastrowid)
        saved = conn.execute(
            "SELECT * FROM sticky_notes WHERE id = ? AND user_id = ?",
            (note_id, uid),
        ).fetchone()
    return dict(saved) if saved else {
        "id": note_id,
        "user_id": uid,
        "body": clean_body,
        "color": clean_color,
        "sort_order": sort_order,
        "created_at": stamp,
        "updated_at": stamp,
    }


def update_note(
    note_id: int,
    *,
    user_id: int,
    body: str | None = None,
    color: str | None = None,
) -> dict[str, Any] | None:
    uid = int(user_id)
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM sticky_notes WHERE id = ? AND user_id = ?",
            (int(note_id), uid),
        ).fetchone()
        if not existing:
            return None
        new_body = _normalize_body(body) if body is not None else existing["body"]
        new_color = (
            _normalize_color(color) if color is not None else existing["color"]
        )
        conn.execute(
            """
            UPDATE sticky_notes
            SET body = ?, color = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (new_body, new_color, now_iso(), int(note_id), uid),
        )
        row = conn.execute(
            "SELECT * FROM sticky_notes WHERE id = ? AND user_id = ?",
            (int(note_id), uid),
        ).fetchone()
    return dict(row) if row else None


def delete_note(note_id: int, *, user_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM sticky_notes WHERE id = ? AND user_id = ?",
            (int(note_id), int(user_id)),
        )
        return cur.rowcount > 0


def ensure_default_sticky(*, user_id: int) -> list[dict[str, Any]]:
    """메모가 없으면 빈 포스트잇 한 장을 만들어 둔다."""
    notes = list_notes(user_id=user_id)
    if notes:
        return notes
    create_note(user_id=user_id, body="", color="yellow")
    return list_notes(user_id=user_id)
