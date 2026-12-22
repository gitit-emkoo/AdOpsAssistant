"""사업 프로필: 소상공인/바이브코더 온보딩과 대시보드·AI 진단 기준."""

from __future__ import annotations

import json
from typing import Any

from app.db import get_conn, now_iso

# audience
AUDIENCE_SMB = "smb"
AUDIENCE_VIBE = "vibe_coder"
AUDIENCE_UNKNOWN = "unknown"

BUSINESS_TYPES: list[dict[str, str]] = [
    {"id": "restaurant", "label": "음식점·카페", "audience": AUDIENCE_SMB},
    {"id": "beauty", "label": "네일·미용·뷰티", "audience": AUDIENCE_SMB},
    {"id": "clinic", "label": "병원·피부과·치과", "audience": AUDIENCE_SMB},
    {"id": "fashion", "label": "의류·잡화·쇼핑몰", "audience": AUDIENCE_SMB},
    {"id": "local", "label": "학원·레저·지역 가게", "audience": AUDIENCE_SMB},
    {"id": "app", "label": "앱·모바일 서비스", "audience": AUDIENCE_VIBE},
    {"id": "game", "label": "게임", "audience": AUDIENCE_VIBE},
    {"id": "saas", "label": "웹·SaaS·툴", "audience": AUDIENCE_VIBE},
    {"id": "other", "label": "기타 / 잘 모르겠음", "audience": AUDIENCE_UNKNOWN},
]

CHANNELS: list[dict[str, str]] = [
    {"id": "meta", "label": "메타 광고 (페이스북·인스타)"},
    {"id": "google", "label": "구글 광고"},
    {"id": "both", "label": "메타 + 구글 둘 다"},
    {"id": "unsure", "label": "아직 모르겠음 (추천해 주세요)"},
]

GOALS: list[dict[str, Any]] = [
    {
        "id": "awareness",
        "label": "많이 보게 하기",
        "hint": "가게·브랜드를 알리고 싶을 때",
        "metric": "impressions",
    },
    {
        "id": "traffic",
        "label": "많이 클릭·방문하게 하기",
        "hint": "사이트·지도·프로필로 보내고 싶을 때",
        "metric": "clicks",
    },
    {
        "id": "leads",
        "label": "문의·예약 받기",
        "hint": "전화·폼·예약이 목표일 때 (소상공인에 흔함)",
        "metric": "conversions",
        "audiences": [AUDIENCE_SMB, AUDIENCE_UNKNOWN],
    },
    {
        "id": "sales",
        "label": "구매·매출 늘리기",
        "hint": "쇼핑몰·상품 판매가 목표일 때",
        "metric": "roas",
        "audiences": [AUDIENCE_SMB, AUDIENCE_UNKNOWN],
    },
    {
        "id": "installs",
        "label": "앱 설치 늘리기",
        "hint": "앱·게임을 깔게 하고 싶을 때",
        "metric": "installs",
        "audiences": [AUDIENCE_VIBE, AUDIENCE_UNKNOWN],
    },
    {
        "id": "unsure",
        "label": "잘 모르겠음 (추천해 주세요)",
        "hint": "업종에 맞는 목표를 대신 골라 드립니다",
        "metric": None,
    },
]

