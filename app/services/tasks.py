from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import Any

from app.db import get_conn, now_iso, today_iso

RECURRENCE_TYPES = {"none", "monthly", "weekly", "daily"}
OCCURRENCE_RECURRENCE = {"monthly", "weekly", "daily"}
MARKETING_SEED_NOTE = "marketing_seed_v1"


def list_tasks(
    status: str | None = "open",
    *,
    user_id: int | None = None,
) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if status and user_id is not None:
            rows = conn.execute(
                """
                SELECT * FROM tasks
                WHERE status = ? AND user_id = ?
                ORDER BY
                  CASE WHEN due_date IS NULL THEN 1 ELSE 0 END,
                  due_date ASC,
                  id DESC
                """,
                (status, int(user_id)),
            ).fetchall()
        elif status:
            rows = conn.execute(
                """
                SELECT * FROM tasks
                WHERE status = ?
                ORDER BY
                  CASE WHEN due_date IS NULL THEN 1 ELSE 0 END,
                  due_date ASC,
                  id DESC
                """,
                (status,),
            ).fetchall()
        elif user_id is not None:
            rows = conn.execute(
                "SELECT * FROM tasks WHERE user_id = ? ORDER BY id DESC LIMIT 100",
                (int(user_id),),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM tasks ORDER BY id DESC LIMIT 100"
            ).fetchall()
    return [dict(r) for r in rows]


def _normalize_active_dates(
    active_from: str | None, active_until: str | None
) -> tuple[str | None, str | None]:
    af = (active_from or "").strip() or None
    au = (active_until or "").strip() or None
    if af and au and af > au:
        raise ValueError("노출 시작일이 종료일보다 늦을 수 없습니다.")
    return af, au


def _parse_weekdays(
    recur_weekdays: str | list[int] | None,
    recur_weekday: int | None = None,
) -> list[int]:
    values: list[int] = []
    if isinstance(recur_weekdays, list):
        values = [int(v) for v in recur_weekdays]
    elif isinstance(recur_weekdays, str) and recur_weekdays.strip():
        for part in recur_weekdays.replace(" ", "").split(","):
            if part == "":
                continue
            values.append(int(part))
    elif recur_weekday is not None and str(recur_weekday) != "":
        values = [int(recur_weekday)]
    uniq = sorted({v for v in values if 0 <= v <= 6})
    return uniq


def _weekdays_csv(weekdays: list[int]) -> str:
    return ",".join(str(v) for v in weekdays)


def _task_weekdays(task: dict[str, Any]) -> list[int]:
    return _parse_weekdays(task.get("recur_weekdays"), task.get("recur_weekday"))


def _normalize_recurrence(
    recurrence: str,
    *,
    due_date: str | None,
    recur_day: int | None,
    recur_weekday: int | None,
    recur_weekdays: str | list[int] | None = None,
) -> tuple[str, str | None, int | None, str | None]:
    recurrence = (recurrence or "none").lower()
    if recurrence not in RECURRENCE_TYPES:
        raise ValueError("recurrence must be none, monthly, weekly, or daily")

    if recurrence == "monthly":
        if not recur_day or not (1 <= int(recur_day) <= 31):
            raise ValueError("monthly 반복은 recur_day(1-31)가 필요합니다.")
        return recurrence, None, int(recur_day), None

    if recurrence == "weekly":
        weekdays = _parse_weekdays(recur_weekdays, recur_weekday)
        if not weekdays:
            raise ValueError("weekly 반복은 요일(월~일)을 하나 이상 선택해야 합니다.")
        return recurrence, None, weekdays[0], _weekdays_csv(weekdays)

    if recurrence == "daily":
        return recurrence, None, None, None

    return recurrence, due_date, None, None


def _in_active_window(task: dict[str, Any], day: date) -> bool:
    day_s = day.isoformat()
    active_from = task.get("active_from")
    active_until = task.get("active_until")
    if active_from and day_s < str(active_from):
        return False
    if active_until and day_s > str(active_until):
        return False
    return True


