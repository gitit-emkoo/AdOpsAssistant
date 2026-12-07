from __future__ import annotations

import html as html_lib

from app.config import get_settings


def wrap_email_html(title: str, inner_html: str) -> str:
    settings = get_settings()
    name = html_lib.escape(settings.app_name or "AdOps Assistant")
    safe_title = html_lib.escape(title)
    base = (settings.app_base_url or "http://localhost:8000").rstrip("/")
    safe_base = html_lib.escape(base, quote=True)
    return f"""<!DOCTYPE html>
<html lang="ko"><body style="margin:0;padding:0;background:#eef1f5;color:#12151a;
font-family:Pretendard,Apple SD Gothic Neo,Malgun Gothic,sans-serif;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#eef1f5;padding:24px 12px">
    <tr><td align="center">
      <table role="presentation" width="100%" style="max-width:640px;background:#ffffff;border:1px solid #e4e7ec;
        border-radius:10px;overflow:hidden">
        <tr><td style="background:#14181f;color:#fff;padding:16px 20px">
          <div style="font-weight:700;letter-spacing:-0.02em;font-size:15px">{name}</div>
          <div style="margin-top:4px;font-size:12px;color:#c5ccd6">{safe_title}</div>
        </td></tr>
        <tr><td style="padding:20px 20px 8px;font-size:14px;line-height:1.55">
          {inner_html}
        </td></tr>
        <tr><td style="padding:8px 20px 20px;font-size:12px;color:#667085;line-height:1.5">
          <a href="{safe_base}" style="color:#2563eb;text-decoration:none">대시보드 열기</a>
          · 수신을 원치 않으면 앱의 리포트 &gt; 메일 수신자에서 주소를 삭제하세요.
          <div style="margin-top:8px">© {name}</div>
        </td></tr>
      </table>
    </td></tr>
  </table>
</body></html>"""