# plain label, short help, optional jargon
METRIC_COPY: dict[str, dict[str, str]] = {
    "running_status": {
        "label": "지금 돌아가는 광고",
        "help": "오늘 실제로 집행 중인 캠페인이 있는지",
        "jargon": "",
    },
    "spend": {
        "label": "쓴 광고비",
        "help": "선택한 기간에 나간 비용",
        "jargon": "Spend",
    },
    "impressions": {
        "label": "사람들이 본 횟수",
        "help": "광고가 화면에 나타난 횟수",
        "jargon": "노출 · Impressions",
    },
    "clicks": {
        "label": "누른 횟수",
        "help": "광고를 눌러 들어온 횟수",
        "jargon": "클릭 · Clicks",
    },
    "ctr": {
        "label": "보고 누른 비율",
        "help": "본 사람 중 누른 비율",
        "jargon": "CTR",
    },
    "cpc": {
        "label": "클릭 1번당 비용",
        "help": "광고를 한 번 누르게 하는 데 든 돈",
        "jargon": "CPC",
    },
    "conversions": {
        "label": "문의·예약·구매 결과",
        "help": "광고 덕분에 생긴 주요 행동 수",
        "jargon": "전환 · Conversions",
    },
    "cpa": {
        "label": "결과 1건당 비용",
        "help": "문의·예약·구매 하나를 얻는 데 든 돈",
        "jargon": "CPA",
    },
    "cvr": {
        "label": "누른 뒤 결과로 이어진 비율",
        "help": "클릭 대비 전환 비율",
        "jargon": "전환율 · CVR",
    },
    "roas": {
        "label": "광고비 대비 매출",
        "help": "쓴 돈 대비 돌아온 판매 금액 비율",
        "jargon": "ROAS",
    },
    "installs": {
        "label": "앱 설치 수",
        "help": "광고로 앱을 설치한 횟수",
        "jargon": "Installs",
    },
    "cpi": {
        "label": "설치 1건당 비용",
        "help": "설치 하나를 얻는 데 든 돈",
        "jargon": "CPI",
    },
    "install_rate": {
        "label": "누른 뒤 설치로 이어진 비율",
        "help": "클릭 대비 설치 비율",
        "jargon": "설치율",
    },
}

SMB_FOCUS = ["running_status", "conversions", "cpa", "spend", "cvr", "roas"]
VIBE_FOCUS = ["running_status", "installs", "cpi", "spend", "install_rate", "conversions"]


def _audience_for_business(business_type: str) -> str:
    for row in BUSINESS_TYPES:
        if row["id"] == business_type:
            return row["audience"]
    return AUDIENCE_UNKNOWN


def recommend_goal(audience: str, business_type: str) -> str:
    if audience == AUDIENCE_VIBE or business_type in {"app", "game", "saas"}:
        return "installs"
    if business_type in {"fashion"}:
        return "sales"
    if business_type in {"restaurant", "beauty", "clinic", "local"}:
        return "leads"
    return "leads"


def recommend_channels(audience: str) -> list[str]:
    # 둘 다 연동 유도 (크로스 진단이 제품 핵심)
    return ["meta", "google"]


def focus_metrics_for(*, audience: str, goal: str) -> list[str]:
    base = list(VIBE_FOCUS if audience == AUDIENCE_VIBE else SMB_FOCUS)
    # goal에 맞춰 맨 앞쪽 우선순위 조정
    priority = {
        "awareness": ["running_status", "impressions", "spend", "ctr", "clicks", "conversions"],
        "traffic": ["running_status", "clicks", "ctr", "spend", "cpc", "conversions"],
        "leads": ["running_status", "conversions", "cpa", "spend", "cvr", "clicks"],
        "sales": ["running_status", "roas", "conversions", "cpa", "spend", "cvr"],
        "installs": ["running_status", "installs", "cpi", "spend", "install_rate", "clicks"],
    }.get(goal)
    if not priority:
        return base[:6]
    # keep known keys only
    out = [k for k in priority if k in METRIC_COPY]
    for k in base:
        if k not in out:
            out.append(k)
    return out[:6]


def metric_display(key: str) -> dict[str, str]:
    row = METRIC_COPY.get(key) or {
        "label": key,
        "help": "",
        "jargon": "",
    }
    jargon = (row.get("jargon") or "").strip()
    title = row["label"]
    if jargon:
        title = f"{title} ({jargon})"
    return {"key": key, "title": title, "help": row.get("help") or "", "jargon": jargon}


def empty_profile(user_id: int | None = None) -> dict[str, Any]:
    return {
        "user_id": user_id,
        "audience": AUDIENCE_UNKNOWN,
        "business_type": "",
        "channels": [],
        "goal": "",
        "focus_metrics": SMB_FOCUS[:],
        "profile_done": False,
    }