def create_task(
    title: str,
    category: str = "schedule",
    due_date: str | None = None,
    amount: float | None = None,
    notes: str | None = None,
    recurrence: str = "none",
    recur_day: int | None = None,
    recur_weekday: int | None = None,
    recur_weekdays: str | list[int] | None = None,
    active_from: str | None = None,
    active_until: str | None = None,
    visibility: str = "personal",
    *,
    user_id: int,
) -> dict[str, Any]:
    from app.services.teams import get_active_team

    recurrence, due_date, recur_day, weekdays_csv = _normalize_recurrence(
        recurrence,
        due_date=due_date,
        recur_day=recur_day,
        recur_weekday=recur_weekday,
        recur_weekdays=recur_weekdays,
    )
    active_from, active_until = _normalize_active_dates(active_from, active_until)
    primary_weekday = int(weekdays_csv.split(",")[0]) if weekdays_csv else None

    vis = (visibility or "personal").lower()
    if vis not in {"personal", "team"}:
        vis = "personal"
    team_id = None
    if vis == "team":
        active = get_active_team(user_id=user_id)
        if not active:
            raise ValueError("팀이 없어 공유 할 일을 만들 수 없습니다. 먼저 팀에 참가하세요.")
        team_id = int(active["id"])

    ts = now_iso()
    with get_conn() as conn:
        order_row = conn.execute(
            "SELECT COALESCE(MAX(sort_order), 0) + 1 AS next_order FROM tasks WHERE user_id = ?",
            (int(user_id),),
        ).fetchone()
        sort_order = int(order_row["next_order"] if order_row else 1)
        cur = conn.execute(
            """
            INSERT INTO tasks (
                user_id, team_id, visibility, title, category, due_date, amount, notes, status,
                recurrence, recur_day, recur_weekday, recur_weekdays,
                active_from, active_until, sort_order,
                created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(user_id),
                team_id,
                vis,
                title,
                category,
                due_date,
                amount,
                notes,
                recurrence,
                recur_day,
                primary_weekday,
                weekdays_csv,
                active_from,
                active_until,
                sort_order,
                ts,
                ts,
            ),
        )
        task_id = cur.lastrowid
        row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return dict(row)


def _occurrence_date(year: int, month: int, recur_day: int) -> date:
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(int(recur_day), last_day))


def _completed_set(conn, task_ids: list[int], start: str, end: str) -> set[tuple[int, str]]:
    if not task_ids:
        return set()
    placeholders = ",".join("?" for _ in task_ids)
    rows = conn.execute(
        f"""
        SELECT task_id, occurrence_date
        FROM task_completions
        WHERE task_id IN ({placeholders})
          AND occurrence_date >= ?
          AND occurrence_date <= ?
        """,
        (*task_ids, start, end),
    ).fetchall()
    return {(int(r["task_id"]), r["occurrence_date"]) for r in rows}


def _expand_recurring_events(
    recurring: list[dict[str, Any]],
    completed: set[tuple[int, str]],
    first: date,
    last: date,
) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    cursor = first
    while cursor <= last:
        for row in recurring:
            if not _in_active_window(row, cursor):
                continue
            recurrence = (row.get("recurrence") or "none").lower()
            matches = False
            if recurrence == "monthly":
                day = row.get("recur_day")
                if day is None:
                    continue
                matches = cursor == _occurrence_date(cursor.year, cursor.month, int(day))
            elif recurrence == "weekly":
                weekdays = _task_weekdays(row)
                if not weekdays:
                    continue
                matches = cursor.weekday() in weekdays
            elif recurrence == "daily":
                matches = True
            if not matches:
                continue
            occ = cursor.isoformat()
            item = dict(row)
            item["occurrence_date"] = occ
            item["is_recurring"] = True
            item["completed"] = (int(row["id"]), occ) in completed
            events.append(item)
        cursor += timedelta(days=1)
    return events


def calendar_month(
    year: int | None = None,
    month: int | None = None,
    *,
    user_id: int,
) -> dict[str, Any]:
    from app.services.teams import get_active_team

    today = date.today()
    year = year or today.year
    month = month or today.month
    first = date(year, month, 1)
    last_day = calendar.monthrange(year, month)[1]
    last = date(year, month, last_day)
    start_pad = first.isoweekday() % 7  # Sunday-start grid (일~토)
    uid = int(user_id)
    active_team = get_active_team(user_id=uid)
    team_id = int(active_team["id"]) if active_team else None

    with get_conn() as conn:
        # 내 개인 할 일 + (활성 팀이 있으면) 팀 공유 할 일
        if team_id is not None:
            one_time = conn.execute(
                """
                SELECT t.*, u.email AS owner_email
                FROM tasks t
                LEFT JOIN users u ON u.id = t.user_id
                WHERE (
                    (t.user_id = ? AND COALESCE(t.visibility, 'personal') = 'personal')
                    OR (t.team_id = ? AND COALESCE(t.visibility, 'personal') = 'team')
                )
                  AND COALESCE(t.recurrence, 'none') = 'none'
                  AND t.due_date IS NOT NULL
                  AND t.due_date >= ?
                  AND t.due_date <= ?
                  AND t.status IN ('open', 'done')
                ORDER BY t.due_date ASC, t.id ASC
                """,
                (uid, team_id, first.isoformat(), last.isoformat()),
            ).fetchall()
            recurring = conn.execute(
                """
                SELECT t.*, u.email AS owner_email
                FROM tasks t
                LEFT JOIN users u ON u.id = t.user_id
                WHERE (
                    (t.user_id = ? AND COALESCE(t.visibility, 'personal') = 'personal')
                    OR (t.team_id = ? AND COALESCE(t.visibility, 'personal') = 'team')
                )
                  AND t.status = 'open'
                  AND t.recurrence IN ('monthly', 'weekly', 'daily')
                ORDER BY t.id ASC
                """,
                (uid, team_id),
            ).fetchall()
        else:
            one_time = conn.execute(
                """
                SELECT t.*, u.email AS owner_email
                FROM tasks t
                LEFT JOIN users u ON u.id = t.user_id
                WHERE t.user_id = ?
                  AND COALESCE(t.recurrence, 'none') = 'none'
                  AND t.due_date IS NOT NULL
                  AND t.due_date >= ?
                  AND t.due_date <= ?
                  AND t.status IN ('open', 'done')
                ORDER BY t.due_date ASC, t.id ASC
                """,
                (uid, first.isoformat(), last.isoformat()),
            ).fetchall()
            recurring = conn.execute(
                """
                SELECT t.*, u.email AS owner_email
                FROM tasks t
                LEFT JOIN users u ON u.id = t.user_id
                WHERE t.user_id = ?
                  AND t.status = 'open'
                  AND t.recurrence IN ('monthly', 'weekly', 'daily')
                ORDER BY t.id ASC
                """,
                (uid,),
            ).fetchall()

        events: list[dict[str, Any]] = []
        for row in one_time:
            item = dict(row)
            due = date.fromisoformat(item["due_date"])
            if not _in_active_window(item, due):
                continue
            item["occurrence_date"] = item["due_date"]
            item["is_recurring"] = False
            item["completed"] = (item.get("status") or "") == "done"
            item["owner_label"] = _owner_label(item)
            events.append(item)

        recurring_dicts = [dict(r) for r in recurring]
        for item in recurring_dicts:
            item["owner_label"] = _owner_label(item)
        completed = _completed_set(
            conn,
            [int(r["id"]) for r in recurring_dicts],
            first.isoformat(),
            last.isoformat(),
        )
        events.extend(
            _expand_recurring_events(recurring_dicts, completed, first, last)
        )

    def _event_sort_key(e: dict[str, Any]) -> tuple[int, int]:
        return (int(e.get("sort_order") or 0), int(e.get("id") or 0))

    by_date: dict[str, list[dict[str, Any]]] = {}
    for event in events:
        by_date.setdefault(event["occurrence_date"], []).append(event)
    for day_events in by_date.values():
        day_events.sort(key=_event_sort_key)

    cells: list[dict[str, Any]] = []
    for _ in range(start_pad):
        cells.append({"date": None, "events": []})
    for day in range(1, last_day + 1):
        d = date(year, month, day).isoformat()
        cells.append(
            {
                "date": d,
                "day": day,
                "is_today": d == today.isoformat(),
                "events": by_date.get(d, []),
            }
        )
    while len(cells) % 7 != 0:
        cells.append({"date": None, "events": []})

    prev_month = month - 1 or 12
    prev_year = year - 1 if month == 1 else year
    next_month = month + 1 if month < 12 else 1
    next_year = year + 1 if month == 12 else year

    return {
        "year": year,
        "month": month,
        "label": f"{year}년 {month}월",
        "cells": cells,
        "events": sorted(
            events,
            key=lambda e: (e["occurrence_date"], *_event_sort_key(e)),
        ),
        "prev": {"year": prev_year, "month": prev_month},
        "next": {"year": next_year, "month": next_month},
    }


def reorder_tasks(*, user_id: int, ordered_ids: list[int]) -> dict[str, Any]:
    """Update sort_order for accessible tasks to match ordered_ids."""
    from app.services.teams import can_access_task

    uid = int(user_id)
    requested = [int(x) for x in ordered_ids]
    if not requested:
        return {"ok": True, "updated": 0}

    with get_conn() as conn:
        placeholders = ",".join("?" for _ in requested)
        rows = conn.execute(
            f"""
            SELECT t.*, u.email AS owner_email
            FROM tasks t
            LEFT JOIN users u ON u.id = t.user_id
            WHERE t.id IN ({placeholders})
            """,
            tuple(requested),
        ).fetchall()
        by_id = {int(r["id"]): dict(r) for r in rows}
        allowed: list[int] = []
        for tid in requested:
            item = by_id.get(tid)
            if not item:
                continue
            if can_access_task(user_id=uid, task=item):
                allowed.append(tid)
        stamp = now_iso()
        for order, tid in enumerate(allowed):
            conn.execute(
                """
                UPDATE tasks
                SET sort_order = ?, updated_at = ?
                WHERE id = ?
                """,
                (order, stamp, tid),
            )
    return {"ok": True, "updated": len(allowed)}


def _owner_label(task: dict[str, Any]) -> str:
    email = str(task.get("owner_email") or "")
    if email and "@" in email:
        return email.split("@", 1)[0]
    return email or ""


def get_task(task_id: int, *, user_id: int | None = None) -> dict[str, Any] | None:
    from app.services.teams import can_access_task

    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT t.*, u.email AS owner_email
            FROM tasks t
            LEFT JOIN users u ON u.id = t.user_id
            WHERE t.id = ?
            """,
            (task_id,),
        ).fetchone()
    if not row:
        return None
    item = dict(row)
    item["owner_label"] = _owner_label(item)
    if user_id is None:
        return item
    if not can_access_task(user_id=int(user_id), task=item):
        return None
    return item


