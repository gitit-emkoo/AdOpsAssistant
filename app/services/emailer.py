from __future__ import annotations

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.config import Settings, get_settings


def send_email(
    subject: str,
    html_body: str,
    text_body: str | None = None,
    settings: Settings | None = None,
    recipients: list[str] | None = None,
) -> dict:
    settings = settings or get_settings()
    to_list = [e.strip() for e in (recipients or []) if e and e.strip()]
    if not to_list:
        to_list = list(settings.email_recipients)

    if not settings.smtp_configured:
        return {
            "ok": False,
            "skipped": True,
            "reason": "이메일 SMTP 설정이 없습니다. .env의 SMTP_* / EMAIL_FROM을 확인하세요.",
        }
    if not to_list:
        return {
            "ok": False,
            "skipped": True,
            "reason": "수신자 이메일이 없습니다. 리포트 페이지에서 주소를 추가하세요.",
        }

    sender = settings.email_from or settings.smtp_user
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = ", ".join(to_list)
    msg.attach(MIMEText(text_body or html_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as server:
        server.starttls()
        server.login(settings.smtp_user, settings.smtp_password)
        server.sendmail(sender, to_list, msg.as_string())

    return {
        "ok": True,
        "skipped": False,
        "recipients": to_list,
    }