def get_profile(user_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM user_business_profiles WHERE user_id = ?",
            (int(user_id),),
        ).fetchone()
    if not row:
        return empty_profile(user_id)
    channels_raw = row["channels_json"] or "[]"
    focus_raw = row["focus_metrics_json"] or "[]"
    try:
        channels = json.loads(channels_raw)
    except json.JSONDecodeError:
        channels = []
    try:
        focus = json.loads(focus_raw)
    except json.JSONDecodeError:
        focus = SMB_FOCUS[:]
    return {
        "user_id": int(row["user_id"]),
        "audience": row["audience"] or AUDIENCE_UNKNOWN,
        "business_type": row["business_type"] or "",
        "channels": channels if isinstance(channels, list) else [],
        "goal": row["goal"] or "",
        "focus_metrics": focus if isinstance(focus, list) else SMB_FOCUS[:],
        "profile_done": bool(row["profile_done"]),
        "updated_at": row["updated_at"],
    }


def is_profile_done(user_id: int) -> bool:
    return bool(get_profile(user_id).get("profile_done"))


def save_profile(
    user_id: int,
    *,
    business_type: str,
    channels: list[str] | str,
    goal: str,
    use_recommendations: bool = False,
) -> dict[str, Any]:
    biz = (business_type or "other").strip() or "other"
    if not any(b["id"] == biz for b in BUSINESS_TYPES):
        biz = "other"
    audience = _audience_for_business(biz)

    if isinstance(channels, str):
        ch_raw = channels.strip()
        if ch_raw == "both":
            ch_list = ["meta", "google"]
        elif ch_raw == "unsure" or use_recommendations:
            ch_list = recommend_channels(audience)
        elif ch_raw in {"meta", "google"}:
            ch_list = [ch_raw]
        else:
            ch_list = recommend_channels(audience)
    else:
        ch_list = [c for c in channels if c in {"meta", "google"}]
        if not ch_list:
            ch_list = recommend_channels(audience)

    goal_id = (goal or "unsure").strip() or "unsure"
    if goal_id == "unsure" or use_recommendations:
        goal_id = recommend_goal(audience, biz)
    if not any(g["id"] == goal_id for g in GOALS):
        goal_id = recommend_goal(audience, biz)

    focus = focus_metrics_for(audience=audience, goal=goal_id)
    stamp = now_iso()
    with get_conn() as conn:
        existing = conn.execute(
            "SELECT user_id FROM user_business_profiles WHERE user_id = ?",
            (int(user_id),),
        ).fetchone()
        payload = (
            audience,
            biz,
            json.dumps(ch_list, ensure_ascii=False),
            goal_id,
            json.dumps(focus, ensure_ascii=False),
            1,
            stamp,
            int(user_id),
        )
        if existing:
            conn.execute(
                """
                UPDATE user_business_profiles
                SET audience = ?, business_type = ?, channels_json = ?, goal = ?,
                    focus_metrics_json = ?, profile_done = ?, updated_at = ?
                WHERE user_id = ?
                """,
                payload,
            )
        else:
            conn.execute(
                """
                INSERT INTO user_business_profiles (
                    user_id, audience, business_type, channels_json, goal,
                    focus_metrics_json, profile_done, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (int(user_id),) + payload[:-1],
            )
    return get_profile(user_id)


def profile_options_for_template(profile: dict[str, Any] | None = None) -> dict[str, Any]:
    profile = profile or empty_profile()
    audience = profile.get("audience") or AUDIENCE_UNKNOWN
    goals = []
    for g in GOALS:
        allowed = g.get("audiences")
        if allowed and audience not in allowed and audience != AUDIENCE_UNKNOWN:
            # still show unsure always; skip mismatched specialty goals lightly
            if g["id"] != "unsure":
                continue
        goals.append(g)
    # if filtered too hard, fall back to all
    if len(goals) < 3:
        goals = GOALS
    return {
        "business_types": BUSINESS_TYPES,
        "channels": CHANNELS,
        "goals": goals,
        "profile": profile,
        "recommended_goal": recommend_goal(audience or AUDIENCE_UNKNOWN, profile.get("business_type") or "other"),
        "recommended_channels": recommend_channels(audience or AUDIENCE_UNKNOWN),
    }


def dashboard_metric_cards(profile: dict[str, Any], kpi: dict[str, Any], *, running_count: int) -> list[dict[str, Any]]:
    """Build plain-language KPI cards from profile focus + available numbers."""
    focus = profile.get("focus_metrics") or SMB_FOCUS
    spend = float(kpi.get("spend") or 0)
    clicks = int(kpi.get("clicks") or 0)
    installs = float(kpi.get("installs") or 0)
    conversions = float(kpi.get("conversions") or 0)
    conversion_value = float(kpi.get("conversion_value") or 0)
    impressions = int(kpi.get("impressions") or 0)
    cpi = kpi.get("cpi")
    cpa = (spend / conversions) if conversions else None
    cvr = (conversions / clicks) if clicks else None
    ctr = (clicks / impressions) if impressions else None
    roas = (conversion_value / spend) if spend else None
    install_rate = (installs / clicks * 100) if clicks else None

    values: dict[str, Any] = {
        "running_status": f"{running_count}개 실행 중" if running_count else "실행 중 없음",
        "spend": f"{spend:,.0f}원",
        "impressions": f"{impressions:,}",
        "clicks": f"{clicks:,}",
        "ctr": f"{ctr * 100:.1f}%" if ctr is not None else "—",
        "conversions": f"{conversions:,.0f}",
        "cpa": f"{cpa:,.0f}원" if cpa is not None else "—",
        "cvr": f"{cvr * 100:.1f}%" if cvr is not None else "—",
        "roas": f"{roas:.2f}배" if roas is not None else "—",
        "installs": f"{installs:,.0f}",
        "cpi": f"{cpi:,.0f}원" if cpi is not None else "—",
        "install_rate": f"{install_rate:.1f}%" if install_rate is not None else "—",
    }
    cards = []
    for key in focus:
        meta = metric_display(key)
        cards.append(
            {
                **meta,
                "value": values.get(key, "—"),
                "warn": key == "running_status" and running_count == 0,
            }
        )
    return cards


_ACTIVE_COLUMN_KEYS = (
    "spend",
    "impressions",
    "clicks",
    "ctr",
    "cpc",
    "conversions",
    "cpa",
    "cvr",
    "roas",
    "installs",
    "install_rate",
    "cpi",
)


def active_ads_columns(profile: dict[str, Any] | None) -> list[dict[str, str]]:
    """지금 돌아가는 광고 표의 지표 열. CPC는 항상 넣고, 앱 사업은 설치·CPI도 보여 준다."""
    profile = profile or {}
    focus = list(profile.get("focus_metrics") or SMB_FOCUS)
    keys: list[str] = []
    for key in focus:
        if key in _ACTIVE_COLUMN_KEYS and key not in keys:
            keys.append(key)
    if "spend" not in keys:
        keys.insert(0, "spend")
    if len(keys) < 3:
        for fallback in ("clicks", "conversions", "cpa", "installs", "cpi"):
            if fallback not in keys:
                keys.append(fallback)
            if len(keys) >= 4:
                break
    if "cpc" not in keys:
        if "spend" in keys:
            keys.insert(keys.index("spend") + 1, "cpc")
        else:
            keys.append("cpc")
    biz = str(profile.get("business_type") or "")
    audience = str(profile.get("audience") or "")
    goal = str(profile.get("goal") or "")
    if biz in {"app", "game", "saas"} or audience == AUDIENCE_VIBE or goal == "installs":
        for extra in ("installs", "cpi"):
            if extra not in keys:
                keys.append(extra)
    return [metric_display(k) for k in keys[:9]]


def enrich_active_ad_metrics(item: dict[str, Any]) -> dict[str, Any]:
    """캠페인 행에 CTR/CPA 등 파생 지표를 채웁니다."""
    spend = float(item.get("spend") or 0)
    clicks = int(item.get("clicks") or 0)
    impressions = int(item.get("impressions") or 0)
    conversions = float(item.get("conversions") or 0)
    installs = float(item.get("installs") or 0)
    conversion_value = float(item.get("conversion_value") or 0)
    item["spend"] = round(spend, 2)
    item["impressions"] = impressions
    item["clicks"] = clicks
    item["conversions"] = round(conversions, 2)
    item["installs"] = round(installs, 2)
    item["conversion_value"] = round(conversion_value, 2)
    item["ctr"] = round((clicks / impressions * 100) if impressions else 0.0, 2)
    item["cpc"] = round((spend / clicks) if clicks else 0.0, 2)
    item["cpa"] = round((spend / conversions) if conversions else 0.0, 2)
    item["cvr"] = round((conversions / clicks * 100) if clicks else 0.0, 2)
    item["roas"] = round((conversion_value / spend) if spend and conversion_value else 0.0, 2)
    item["install_rate"] = round((installs / clicks * 100) if clicks else 0.0, 2)
    item["cpi"] = round((spend / installs) if installs else 0.0, 2)
    return item


def format_active_ad_metric(item: dict[str, Any], key: str) -> str:
    """표 셀 표시용 문자열."""
    if key == "spend":
        return f"{float(item.get('spend') or 0):,.0f}"
    if key == "impressions":
        return f"{int(item.get('impressions') or 0):,}"
    if key == "clicks":
        return f"{int(item.get('clicks') or 0):,}"
    if key == "conversions":
        value = float(item.get("conversions") or 0)
        return f"{value:,.0f}" if value else "—"
    if key == "installs":
        value = float(item.get("installs") or 0)
        return f"{value:,.0f}" if value else "—"
    if key in {"ctr", "cvr", "install_rate"}:
        value = float(item.get(key) or 0)
        return f"{value:.1f}%" if value else "—"
    if key in {"cpa", "cpi", "cpc"}:
        value = float(item.get(key) or 0)
        if key == "cpc" and not value:
            clicks = int(item.get("clicks") or 0)
            spend = float(item.get("spend") or 0)
            value = (spend / clicks) if clicks else 0.0
        return f"{value:,.0f}" if value else "—"
    if key == "roas":
        value = float(item.get("roas") or 0)
        return f"{value:.2f}" if value else "—"
    return "—"


def channel_choice_from_list(channels: list[str] | None) -> str:
    ch = set(channels or [])
    if ch >= {"meta", "google"}:
        return "both"
    if ch == {"meta"}:
        return "meta"
    if ch == {"google"}:
        return "google"
    return "unsure"


def audience_label(audience: str) -> str:
    return {
        AUDIENCE_SMB: "소상공인·로컬 비즈",
        AUDIENCE_VIBE: "앱·게임·바이브코더",
        AUDIENCE_UNKNOWN: "일반",
    }.get(audience, "일반")


def goal_label(goal_id: str) -> str:
    for g in GOALS:
        if g["id"] == goal_id:
            return g["label"]
    return goal_id or "미설정"


def business_label(business_type: str) -> str:
    for b in BUSINESS_TYPES:
        if b["id"] == business_type:
            return b["label"]
    return business_type or "미설정"


def ai_profile_instruction(profile: dict[str, Any]) -> str:
    """LLM system-ish instruction appended to chat context."""
    if not profile.get("profile_done"):
        return (
            "사용자 사업 프로필이 아직 없습니다. "
            "숫자는 쉽게 설명하고, Meta와 Google을 비교할 수 있으면 예산·성과를 비교해 짧게 진단하세요."
        )
    audience = audience_label(str(profile.get("audience") or ""))
    biz = business_label(str(profile.get("business_type") or ""))
    goal = goal_label(str(profile.get("goal") or ""))
    focus = profile.get("focus_metrics") or []
    focus_titles = [metric_display(k)["title"] for k in focus]
    return (
        f"사용자는 '{audience}' 유형이며 사업은 '{biz}'입니다. 광고 목표는 '{goal}'입니다. "
        f"특히 중요하게 보는 지표: {', '.join(focus_titles)}. "
        "마케터 용어는 쉬운 말 뒤에 괄호로 병기하세요. 예: 보고 누른 비율 (CTR). "
        "Meta와 Google 데이터가 함께 있으면 반드시 크로스 진단을 하세요: "
        "어느 매체가 목표 대비 더 싼지/성과가 좋은지, 예산을 어디에 더 둘지, "
        "목표가 노출·클릭·문의·설치 중 무엇인지에 맞춰 어떤 캠페인이 잘 나가는지. "
        "지금 실행 중(ON)인 캠페인 생존 여부도 짧게 언급하세요. "
        "없는 수치는 추측하지 마세요."
    )