def update_task(
    task_id: int,
    *,
    user_id: int,
    title: str | None = None,
    category: str | None = None,
    due_date: str | None = None,
    amount: float | None = None,
    notes: str | None = None,
    recurrence: str | None = None,
    recur_day: int | None = None,
    recur_weekday: int | None = None,
    recur_weekdays: str | list[int] | None = None,
    active_from: str | None = None,
    active_until: str | None = None,
    visibility: str | None = None,
) -> dict[str, Any] | None:
    from app.services.teams import get_active_team

    existing = get_task(task_id, user_id=user_id)
    if not existing:
        return None

    new_title = title if title is not None else existing["title"]
    new_category = category if category is not None else existing["category"]
    new_amount = amount if amount is not None else existing.get("amount")
    new_notes = notes if notes is not None else existing.get("notes")
    new_recurrence = (
        recurrence if recurrence is not None else existing.get("recurrence") or "none"
    ).lower()

    if new_recurrence == "monthly":
        day = recur_day if recur_day is not None else existing.get("recur_day")
        weekday = None
        weekdays = None
        due = None
    elif new_recurrence == "weekly":
        day = None
        due = None
        if recur_weekdays is not None or recur_weekday is not None:
            weekdays = recur_weekdays
            weekday = recur_weekday
        else:
            weekdays = existing.get("recur_weekdays")
            weekday = existing.get("recur_weekday")
    elif new_recurrence == "daily":
        day = None
        weekday = None
        weekdays = None
        due = None
    else:
        day = None
        weekday = None
        weekdays = None
        due = due_date if due_date is not None else existing.get("due_date")

    new_recurrence, new_due_date, new_recur_day, new_weekdays_csv = _normalize_recurrence(
        new_recurrence,
        due_date=due,
        recur_day=day,
        recur_weekday=weekday,
        recur_weekdays=weekdays,
    )
    new_primary_weekday = (
        int(new_weekdays_csv.split(",")[0]) if new_weekdays_csv else None
    )

    if active_from is not None or active_until is not None:
        af_src = active_from if active_from is not None else existing.get("active_from")
        au_src = active_until if active_until is not None else existing.get("active_until")
        new_active_from, new_active_until = _normalize_active_dates(af_src, au_src)
    else:
        new_active_from = existing.get("active_from")
        new_active_until = existing.get("active_until")

    new_vis = (
        (visibility if visibility is not None else existing.get("visibility") or "personal")
        .lower()
    )
    if new_vis not in {"personal", "team"}:
        new_vis = "personal"
    new_team_id = existing.get("team_id")
    if new_vis == "team":
        active = get_active_team(user_id=user_id)
        if not active:
            raise ValueError("팀이 없어 공유로 바꿀 수 없습니다.")
        new_team_id = int(active["id"])
    else:
        new_team_id = None

    with get_conn() as conn:
        conn.execute(
            """
            UPDATE tasks
            SET title = ?, category = ?, due_date = ?, amount = ?, notes = ?,
                recurrence = ?, recur_day = ?, recur_weekday = ?, recur_weekdays = ?,
                active_from = ?, active_until = ?,
                visibility = ?, team_id = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                new_title,
                new_category,
                new_due_date,
                new_amount,
                new_notes,
                new_recurrence,
                new_recur_day,
                new_primary_weekday,
                new_weekdays_csv,
                new_active_from,
                new_active_until,
                new_vis,
                new_team_id,
                now_iso(),
                task_id,
            ),
        )
    return get_task(task_id, user_id=user_id)


def delete_task(task_id: int, *, user_id: int) -> bool:
    existing = get_task(task_id, user_id=user_id)
    if not existing:
        return False
    with get_conn() as conn:
        conn.execute("DELETE FROM task_completions WHERE task_id = ?", (task_id,))
        cur = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
        return cur.rowcount > 0


def complete_task(
    task_id: int,
    occurrence_date: str | None = None,
    *,
    user_id: int,
) -> dict[str, Any] | None:
    existing = get_task(task_id, user_id=user_id)
    if not existing:
        return None
    with get_conn() as conn:
        task = dict(existing)
        recurrence = (task.get("recurrence") or "none").lower()
        if recurrence in OCCURRENCE_RECURRENCE:
            if not occurrence_date:
                raise ValueError("반복 할 일은 occurrence_date가 필요합니다.")
            conn.execute(
                """
                INSERT OR IGNORE INTO task_completions (task_id, occurrence_date, completed_at)
                VALUES (?, ?, ?)
                """,
                (task_id, occurrence_date, now_iso()),
            )
            task["occurrence_date"] = occurrence_date
            task["completed"] = True
            return task

        conn.execute(
            "UPDATE tasks SET status = 'done', updated_at = ? WHERE id = ?",
            (now_iso(), task_id),
        )
    return get_task(task_id, user_id=user_id)


def uncomplete_task(
    task_id: int,
    occurrence_date: str | None = None,
    *,
    user_id: int,
) -> dict[str, Any] | None:
    existing = get_task(task_id, user_id=user_id)
    if not existing:
        return None
    with get_conn() as conn:
        task = dict(existing)
        recurrence = (task.get("recurrence") or "none").lower()
        if recurrence in OCCURRENCE_RECURRENCE:
            if not occurrence_date:
                raise ValueError("반복 할 일은 occurrence_date가 필요합니다.")
            conn.execute(
                """
                DELETE FROM task_completions
                WHERE task_id = ? AND occurrence_date = ?
                """,
                (task_id, occurrence_date),
            )
            task["occurrence_date"] = occurrence_date
            task["completed"] = False
            return task

        conn.execute(
            "UPDATE tasks SET status = 'open', updated_at = ? WHERE id = ?",
            (now_iso(), task_id),
        )
    return get_task(task_id, user_id=user_id)


def set_task_done(
    task_id: int,
    *,
    done: bool,
    occurrence_date: str | None = None,
    user_id: int,
) -> dict[str, Any] | None:
    if done:
        return complete_task(task_id, occurrence_date, user_id=user_id)
    return uncomplete_task(task_id, occurrence_date, user_id=user_id)


def due_soon_tasks(within_days: int = 7, *, user_id: int | None = None) -> list[dict[str, Any]]:
    today = date.today()
    end = today + timedelta(days=within_days)
    items: list[dict[str, Any]] = []
    user_clause = "AND user_id = ?" if user_id is not None else ""
    user_params: tuple[Any, ...] = (int(user_id),) if user_id is not None else ()

    with get_conn() as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM tasks
            WHERE status = 'open'
              {user_clause}
              AND COALESCE(recurrence, 'none') = 'none'
              AND due_date IS NOT NULL
              AND due_date <= ?
              AND due_date >= ?
            ORDER BY due_date ASC
            """,
            (*user_params, end.isoformat(), today.isoformat()),
        ).fetchall()
        for row in rows:
            item = dict(row)
            due = date.fromisoformat(item["due_date"])
            if _in_active_window(item, due):
                items.append(item)

        recurring = conn.execute(
            f"""
            SELECT * FROM tasks
            WHERE status = 'open'
              {user_clause}
              AND recurrence IN ('monthly', 'weekly', 'daily')
            """,
            user_params,
        ).fetchall()
        recurring_dicts = [dict(r) for r in recurring]
        completed = _completed_set(
            conn,
            [int(r["id"]) for r in recurring_dicts],
            today.isoformat(),
            end.isoformat(),
        )
        expanded = _expand_recurring_events(recurring_dicts, completed, today, end)
        for item in expanded:
            if item.get("completed"):
                continue
            item["due_date"] = item["occurrence_date"]
            items.append(item)

    items.sort(key=lambda x: x.get("due_date") or x.get("occurrence_date") or "")
    return items


