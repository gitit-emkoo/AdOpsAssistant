from __future__ import annotations

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr, formatdate, make_msgid

from app.config import Settings, get_settings


def send_email(
    subject: str,
    html_body: str,
    text_body: str | None = None,
    settings: Settings | None = None,
    recipients: list[str] | None = None,
    *,
    category: str = "transactional",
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

    addr = (settings.email_from or settings.smtp_user).strip()
    display = (settings.app_name or "AdPulse").strip()
    reply = (settings.support_email or addr).strip()
    domain = addr.split("@")[-1] if "@" in addr else "localhost"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = formataddr((display, addr))
    msg["To"] = ", ".join(to_list)
    msg["Reply-To"] = formataddr((display, reply))
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=domain)
    msg["MIME-Version"] = "1.0"
    # Gmail/필터가 마케팅 메일로 오인하지 않도록 트랜잭션 신호
    msg["Auto-Submitted"] = "auto-generated"
    msg["X-Auto-Response-Suppress"] = "All"
    msg["X-Mailer"] = f"{display} Mailer"
    if category:
        msg["X-AdPulse-Category"] = category

    plain = text_body or html_body
    msg.attach(MIMEText(plain, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as server:
        server.starttls()
        server.login(settings.smtp_user, settings.smtp_password)
        # envelope from must match authenticated mailbox for Gmail
        server.sendmail(settings.smtp_user or addr, to_list, msg.as_string())

    return {
        "ok": True,
        "skipped": False,
        "recipients": to_list,
    }
