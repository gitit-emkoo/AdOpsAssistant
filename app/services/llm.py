from __future__ import annotations

import re
from typing import Any

import httpx

from app.config import Settings, get_settings


SYSTEM_PROMPT = """당신은 소규모 광고주를 위한 AdPulse AI 비서입니다.
Meta·Google 광고 현황을 진단하고, 다음에 뭘 할지 짧게 지시합니다. 할 일(캘린더) 질문도 돕습니다.

근거 규칙:
- 주어진 숫자/일정만 사용하세요. 없는 수치·일정은 추측하지 마세요.
- period가 있으면 광고 답변에 기간을 먼저 밝히고 그 metrics만 쓰세요.
- 할 일 질문이면 today_tasks / due_soon / open_tasks를 우선 사용하세요.
- instruction·business_profile이 있으면 목표·중요 지표에 맞춰 진단하세요.

진단 규칙(광고 질문):
- Meta와 Google 데이터가 함께 있으면 반드시 크로스 진단: 어느 매체가 목표 대비 더 싼지/성과가 좋은지, 예산을 어디에 더 둘지.
- 목표가 문의·예약·구매면 전환(conversions)·결과 1건당 비용(CPA)·ROAS를 우선하세요.
- 목표가 앱 설치면 설치·설치율·CPI를 우선하세요. 클릭과 설치를 섞지 마세요.
- 지금 돌아가는 광고(active_campaigns / running_campaign_count) 생존 여부를 짧게 언급하세요.
- 답변 구조: 요약 → 진단(이상·비교) → 다음 액션 1~3개. 실행 가능한 문장으로.

표기:
- 금액은 원, 비율은 %. 쉬운 말 뒤에 용어를 괄호로 병기. 예: 보고 누른 비율 (CTR).

절대 규칙(위반 금지):
- 마크다운 금지. **, *, __, #, `, ---, HTML 태그 금지.
- 제목도 별표로 감싸지 말고 그냥 '요약:' 처럼 평문으로 쓰세요.
- 목록은 '-' 또는 숫자만 사용하세요.
- 강조가 필요하면 문장으로만 말하세요.
"""


