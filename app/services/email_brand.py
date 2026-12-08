from __future__ import annotations

import html as html_lib

from app.config import get_settings


def wrap_email_html(title: str, inner_html: str, *, kind: str = "report") -> str:
    """kind=report: 리포트 수신 안내 / kind=auth: 인증·비밀번호 재설정."""
    settings = get_settings()
    name = html_lib.escape(settings.app_name or "AdPulse")
    safe_title = html_lib.escape(title)
    base = (settings.app_base_url or "http://localhost:8000").rstrip("/")
    safe_base = html_lib.escape(base, quote=True)
    support = html_lib.escape(settings.support_email or "")

    if kind == "auth":
        footer = f"""
          이 메일은 {name} 계정 관련 안내입니다. 요청하지 않았다면 무시하세요.<br />
          문의: <a href="mailto:{support}" style="color:#2960e2;text-decoration:none">{support}</a>
          <div style="margin-top:8px">© {name}</div>
        """
    else:
        footer = f"""
          <a href="{safe_base}" style="color:#2960e2;text-decoration:none">대시보드 열기</a>
          · 수신을 원치 않으면 앱의 리포트 &gt; 메일 수신자에서 주소를 삭제하세요.
          <div style="margin-top:8px">© {name}</div>
        """

    return f"""<!DOCTYPE html>
<html lang="ko"><body style="margin:0;padding:0;background:#f3f5fa;color:#141a29;
font-family:Pretendard,Apple SD Gothic Neo,Malgun Gothic,sans-serif;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f3f5fa;padding:24px 12px">
    <tr><td align="center">
      <table role="presentation" width="100%" style="max-width:640px;background:#ffffff;border:1px solid #e4e7ec;
        border-radius:10px;overflow:hidden">
        <tr><td style="background:#141a29;color:#fff;padding:16px 20px">
          <div style="font-weight:700;letter-spacing:-0.02em;font-size:15px">{name}</div>
          <div style="margin-top:4px;font-size:12px;color:#c5ccd6">{safe_title}</div>
        </td></tr>
        <tr><td style="padding:20px 20px 8px;font-size:14px;line-height:1.55">
          {inner_html}
        </td></tr>
        <tr><td style="padding:8px 20px 20px;font-size:12px;color:#667085;line-height:1.5">
          {footer}
        </td></tr>
      </table>
    </td></tr>
  </table>
</body></html>"""
