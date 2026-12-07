from __future__ import annotations

import re
import uuid
from typing import Any

from app.db import get_conn, now_iso

# 모든 새 계정 기본 카테고리 (이 5개만)
DEFAULT_CATEGORIES: list[tuple[str, str, str]] = [
    ("schedule", "일정", "schedule"),
    ("finance", "재무", "finance"),
    ("tax", "세무", "tax"),
    ("ads", "광고", "ads"),
    ("marketing", "마케팅", "marketing"),
]

# 마케팅 시드/기존 데이터용 — 기본은 아니지만 해당 사용자에게 유지·생성
USER_EXTRA_CATEGORIES: list[tuple[str, str, str]] = [
    ("badaya", "바다야", "badaya"),
    ("catonice", "캣온아이스", "catonice"),
    ("seoro", "서로", "seoro"),
    ("ben", "벤", "ben"),
    ("baedal", "배달의경제", "baedal"),
    ("maptohere", "맵투히어", "maptohere"),
    ("practice", "AI연습", "practice"),
    ("rest", "휴식", "rest"),
]

PROTECTED_SLUG = "schedule"
FALLBACK_SLUG = "schedule"

TONE_KEYS = tuple(f"tone{i}" for i in range(8))
LABEL_MAX = 40


def _slug_from_label(label: str) -> str:
    ascii_part = re.sub(r"[^a-z0-9]+", "", (label or "").lower())
    if ascii_part:
        return ascii_part[:24]
    return f"c{uuid.uuid4().hex[:8]}"


def _normalize_label(label: str | None) -> str:
    text = (label or "").strip()
    if not text:
        raise ValueError("카테고리 이름을 입력하세요.")
    if len(text) > LABEL_MAX:
        text = text[:LABEL_MAX]
    return text


def list_categories(*, user_id: int) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM task_categories
            WHERE user_id = ?
            ORDER BY sort_order ASC, id ASC
            """,
            (int(user_id),),
        ).fetchall()
    return [dict(r) for r in rows]


def _insert_category(
    conn,
    *,
    user_id: int,
    slug: str,
    label: str,
    color_key: str,
    sort_order: int,
    stamp: str,
) -> None:
    conn.execute(
        """
        INSERT INTO task_categories
            (user_id, slug, label, color_key, sort_order, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (int(user_id), slug, label, color_key, sort_order, stamp, stamp),
    )


def _ensure_specs(
    conn,
    *,
    user_id: int,
    specs: list[tuple[str, str, str]],
    start_order: int = 0,
) -> None:
    uid = int(user_id)
    stamp = now_iso()
    existing = {
        row["slug"]: dict(row)
        for row in conn.execute(
            "SELECT * FROM task_categories WHERE user_id = ?",
            (uid,),
        ).fetchall()
    }
    order = start_order
    for slug, label, color_key in specs:
        if slug in existing:
            continue
        while any(int(v.get("sort_order") or 0) == order for v in existing.values()):
            order += 1
        _insert_category(
            conn,
            user_id=uid,
            slug=slug,
            label=label,
            color_key=color_key,
            sort_order=order,
            stamp=stamp,
        )
        existing[slug] = {"slug": slug, "sort_order": order}
        order += 1


def _migrate_general_to_schedule(conn, *, user_id: int) -> None:
    uid = int(user_id)
    rows = conn.execute(
        "SELECT slug FROM task_categories WHERE user_id = ?",
        (uid,),
    ).fetchall()
    slugs = {r["slug"] for r in rows}
    stamp = now_iso()

    if "general" in slugs and "schedule" not in slugs:
        conn.execute(
            """
            UPDATE task_categories
            SET slug = ?, label = ?, color_key = ?, updated_at = ?
            WHERE user_id = ? AND slug = 'general'
            """,
            ("schedule", "일정", "schedule", stamp, uid),
        )
        conn.execute(
            "UPDATE tasks SET category = 'schedule' WHERE user_id = ? AND category = 'general'",
            (uid,),
        )
    elif "general" in slugs and "schedule" in slugs:
        conn.execute(
            "UPDATE tasks SET category = 'schedule' WHERE user_id = ? AND category = 'general'",
            (uid,),
        )
        conn.execute(
            "DELETE FROM task_categories WHERE user_id = ? AND slug = 'general'",
            (uid,),
        )

    if "maptotable" in slugs and "maptohere" not in slugs:
        conn.execute(
            """
            UPDATE task_categories
            SET slug = 'maptohere', label = '맵투히어', color_key = 'maptohere',
                updated_at = ?
            WHERE user_id = ? AND slug = 'maptotable'
            """,
            (stamp, uid),
        )
    conn.execute(
        "UPDATE tasks SET category = 'maptohere' WHERE user_id = ? AND category = 'maptotable'",
        (uid,),
    )