def seed_default_tasks_if_empty(*, user_id: int | None = None) -> None:
    with get_conn() as conn:
        if user_id is None:
            first = conn.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1").fetchone()
            if not first:
                return
            user_id = int(first["id"])
        count = conn.execute(
            "SELECT COUNT(*) AS c FROM tasks WHERE user_id = ?",
            (int(user_id),),
        ).fetchone()["c"]
        if count:
            return

    today = date.today()
    create_task(
        "보험료 납부",
        category="finance",
        recurrence="monthly",
        recur_day=10,
        user_id=user_id,
    )
    create_task(
        "원천세 신고",
        category="tax",
        recurrence="monthly",
        recur_day=10,
        user_id=user_id,
    )
    samples = [
        ("부가세 예정 자료 정리", "tax", (today + timedelta(days=5)).isoformat()),
        ("메타 소재 3종 교체 검토", "ads", today.isoformat()),
    ]
    for title, category, due in samples:
        create_task(title, category=category, due_date=due, user_id=user_id)


def list_expenses(
    year_month: str | None = None, *, user_id: int
) -> list[dict[str, Any]]:
    uid = int(user_id)
    with get_conn() as conn:
        if year_month:
            rows = conn.execute(
                """
                SELECT * FROM expenses
                WHERE user_id = ? AND substr(spent_on, 1, 7) = ?
                ORDER BY spent_on DESC, id DESC
                """,
                (uid, year_month),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM expenses
                WHERE user_id = ?
                ORDER BY spent_on DESC, id DESC LIMIT 200
                """,
                (uid,),
            ).fetchall()
    return [dict(r) for r in rows]


def add_expense(
    amount: float,
    category: str = "misc",
    vendor: str | None = None,
    notes: str | None = None,
    spent_on: str | None = None,
    *,
    user_id: int,
) -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO expenses
                (user_id, spent_on, category, vendor, amount, notes, source, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'manual', ?)
            """,
            (
                int(user_id),
                spent_on or today_iso(),
                category,
                vendor,
                amount,
                notes,
                now_iso(),
            ),
        )
        expense_id = cur.lastrowid
        row = conn.execute(
            "SELECT * FROM expenses WHERE id = ?", (expense_id,)
        ).fetchone()
    return dict(row)


