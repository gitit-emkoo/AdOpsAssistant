from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from app.collectors import (
    collect_all_metrics,
    collect_metrics_range,
    enrich_metrics_rows,
    get_metrics_between,
    get_recent_metrics,
)
from app.db import get_conn, now_iso
from app.services.active_ads import get_active_ads, get_campaign_adsets
from app.services.llm import generate_answer, strip_markdown
from app.services.period import parse_metric_period
from app.services.tasks import (
    calendar_month,
    create_task,
    due_soon_tasks,
    list_tasks,
    monthly_expense_summary,
)


def _save_message(role: str, content: str, *, user_id: int) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO chat_messages (user_id, role, content, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (int(user_id), role, content, now_iso()),
        )


def recent_chat(limit: int = 20, *, user_id: int) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT role, content, created_at
            FROM chat_messages
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (int(user_id), limit),
        ).fetchall()
    items: list[dict[str, Any]] = []
    for row in reversed(rows):
        item = dict(row)
        if item.get("role") == "assistant":
            item["content"] = strip_markdown(item.get("content") or "")
        items.append(item)
    return items


def _hint_from_collect_notes(notes: list[str]) -> list[str]:
    hints: list[str] = []
    for note in notes:
        if "Session has expired" in note or "access token" in note.lower():
            hints.append("Meta 토큰이 만료됐습니다. 웹의 토큰 안내에서 장기 토큰으로 갱신하세요.")
        elif "google" in note.lower():
            hints.append(f"Google 수집 참고: {note[:180]}")
        else:
            hints.append(f"수집 참고: {note[:180]}")
    return list(dict.fromkeys(hints))


def _is_metrics_question(question: str) -> bool:
    keys = (
        "광고", "성과", "ROAS", "roas", "CPI", "cpi", "클릭", "설치",
        "지출", "비용", "캠페인", "광고세트", "광고 세트", "세트",
        "구글", "메타", "Meta", "Google",
        "이번주", "지난주", "이번달", "지난달", "최근",
    )
    return any(k in question for k in keys)


def _wants_adset_detail(question: str) -> bool:
    keys = ("광고세트", "광고 세트", "세트별", "ad set", "adset", "광고그룹", "광고 그룹")
    return any(k.lower() in question.lower() for k in keys)


def _is_tasks_question(question: str) -> bool:
    keys = (
        "할 일", "할일", "일정", "캘린더", "스케줄", "투두", "todo",
        "오늘 뭐", "마감", "리마인드", "해야",
    )
    return any(k.lower() in question.lower() for k in keys)


def _parse_create_task(question: str) -> dict[str, Any] | None:
    """자연어에서 할 일 추가 의도를 추출. 예: '내일 카드뉴스 검수 할 일 추가'."""
    text = (question or "").strip()
    if not text:
        return None
    create_hint = any(
        k in text
        for k in ("추가", "등록", "넣어", "남겨", "만들어", "생성")
    )
    task_hint = any(k in text for k in ("할 일", "할일", "일정", "투두", "todo"))
    if not (create_hint and task_hint) and not re.search(
        r"(할\s*일|일정).{0,12}(추가|등록|넣어)", text
    ):
        # 짧은 명령: "할일추가 보험료 확인"
        if not re.match(r"^\s*(할\s*일|할일|일정)\s*(추가|등록)", text):
            return None

    today = date.today()
    due: str | None = None
    title = text
    if "내일" in text:
        due = (today + timedelta(days=1)).isoformat()
        title = title.replace("내일", " ")
    elif "모레" in text:
        due = (today + timedelta(days=2)).isoformat()
        title = title.replace("모레", " ")
    elif "오늘" in text:
        due = today.isoformat()
        title = title.replace("오늘", " ")

    m = re.search(r"(\d{4}-\d{2}-\d{2})", text)
    if m:
        due = m.group(1)
        title = title.replace(due, " ")

    title = re.sub(
        r"(할\s*일|할일|일정|투두|todo|추가|등록|해줘|해주세요|좀|부탁|캘린더에|넣어줘|남겨줘|만들어줘)",
        " ",
        title,
        flags=re.IGNORECASE,
    )
    title = re.sub(r"\s+", " ", title).strip(" \t-:.，。")
    if len(title) < 2:
        return None
    return {
        "title": title[:120],
        "due_date": due or today.isoformat(),
        "category": "schedule",
    }