def ensure_default_categories(*, user_id: int) -> list[dict[str, Any]]:
    """기본 5개 보장. 기존 브랜드 카테고리는 삭제하지 않고 사용자 데이터로 유지."""
    uid = int(user_id)
    with get_conn() as conn:
        had_any = conn.execute(
            "SELECT 1 FROM task_categories WHERE user_id = ? LIMIT 1",
            (uid,),
        ).fetchone()
        _migrate_general_to_schedule(conn, user_id=uid)
        _ensure_specs(conn, user_id=uid, specs=DEFAULT_CATEGORIES, start_order=0)
        # 이미 쓰던 계정이면 브랜드/연습 카테고리도 사용자 소유로 보강
        if had_any:
            _ensure_specs(
                conn,
                user_id=uid,
                specs=USER_EXTRA_CATEGORIES,
                start_order=len(DEFAULT_CATEGORIES),
            )
    return list_categories(user_id=uid)


def ensure_user_extra_categories(*, user_id: int) -> list[dict[str, Any]]:
    """마케팅 시드 등에서 쓰는 브랜드 카테고리를 해당 사용자에게 생성."""
    uid = int(user_id)
    ensure_default_categories(user_id=uid)
    with get_conn() as conn:
        _ensure_specs(
            conn,
            user_id=uid,
            specs=USER_EXTRA_CATEGORIES,
            start_order=len(DEFAULT_CATEGORIES),
        )
    return list_categories(user_id=uid)


def create_category(*, user_id: int, label: str) -> dict[str, Any]:
    uid = int(user_id)
    clean_label = _normalize_label(label)
    ensure_default_categories(user_id=uid)
    slug = _slug_from_label(clean_label)
    stamp = now_iso()
    with get_conn() as conn:
        base = slug
        n = 2
        while conn.execute(
            "SELECT 1 FROM task_categories WHERE user_id = ? AND slug = ?",
            (uid, slug),
        ).fetchone():
            slug = f"{base}{n}"[:28]
            n += 1
        row = conn.execute(
            "SELECT COALESCE(MAX(sort_order), -1) + 1 AS next_order FROM task_categories WHERE user_id = ?",
            (uid,),
        ).fetchone()
        sort_order = int(row["next_order"] if row else 0)
        tone = TONE_KEYS[sort_order % len(TONE_KEYS)]
        cur = conn.execute(
            """
            INSERT INTO task_categories
                (user_id, slug, label, color_key, sort_order, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (uid, slug, clean_label, tone, sort_order, stamp, stamp),
        )
        note_id = int(cur.lastrowid)
        saved = conn.execute(
            "SELECT * FROM task_categories WHERE id = ? AND user_id = ?",
            (note_id, uid),
        ).fetchone()
    return dict(saved) if saved else {
        "id": note_id,
        "user_id": uid,
        "slug": slug,
        "label": clean_label,
        "color_key": tone,
        "sort_order": sort_order,
        "created_at": stamp,
        "updated_at": stamp,
    }


def update_category(
    category_id: int,
    *,
    user_id: int,
    label: str | None = None,
) -> dict[str, Any] | None:
    uid = int(user_id)
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM task_categories WHERE id = ? AND user_id = ?",
            (int(category_id), uid),
        ).fetchone()
        if not existing:
            return None
        new_label = (
            _normalize_label(label) if label is not None else existing["label"]
        )
        conn.execute(
            """
            UPDATE task_categories
            SET label = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (new_label, now_iso(), int(category_id), uid),
        )
        row = conn.execute(
            "SELECT * FROM task_categories WHERE id = ? AND user_id = ?",
            (int(category_id), uid),
        ).fetchone()
    return dict(row) if row else None


def delete_category(category_id: int, *, user_id: int) -> bool:
    uid = int(user_id)
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM task_categories WHERE id = ? AND user_id = ?",
            (int(category_id), uid),
        ).fetchone()
        if not existing:
            return False
        slug = existing["slug"]
        if slug == PROTECTED_SLUG:
            raise ValueError("일정 카테고리는 삭제할 수 없습니다.")
        conn.execute(
            "UPDATE tasks SET category = ? WHERE user_id = ? AND category = ?",
            (FALLBACK_SLUG, uid, slug),
        )
        cur = conn.execute(
            "DELETE FROM task_categories WHERE id = ? AND user_id = ?",
            (int(category_id), uid),
        )
        return cur.rowcount > 0


def category_label_map(*, user_id: int) -> dict[str, str]:
    return {c["slug"]: c["label"] for c in ensure_default_categories(user_id=user_id)}


def category_color_map(*, user_id: int) -> dict[str, str]:
    return {
        c["slug"]: c["color_key"] for c in ensure_default_categories(user_id=user_id)
    }