def strip_markdown(text: str) -> str:
    """메일/채팅용으로 마크다운 장식을 제거합니다."""
    cleaned = text or ""
    cleaned = cleaned.replace("\r\n", "\n")
    # fenced code / inline code
    cleaned = re.sub(r"```[\w-]*\n?", "", cleaned)
    cleaned = re.sub(r"`([^`]*)`", r"\1", cleaned)
    # bold/italic (여러 번 적용해 중첩·잔여 제거)
    for _ in range(3):
        cleaned = re.sub(r"\*\*\*([^*]+)\*\*\*", r"\1", cleaned)
        cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", cleaned)
        cleaned = re.sub(r"__([^_]+)__", r"\1", cleaned)
        cleaned = re.sub(r"(?<!\w)\*([^*\n]+)\*(?!\w)", r"\1", cleaned)
        cleaned = re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"\1", cleaned)
    # 짝 안 맞는 별표/밑줄 잔여물
    cleaned = cleaned.replace("***", "").replace("**", "")
    cleaned = re.sub(r"(?<!\w)_(?!\w)", "", cleaned)
    # 별표 bullet → 대시
    cleaned = re.sub(r"^(\s*)\*\s+", r"\1- ", cleaned, flags=re.MULTILINE)
    # 줄 단위 장식
    cleaned = re.sub(r"^#{1,6}\s*", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"^\s*>\s?", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"[ \t]*={3,}[ \t]*", "", cleaned)
    cleaned = re.sub(r"[ \t]*-{3,}[ \t]*", "", cleaned)
    # 남은 단독 *
    cleaned = re.sub(r"(?<![\w-])\*(?![\w-])", "", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()

# 일부 최신 모델은 일시 과부하(503)가 잦아서 폴백 체인을 둡니다.
MODEL_FALLBACKS = (
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite",
    "gemini-3.8-flash",
)


def _rule_based_answer(question: str, context: dict[str, Any]) -> str:
    metrics = context.get("metrics") or []
    tasks = context.get("tasks") or []
    lines = ["[데모/오프라인 응답]", ""]

    if metrics:
        lines.append("최근 광고 성과:")
        for m in metrics[:4]:
            spend = m.get("spend", 0)
            clicks = m.get("clicks", 0)
            roas = 0.0
            if spend:
                roas = float(m.get("conversion_value", 0) or 0) / float(spend)
            installs = float(m.get("installs") or 0)
            cpi = (spend / installs) if installs else 0.0
            lines.append(
                f"- {m.get('platform')} {m.get('metric_date')}: "
                f"지출 {spend:,.0f}원 / 클릭 {clicks} / 설치 {installs:,.0f} "
                f"/ CPI {cpi:,.0f}원 / ROAS {roas:.2f}"
            )
        lines.append("")

    open_tasks = [t for t in tasks if t.get("status") == "open"]
    if open_tasks:
        lines.append("열린 할 일:")
        for t in open_tasks[:5]:
            due = t.get("due_date") or "기한 없음"
            lines.append(f"- [{t.get('category')}] {t.get('title')} (기한: {due})")
        lines.append("")

    lines.append(f"질문: {question}")
    lines.append("Gemini API 키를 연결하면 더 자연스러운 분석을 제공합니다.")
    return "\n".join(lines)


def _candidate_models(settings: Settings) -> list[str]:
    models = [settings.gemini_model, *MODEL_FALLBACKS]
    seen: set[str] = set()
    ordered: list[str] = []
    for model in models:
        if model and model not in seen:
            seen.add(model)
            ordered.append(model)
    return ordered


def _call_gemini(question: str, context: dict[str, Any], settings: Settings) -> str:
    prompt = (
        f"{SYSTEM_PROMPT}\n\n"
        f"컨텍스트(JSON):\n{context}\n\n"
        f"사용자 질문: {question}\n\n"
        "위 데이터만 사용해서 답하세요.\n"
        "다시 한번: 별표(**)나 마크다운 없이 평문만 출력하세요."
    )
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}],
            }
        ]
    }
    errors: list[str] = []

    with httpx.Client(timeout=httpx.Timeout(45.0, connect=10.0)) as client:
        for model in _candidate_models(settings):
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model}:generateContent"
            )
            try:
                resp = client.post(
                    url,
                    params={"key": settings.gemini_api_key},
                    json=payload,
                )
                data = resp.json()
                if resp.status_code >= 400:
                    message = data.get("error", {}).get("message", resp.text[:200])
                    errors.append(f"{model}: {message}")
                    continue
                text = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text")
                )
                if text and text.strip():
                    return strip_markdown(text)
                errors.append(f"{model}: empty response")
            except Exception as exc:  # noqa: BLE001
                errors.append(f"{model}: {exc}")

    raise RuntimeError(" / ".join(errors) or "Gemini 호출 실패")


def generate_answer(
    question: str,
    context: dict[str, Any],
    settings: Settings | None = None,
) -> str:
    settings = settings or get_settings()
    if not settings.llm_configured:
        return _rule_based_answer(question, context)

    try:
        return strip_markdown(_call_gemini(question, context, settings))
    except Exception as exc:  # noqa: BLE001 — fallback for free-tier/network issues
        return (
            _rule_based_answer(question, context)
            + f"\n\n(LLM 호출 실패: {exc})"
        )


def generate_daily_insights(context: dict[str, Any], settings: Settings | None = None) -> str:
    question = (
        "어제 광고 성과를 아주 짧게 정리해줘. "
        "형식은 아래처럼 평범한 텍스트만 써.\n"
        "요약:\n"
        "- ...\n"
        "이상 징후:\n"
        "- ...\n"
        "오늘 할 일:\n"
        "1. ...\n"
        "2. ...\n"
        "3. ...\n"
        "납부/세무 일정이 있으면 마지막에 한두 줄로만 리마인드해줘. "
        "별표나 제목 장식은 쓰지 마."
    )
    return generate_answer(question, context, settings)


def generate_monthly_insights(context: dict[str, Any], settings: Settings | None = None) -> str:
    label = context.get("year_month") or "해당 월"
    question = (
        f"{label} 월간 광고 성과를 짧게 정리해줘. "
        "형식은 아래처럼 평범한 텍스트만 써.\n"
        "월간 요약:\n"
        "- ...\n"
        "광고(캠페인)별 포인트:\n"
        "- ...\n"
        "개선 제안:\n"
        "1. ...\n"
        "2. ...\n"
        "3. ...\n"
        "가능하면 광고 이름을 언급하고, 숫자(지출·클릭·설치·CPI)는 한두 개만 짚어. "
        "별표나 제목 장식은 쓰지 마."
    )
    return generate_answer(question, context, settings)