def monthly_expense_summary(
    year_month: str | None = None, *, user_id: int
) -> dict[str, Any]:
    ym = year_month or date.today().strftime("%Y-%m")
    rows = list_expenses(ym, user_id=user_id)
    total = sum(float(r["amount"]) for r in rows)
    by_category: dict[str, float] = {}
    for r in rows:
        by_category[r["category"]] = by_category.get(r["category"], 0) + float(r["amount"])
    return {
        "year_month": ym,
        "total": total,
        "count": len(rows),
        "by_category": by_category,
        "items": rows,
    }


def ensure_recurring_defaults(*, user_id: int) -> None:
    """계정별 고정 월 할 일이 없으면 추가."""
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT title FROM tasks
            WHERE user_id = ? AND recurrence = 'monthly' AND status = 'open'
            """,
            (int(user_id),),
        ).fetchall()
        titles = {r["title"] for r in rows}
    if "보험료 납부" not in titles:
        create_task(
            "보험료 납부",
            category="finance",
            recurrence="monthly",
            recur_day=10,
            user_id=user_id,
        )
    if "원천세 신고" not in titles:
        create_task(
            "원천세 신고",
            category="tax",
            recurrence="monthly",
            recur_day=10,
            user_id=user_id,
        )


def ensure_marketing_schedule_seed(*, user_id: int) -> None:
    """계정별 주간 마케팅 루틴을 한 번만 시드."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS c FROM tasks WHERE user_id = ? AND notes = ?",
            (int(user_id), MARKETING_SEED_NOTE),
        ).fetchone()
        if row and int(row["c"]) > 0:
            return

    from app.services.categories import ensure_user_extra_categories

    # 브랜드 카테고리는 기본 5개와 별도로 이 사용자에게만 생성
    ensure_user_extra_categories(user_id=user_id)

    # 배달의경제 영상은 월·수·금 한 건으로 둔다 (수/금 단독 시드 금지).
    weekly: list[tuple[str, str, list[int]]] = [
        ("배달의경제 · 영상 (60분)", "baedal", [0, 2, 4]),
        ("서로 · 카드뉴스 (20분)", "seoro", [0]),
        ("바다야 · 카드뉴스 (20분)", "badaya", [0]),
        ("캣온아이스 · 영상 (60분)", "catonice", [1]),
        ("벤 · 포스트 (30분)", "ben", [1]),
        ("맵투히어 · 블로그 (45분)", "maptohere", [1]),
        ("바다야 · 영상 (60분)", "badaya", [2]),
        ("서로 · 카드뉴스 (20분)", "seoro", [2]),
        ("캣온아이스 · 영상 (60분)", "catonice", [3]),
        ("벤 · 포스트 (30분)", "ben", [3]),
        ("맵투히어 · 블로그 (45분)", "maptohere", [3]),
        ("서로 · 카드뉴스 (20분)", "seoro", [4]),
        ("바다야 · 카드뉴스 (20분)", "badaya", [4]),
        ("캣온아이스 · 밈/포스트 (30분)", "catonice", [5]),
        ("벤 · 포스트 (30분)", "ben", [5]),
        ("휴식 · 퍼즐게임 등", "rest", [6]),
    ]
    for title, category, weekdays in weekly:
        create_task(
            title,
            category=category,
            recurrence="weekly",
            recur_weekday=weekdays[0],
            recur_weekdays=weekdays,
            notes=MARKETING_SEED_NOTE,
            user_id=user_id,
        )
    create_task(
        "AI영상제작 · 매일 1~2시간 (연습·연구)",
        category="practice",
        recurrence="daily",
        notes=MARKETING_SEED_NOTE,
        user_id=user_id,
    )


def ensure_user_task_defaults(user_id: int) -> None:
    """신규/로그인 사용자: 기본 카테고리만. 개인 마케팅 시드는 자동 삽입하지 않음."""
    from app.services.categories import (
        ensure_default_categories,
        ensure_user_extra_categories,
    )

    ensure_default_categories(user_id=user_id)
    # 예전에 마케팅 시드가 있는 계정만 브랜드 카테고리 유지
    with get_conn() as conn:
        seeded = conn.execute(
            "SELECT 1 FROM tasks WHERE user_id = ? AND notes = ? LIMIT 1",
            (int(user_id), MARKETING_SEED_NOTE),
        ).fetchone()
    if seeded:
        ensure_user_extra_categories(user_id=user_id)