def _task_context(user_id: int | None) -> dict[str, Any]:
    if user_id is None:
        return {
            "open_tasks": [],
            "due_soon": [],
            "today_tasks": [],
            "today": date.today().isoformat(),
        }
    today = date.today()
    cal = calendar_month(today.year, today.month, user_id=int(user_id))
    today_s = today.isoformat()
    today_tasks = [
        {
            "id": e.get("id"),
            "title": e.get("title"),
            "category": e.get("category"),
            "recurrence": e.get("recurrence"),
            "completed": bool(e.get("completed")),
            "occurrence_date": e.get("occurrence_date"),
        }
        for e in (cal.get("events") or [])
        if e.get("occurrence_date") == today_s
    ]
    open_tasks = [
        {
            "id": t.get("id"),
            "title": t.get("title"),
            "category": t.get("category"),
            "due_date": t.get("due_date"),
            "recurrence": t.get("recurrence"),
            "recur_weekdays": t.get("recur_weekdays") or t.get("recur_weekday"),
            "active_from": t.get("active_from"),
            "active_until": t.get("active_until"),
        }
        for t in list_tasks("open", user_id=int(user_id))[:40]
    ]
    due_soon = [
        {
            "title": t.get("title"),
            "category": t.get("category"),
            "due_date": t.get("due_date") or t.get("occurrence_date"),
        }
        for t in due_soon_tasks(7, user_id=int(user_id))[:20]
    ]
    return {
        "today": today_s,
        "today_tasks": today_tasks,
        "open_tasks": open_tasks,
        "due_soon": due_soon,
    }


