"""월간 리포트 Excel / PDF 내보내기."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any, Iterable

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

from app.config import ROOT_DIR

_PLATFORM = {
    "google_ads": "Google",
    "meta": "Meta",
    "facebook": "Meta",
    "x_ads": "X",
    "x": "X",
    "twitter": "X",
    "tiktok_ads": "TikTok",
    "tiktok": "TikTok",
}

SECTION_KEYS = ("summary", "insights", "platforms", "campaigns", "days")
SECTION_LABELS = {
    "summary": "요약 KPI",
    "insights": "AI 요약",
    "platforms": "채널별",
    "campaigns": "광고별",
    "days": "일별 추이",
}


def _platform_label(platform: str) -> str:
    return _PLATFORM.get((platform or "").lower(), platform or "-")


def parse_sections(raw: str | None | Iterable[str]) -> set[str]:
    """쿼리/폼에서 섹션 집합 파싱. 비어 있으면 전체."""
    if raw is None:
        return set(SECTION_KEYS)
    if isinstance(raw, str):
        parts = [p.strip() for p in raw.replace(";", ",").split(",") if p.strip()]
    else:
        parts = [str(p).strip() for p in raw if str(p).strip()]
    chosen = {p for p in parts if p in SECTION_KEYS}
    return chosen or set(SECTION_KEYS)


def _find_korean_font() -> Path | None:
    candidates = [
        ROOT_DIR / "app" / "static" / "fonts" / "NotoSansKR-Regular.ttf",
        ROOT_DIR / "app" / "static" / "fonts" / "NanumGothic.ttf",
        Path("/usr/share/fonts/truetype/nanum/NanumGothic.ttf"),
        Path("/usr/share/fonts/truetype/nanum/NanumBarunGothic.ttf"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
        Path("C:/Windows/Fonts/malgun.ttf"),
        Path("C:/Windows/Fonts/malgunsl.ttf"),
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def _safe_pdf_text(text: str) -> str:
    """fpdf2 글리프 누락·제어문자로 깨지지 않게 정리."""
    if not text:
        return ""
    cleaned = str(text).replace("\r\n", "\n").replace("\r", "\n")
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", cleaned)
    # 일부 이모지/특수기호는 나눔에도 없을 수 있어 대체
    return cleaned.encode("utf-8", "ignore").decode("utf-8")


def build_report_xlsx(
    report: dict[str, Any],
    *,
    sections: set[str] | None = None,
) -> bytes:
    chosen = sections or set(SECTION_KEYS)
    wb = Workbook()
    totals = report.get("totals") or {}
    first = True

    def _sheet(title: str):
        nonlocal first
        if first:
            ws = wb.active
            ws.title = title
            first = False
            return ws
        return wb.create_sheet(title)

    if "summary" in chosen or "insights" in chosen:
        ws = _sheet("요약")
        ws.append(["월간 리포트", report.get("label") or ""])
        ws.append(["기간", f"{report.get('start_date')} ~ {report.get('end_date')}"])
        ws.append(["데이터 일수", report.get("day_count") or 0])
        ws.append([])
        if "summary" in chosen:
            ws.append(["총 지출", float(totals.get("spend") or 0)])
            ws.append(["클릭", int(totals.get("clicks") or 0)])
            ws.append(["설치", float(totals.get("installs") or 0)])
            ws.append(["전환", float(totals.get("conversions") or 0)])
            cpi = totals.get("cpi")
            ws.append(["CPI", float(cpi) if cpi is not None else ""])
            ws.append([])
        if "insights" in chosen:
            ws.append(["AI 요약"])
            ws.append([str(report.get("insights") or "")])
        ws["A1"].font = Font(bold=True, size=14)
        ws.column_dimensions["A"].width = 16
        ws.column_dimensions["B"].width = 48

    if "platforms" in chosen:
        ws_p = _sheet("채널별")
        ws_p.append(["채널", "지출", "클릭", "설치", "설치율(%)", "CPI"])
        for row in report.get("platforms") or []:
            ws_p.append(
                [
                    _platform_label(str(row.get("platform") or "")),
                    float(row.get("spend") or 0),
                    int(row.get("clicks") or 0),
                    float(row.get("installs") or 0),
                    float(row.get("install_rate") or 0),
                    float(row.get("cpi") or 0) if row.get("installs") else "",
                ]
            )
        for cell in ws_p[1]:
            cell.font = Font(bold=True)

    if "campaigns" in chosen:
        ws_c = _sheet("광고별")
        ws_c.append(["채널", "광고 이름", "지출", "클릭", "설치", "CPI"])
        for row in report.get("campaigns") or []:
            ws_c.append(
                [
                    _platform_label(str(row.get("platform") or "")),
                    str(row.get("entity_name") or row.get("entity_id") or ""),
                    float(row.get("spend") or 0),
                    int(row.get("clicks") or 0),
                    float(row.get("installs") or 0),
                    float(row.get("cpi") or 0) if row.get("installs") else "",
                ]
            )
        for cell in ws_c[1]:
            cell.font = Font(bold=True)
        ws_c.column_dimensions["B"].width = 36

    if "days" in chosen:
        ws_d = _sheet("일별")
        ws_d.append(["날짜", "지출", "클릭", "설치", "CPI"])
        for row in report.get("days") or []:
            ws_d.append(
                [
                    str(row.get("metric_date") or ""),
                    float(row.get("spend") or 0),
                    int(row.get("clicks") or 0),
                    float(row.get("installs") or 0),
                    float(row.get("cpi") or 0) if row.get("installs") else "",
                ]
            )
        for cell in ws_d[1]:
            cell.font = Font(bold=True)

    if first:
        # 섹션이 비정상적으로 비면 빈 요약 시트
        ws = wb.active
        ws.title = "요약"
        ws.append(["내보낼 항목이 없습니다."])

    for sheet in wb.worksheets:
        for col in sheet.columns:
            for cell in col:
                cell.alignment = Alignment(vertical="center")

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_report_pdf(
    report: dict[str, Any],
    *,
    app_name: str = "AdPulse",
    sections: set[str] | None = None,
) -> bytes:
    from fpdf import FPDF
    from fpdf.errors import FPDFException

    chosen = sections or set(SECTION_KEYS)
    font_path = _find_korean_font()
    if not font_path:
        raise RuntimeError(
            "한글 PDF 폰트가 없습니다. 서버에 fonts-nanum을 설치하거나 "
            "app/static/fonts/에 NanumGothic.ttf를 넣어 주세요."
        )

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()
    pdf.add_font("KR", "", str(font_path))
    pdf.add_font("KR", "B", str(font_path))
    regular, bold = "KR", "KR"

    def _cell(text: str, **kwargs: Any) -> None:
        pdf.cell(**kwargs, text=_safe_pdf_text(text))

    def _multi(text: str, **kwargs: Any) -> None:
        pdf.multi_cell(**kwargs, text=_safe_pdf_text(text))

    totals = report.get("totals") or {}
    pdf.set_font(bold, "B", 16)
    _cell(f"{app_name} 월간 리포트", w=0, h=10, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(regular, "", 11)
    _cell(str(report.get("label") or ""), w=0, h=7, new_x="LMARGIN", new_y="NEXT")
    _cell(
        f"{report.get('start_date')} ~ {report.get('end_date')} · "
        f"데이터 {report.get('day_count') or 0}일",
        w=0,
        h=6,
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(3)

    if "summary" in chosen:
        pdf.set_font(bold, "B", 12)
        _cell("요약", w=0, h=7, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(regular, "", 10)
        lines = [
            f"총 지출: {float(totals.get('spend') or 0):,.0f}원",
            f"클릭: {int(totals.get('clicks') or 0):,}",
            f"전환: {float(totals.get('conversions') or 0):,.0f}",
            f"설치: {float(totals.get('installs') or 0):,.0f}",
            f"CPI: {float(totals['cpi']):,.0f}원" if totals.get("cpi") else "CPI: —",
        ]
        for line in lines:
            _cell(line, w=0, h=6, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

    if "platforms" in chosen:
        pdf.set_font(bold, "B", 12)
        _cell("채널별", w=0, h=7, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(regular, "", 9)
        _cell("채널", w=32, h=6, border=1)
        _cell("지출", w=32, h=6, border=1)
        _cell("클릭", w=28, h=6, border=1)
        _cell("설치", w=28, h=6, border=1)
        _cell("CPI", w=28, h=6, border=1, new_x="LMARGIN", new_y="NEXT")
        for row in report.get("platforms") or []:
            cpi = f"{float(row.get('cpi') or 0):,.0f}" if row.get("installs") else "—"
            _cell(
                _platform_label(str(row.get("platform") or "")),
                w=32,
                h=6,
                border=1,
            )
            _cell(f"{float(row.get('spend') or 0):,.0f}", w=32, h=6, border=1)
            _cell(f"{int(row.get('clicks') or 0):,}", w=28, h=6, border=1)
            _cell(f"{float(row.get('installs') or 0):,.0f}", w=28, h=6, border=1)
            _cell(cpi, w=28, h=6, border=1, new_x="LMARGIN", new_y="NEXT")
        if not report.get("platforms"):
            _cell("채널 데이터 없음", w=0, h=6, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)

    if "insights" in chosen:
        pdf.set_font(bold, "B", 12)
        _cell("AI 요약", w=0, h=7, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(regular, "", 10)
        insights = str(report.get("insights") or "요약 없음").strip() or "요약 없음"
        try:
            _multi(insights, w=0, h=5.5)
        except FPDFException:
            _multi(insights[:1200], w=0, h=5.5)
        pdf.ln(3)

    if "campaigns" in chosen:
        pdf.set_font(bold, "B", 12)
        _cell("광고별 (상위)", w=0, h=7, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(regular, "", 9)
        for row in (report.get("campaigns") or [])[:20]:
            name = str(row.get("entity_name") or row.get("entity_id") or "-")[:42]
            line = (
                f"{_platform_label(str(row.get('platform') or ''))} · {name} · "
                f"지출 {float(row.get('spend') or 0):,.0f} · "
                f"클릭 {int(row.get('clicks') or 0):,}"
            )
            try:
                _multi(line, w=0, h=5)
            except FPDFException:
                _cell(line[:80], w=0, h=5, new_x="LMARGIN", new_y="NEXT")
        if not report.get("campaigns"):
            _cell("광고별 데이터 없음", w=0, h=6, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

    if "days" in chosen:
        pdf.set_font(bold, "B", 12)
        _cell("일별 추이", w=0, h=7, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(regular, "", 9)
        _cell("날짜", w=36, h=6, border=1)
        _cell("지출", w=36, h=6, border=1)
        _cell("클릭", w=36, h=6, border=1)
        _cell("설치", w=36, h=6, border=1, new_x="LMARGIN", new_y="NEXT")
        for row in report.get("days") or []:
            _cell(str(row.get("metric_date") or ""), w=36, h=6, border=1)
            _cell(f"{float(row.get('spend') or 0):,.0f}", w=36, h=6, border=1)
            _cell(f"{int(row.get('clicks') or 0):,}", w=36, h=6, border=1)
            _cell(
                f"{float(row.get('installs') or 0):,.0f}",
                w=36,
                h=6,
                border=1,
                new_x="LMARGIN",
                new_y="NEXT",
            )
        if not report.get("days"):
            _cell("일별 데이터 없음", w=0, h=6, new_x="LMARGIN", new_y="NEXT")

    out = pdf.output()
    if isinstance(out, (bytes, bytearray)):
        return bytes(out)
    return str(out).encode("latin-1")
