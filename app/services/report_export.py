"""월간 리포트 Excel / PDF 내보내기."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

from app.config import ROOT_DIR

_PLATFORM = {
    "google_ads": "Google",
    "meta": "Meta",
    "facebook": "Meta",
}


def _platform_label(platform: str) -> str:
    return _PLATFORM.get((platform or "").lower(), platform or "-")


def _find_korean_font() -> Path | None:
    candidates = [
        ROOT_DIR / "app" / "static" / "fonts" / "NotoSansKR-Regular.ttf",
        ROOT_DIR / "app" / "static" / "fonts" / "NanumGothic.ttf",
        Path("/usr/share/fonts/truetype/nanum/NanumGothic.ttf"),
        Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
        Path("C:/Windows/Fonts/malgun.ttf"),
        Path("C:/Windows/Fonts/malgunsl.ttf"),
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def build_report_xlsx(report: dict[str, Any]) -> bytes:
    wb = Workbook()
    totals = report.get("totals") or {}

    ws = wb.active
    ws.title = "요약"
    ws.append(["월간 리포트", report.get("label") or ""])
    ws.append(["기간", f"{report.get('start_date')} ~ {report.get('end_date')}"])
    ws.append(["데이터 일수", report.get("day_count") or 0])
    ws.append([])
    ws.append(["총 지출", float(totals.get("spend") or 0)])
    ws.append(["클릭", int(totals.get("clicks") or 0)])
    ws.append(["설치", float(totals.get("installs") or 0)])
    ws.append(["전환", float(totals.get("conversions") or 0)])
    cpi = totals.get("cpi")
    ws.append(["CPI", float(cpi) if cpi is not None else ""])
    ws.append([])
    ws.append(["AI 요약"])
    ws.append([str(report.get("insights") or "")])
    ws["A1"].font = Font(bold=True, size=14)
    ws.column_dimensions["A"].width = 16
    ws.column_dimensions["B"].width = 48

    ws_p = wb.create_sheet("채널별")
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

    ws_c = wb.create_sheet("광고별")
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

    ws_d = wb.create_sheet("일별")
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

    for sheet in (ws_p, ws_c, ws_d):
        for col in sheet.columns:
            for cell in col:
                cell.alignment = Alignment(vertical="center")

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_report_pdf(report: dict[str, Any], *, app_name: str = "AdPulse") -> bytes:
    from fpdf import FPDF

    font_path = _find_korean_font()
    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    if font_path:
        pdf.add_font("KR", "", str(font_path))
        pdf.add_font("KR", "B", str(font_path))
        regular, bold = "KR", "KR"
    else:
        regular, bold = "Helvetica", "Helvetica"

    totals = report.get("totals") or {}
    pdf.set_font(bold, "B" if font_path else "B", 16)
    pdf.cell(0, 10, f"{app_name} 월간 리포트", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(regular, "", 11)
    pdf.cell(0, 7, str(report.get("label") or ""), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(
        0,
        6,
        f"{report.get('start_date')} ~ {report.get('end_date')} · 데이터 {report.get('day_count') or 0}일",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(3)

    pdf.set_font(bold, "B" if font_path else "B", 12)
    pdf.cell(0, 7, "요약", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(regular, "", 10)
    lines = [
        f"총 지출: {float(totals.get('spend') or 0):,.0f}원",
        f"클릭: {int(totals.get('clicks') or 0):,}",
        f"설치: {float(totals.get('installs') or 0):,.0f}",
        f"CPI: {float(totals['cpi']):,.0f}원" if totals.get("cpi") else "CPI: —",
    ]
    for line in lines:
        pdf.cell(0, 6, line, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font(bold, "B" if font_path else "B", 12)
    pdf.cell(0, 7, "채널별", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(regular, "", 9)
    pdf.cell(32, 6, "채널", border=1)
    pdf.cell(32, 6, "지출", border=1)
    pdf.cell(28, 6, "클릭", border=1)
    pdf.cell(28, 6, "설치", border=1)
    pdf.cell(28, 6, "CPI", border=1, new_x="LMARGIN", new_y="NEXT")
    for row in report.get("platforms") or []:
        cpi = f"{float(row.get('cpi') or 0):,.0f}" if row.get("installs") else "—"
        pdf.cell(32, 6, _platform_label(str(row.get("platform") or "")), border=1)
        pdf.cell(32, 6, f"{float(row.get('spend') or 0):,.0f}", border=1)
        pdf.cell(28, 6, f"{int(row.get('clicks') or 0):,}", border=1)
        pdf.cell(28, 6, f"{float(row.get('installs') or 0):,.0f}", border=1)
        pdf.cell(28, 6, cpi, border=1, new_x="LMARGIN", new_y="NEXT")
    if not report.get("platforms"):
        pdf.cell(0, 6, "채널 데이터 없음", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    pdf.set_font(bold, "B" if font_path else "B", 12)
    pdf.cell(0, 7, "AI 요약", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(regular, "", 10)
    insights = str(report.get("insights") or "요약 없음").strip() or "요약 없음"
    pdf.multi_cell(0, 5.5, insights)

    pdf.ln(3)
    pdf.set_font(bold, "B" if font_path else "B", 12)
    pdf.cell(0, 7, "광고별 (상위)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(regular, "", 9)
    for row in (report.get("campaigns") or [])[:20]:
        name = str(row.get("entity_name") or row.get("entity_id") or "-")[:42]
        line = (
            f"{_platform_label(str(row.get('platform') or ''))} · {name} · "
            f"지출 {float(row.get('spend') or 0):,.0f} · 클릭 {int(row.get('clicks') or 0):,}"
        )
        pdf.multi_cell(0, 5, line)

    out = pdf.output()
    if isinstance(out, (bytes, bytearray)):
        return bytes(out)
    return str(out).encode("latin-1")