def ask(
    question: str,
    refresh_metrics: bool = False,
    user_id: int | None = None,
) -> dict[str, Any]:
    collect_notes: list[str] = []

    # 할 일 추가 명령은 LLM 전에 바로 처리
    if user_id is not None:
        created = _parse_create_task(question)
        if created:
            try:
                item = create_task(
                    title=created["title"],
                    category=created.get("category") or "schedule",
                    due_date=created.get("due_date"),
                    recurrence="none",
                    user_id=int(user_id),
                )
                answer = (
                    f"할 일을 추가했습니다.\n"
                    f"- {item.get('title')}\n"
                    f"- 날짜: {item.get('due_date') or '없음'}\n"
                    f"- 분류: {item.get('category') or 'schedule'}"
                )
                _save_message("user", question, user_id=int(user_id))
                _save_message("assistant", answer, user_id=int(user_id))
                return {
                    "question": question,
                    "answer": answer,
                    "period": None,
                    "created_task": item,
                    "context_preview": {"tasks": [item]},
                }
            except ValueError as exc:
                collect_notes.append(str(exc))

    period = parse_metric_period(question)
    start = date.fromisoformat(period["start"])
    end = date.fromisoformat(period["end"])
    wants_metrics = refresh_metrics or _is_metrics_question(question)
    wants_tasks = _is_tasks_question(question)

    if wants_metrics:
        try:
            collected = collect_metrics_range(
                start,
                end,
                fill_missing_only=not refresh_metrics,
                user_id=user_id,
            )
            collect_notes.extend(collected.errors)
        except Exception as exc:  # noqa: BLE001
            collect_notes.append(str(exc))

    metrics = enrich_metrics_rows(
        get_metrics_between(
            period["start"], period["end"], user_id=user_id
        )
    )
    if wants_metrics and not metrics:
        # 폴백: 최근 저장분
        try:
            collected = collect_all_metrics(user_id=user_id)
            collect_notes.extend(getattr(collected, "errors", []) or [])
        except Exception as exc:  # noqa: BLE001
            collect_notes.append(str(exc))
        metrics = enrich_metrics_rows(
            get_recent_metrics(7, user_id=user_id)
        )

    active = get_active_ads(user_id=user_id)
    active_campaigns = [
        {
            "platform": c.get("platform"),
            "account": c.get("account_name") or c.get("account_id"),
            "campaign_id": c.get("campaign_id"),
            "name": c.get("name"),
            "period": f"{c.get('start_date') or '?'} ~ {c.get('end_date') or '진행중'}",
            "spend": c.get("spend"),
            "impressions": c.get("impressions"),
            "clicks": c.get("clicks"),
            "conversions": c.get("conversions"),
            "cpa": c.get("cpa"),
            "ctr": c.get("ctr"),
            "roas": c.get("roas"),
            "installs": c.get("installs"),
            "install_rate": c.get("install_rate"),
            "cpi": c.get("cpi"),
            "metric_date": c.get("metric_date") or active.get("metric_date"),
        }
        for c in (active.get("items") or [])[:12]
    ]

    adsets_by_campaign: list[dict[str, Any]] = []
    if wants_metrics and _wants_adset_detail(question):
        for camp in (active.get("items") or [])[:5]:
            detail = get_campaign_adsets(
                platform=str(camp.get("platform") or ""),
                campaign_id=str(camp.get("campaign_id") or ""),
                account_id=str(camp.get("account_id") or "") or None,
                metric_date=str(active.get("metric_date") or "") or None,
                user_id=user_id,
            )
            if detail.get("ok"):
                adsets_by_campaign.append(
                    {
                        "campaign": camp.get("name"),
                        "platform": camp.get("platform"),
                        "adsets": [
                            {
                                "name": a.get("name"),
                                "spend": a.get("spend"),
                                "clicks": a.get("clicks"),
                                "installs": a.get("installs"),
                                "install_rate": a.get("install_rate"),
                                "cpi": a.get("cpi"),
                            }
                            for a in (detail.get("items") or [])[:10]
                        ],
                    }
                )

    task_ctx = _task_context(user_id)
    profile = None
    if user_id is not None:
        from app.services.business_profile import ai_profile_instruction, get_profile

        profile = get_profile(int(user_id))
    instruction_parts = [
        f"사용자가 물은 광고 기간은 '{period['label']}' ({period['start']} ~ {period['end']}) 입니다.",
        "광고 질문이면 metrics / active_campaigns / adsets_by_campaign / platform_totals 을 사용하세요.",
        "platform_totals에 Meta·Google·X·TikTok이 함께 있으면 매체 비교와 예산 배분 제안을 꼭 하세요.",
        "할 일·일정·캘린더 질문이면 today_tasks / open_tasks / due_soon 을 우선 사용하세요.",
        "없는 수치·없는 일정은 추측하지 마세요.",
        "답변은 쉬운 한국어로, 요약 → 진단 → 다음 액션 순. 전문 용어는 괄호 병기. 예: 결과 1건당 비용 (CPA).",
    ]
    if profile:
        instruction_parts.insert(0, ai_profile_instruction(profile))
    if wants_tasks and not wants_metrics:
        instruction_parts.insert(
            0,
            "이번 질문은 할 일/일정 중심입니다. 광고 수치는 묻지 않으면 생략하세요.",
        )

    platform_totals: dict[str, dict[str, float]] = {}
    for row in metrics:
        plat = str(row.get("platform") or "unknown")
        bucket = platform_totals.setdefault(
            plat, {"spend": 0.0, "clicks": 0.0, "installs": 0.0, "conversions": 0.0, "conversion_value": 0.0}
        )
        bucket["spend"] += float(row.get("spend") or 0)
        bucket["clicks"] += float(row.get("clicks") or 0)
        bucket["installs"] += float(row.get("installs") or 0)
        bucket["conversions"] += float(row.get("conversions") or 0)
        bucket["conversion_value"] += float(row.get("conversion_value") or 0)

    context = {
        "period": period,
        "business_profile": {
            "audience": (profile or {}).get("audience"),
            "business_type": (profile or {}).get("business_type"),
            "goal": (profile or {}).get("goal"),
            "focus_metrics": (profile or {}).get("focus_metrics"),
            "channels": (profile or {}).get("channels"),
        }
        if profile
        else None,
        "metrics": metrics if wants_metrics or not wants_tasks else [],
        "platform_totals": platform_totals if wants_metrics or not wants_tasks else {},
        "active_campaigns": active_campaigns if wants_metrics or not wants_tasks else [],
        "running_campaign_count": len(active_campaigns),
        "adsets_by_campaign": adsets_by_campaign,
        "tasks": task_ctx["open_tasks"],
        "today_tasks": task_ctx["today_tasks"],
        "due_soon": task_ctx["due_soon"],
        "today": task_ctx["today"],
        "expenses_month": {
            k: v
            for k, v in monthly_expense_summary(
                user_id=int(user_id) if user_id is not None else 0
            ).items()
            if k != "items"
        },
        "instruction": " ".join(instruction_parts),
    }
    answer = generate_answer(question, context)
    hints = _hint_from_collect_notes(collect_notes)
    if hints:
        answer = answer + "\n\n" + "\n".join(hints)
    if user_id is None:
        raise ValueError("채팅 저장에는 user_id가 필요합니다.")
    _save_message("user", question, user_id=int(user_id))
    _save_message("assistant", answer, user_id=int(user_id))
    return {
        "question": question,
        "answer": answer,
        "period": period,
        "context_preview": {
            "period": period,
            "metrics_count": len(metrics),
            "tasks": context["tasks"][:5],
            "today_tasks": task_ctx["today_tasks"][:5],
        },
    }
