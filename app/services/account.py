"""Account security: password change, TOTP 2FA, account deletion."""

from __future__ import annotations

import base64
import io
import secrets
from typing import Any

import pyotp
import qrcode
import qrcode.image.svg

from app.config import get_settings
from app.db import get_conn, now_iso
from app.services.auth import _hash_password, _verify_password


def get_user_security(user_id: int) -> dict[str, Any]:
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT id, email, email_verified, totp_enabled, totp_secret
            FROM users WHERE id = ?
            """,
            (int(user_id),),
        ).fetchone()
    if not row:
        raise ValueError("사용자를 찾을 수 없습니다.")
    return {
        "id": int(row["id"]),
        "email": row["email"],
        "email_verified": bool(row["email_verified"]),
        "totp_enabled": bool(row["totp_enabled"] or 0),
        "has_totp_secret": bool(row["totp_secret"]),
    }


def change_password(
    user_id: int, *, current_password: str, new_password: str
) -> None:
    if len(new_password) < 8:
        raise ValueError("새 비밀번호는 8자 이상이어야 합니다.")
    with get_conn() as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE id = ?",
            (int(user_id),),
        ).fetchone()
        if not row or not _verify_password(current_password, row["password_hash"]):
            raise ValueError("현재 비밀번호가 올바르지 않습니다.")
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (_hash_password(new_password), int(user_id)),
        )


def begin_totp_setup(user_id: int) -> dict[str, str]:
    secret = pyotp.random_base32()
    with get_conn() as conn:
        conn.execute(
            """
            UPDATE users
            SET totp_secret = ?, totp_enabled = 0
            WHERE id = ?
            """,
            (secret, int(user_id)),
        )
        row = conn.execute(
            "SELECT email FROM users WHERE id = ?", (int(user_id),)
        ).fetchone()
    email = row["email"] if row else "user"
    settings = get_settings()
    issuer = settings.app_name or "AdPulse"
    uri = pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=issuer)
    factory = qrcode.image.svg.SvgPathImage
    img = qrcode.make(uri, image_factory=factory, box_size=6)
    buf = io.BytesIO()
    img.save(buf)
    svg_b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return {
        "secret": secret,
        "otpauth_uri": uri,
        "qr_data_uri": f"data:image/svg+xml;base64,{svg_b64}",
    }


def confirm_totp_setup(user_id: int, code: str) -> None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT totp_secret FROM users WHERE id = ?",
            (int(user_id),),
        ).fetchone()
        secret = (row["totp_secret"] if row else None) or ""
        if not secret:
            raise ValueError("먼저 2차 인증 설정을 시작해 주세요.")
        if not pyotp.TOTP(secret).verify(code.strip(), valid_window=1):
            raise ValueError("인증 코드가 올바르지 않습니다.")
        conn.execute(
            "UPDATE users SET totp_enabled = 1 WHERE id = ?",
            (int(user_id),),
        )


def disable_totp(user_id: int, *, password: str, code: str) -> None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT password_hash, totp_secret, totp_enabled FROM users WHERE id = ?",
            (int(user_id),),
        ).fetchone()
        if not row:
            raise ValueError("사용자를 찾을 수 없습니다.")
        if not _verify_password(password, row["password_hash"]):
            raise ValueError("비밀번호가 올바르지 않습니다.")
        if row["totp_enabled"] and row["totp_secret"]:
            if not pyotp.TOTP(row["totp_secret"]).verify(code.strip(), valid_window=1):
                raise ValueError("인증 코드가 올바르지 않습니다.")
        conn.execute(
            """
            UPDATE users SET totp_enabled = 0, totp_secret = NULL WHERE id = ?
            """,
            (int(user_id),),
        )


def user_totp_enabled(user_id: int) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT totp_enabled FROM users WHERE id = ?",
            (int(user_id),),
        ).fetchone()
    return bool(row and row["totp_enabled"])


def verify_user_totp(user_id: int, code: str) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT totp_secret, totp_enabled FROM users WHERE id = ?",
            (int(user_id),),
        ).fetchone()
    if not row or not row["totp_enabled"] or not row["totp_secret"]:
        return False
    return bool(pyotp.TOTP(row["totp_secret"]).verify(code.strip(), valid_window=1))


def create_pending_2fa(user_id: int) -> str:
    token = secrets.token_urlsafe(24)
    from datetime import datetime, timedelta

    expires_at = (datetime.utcnow() + timedelta(minutes=10)).isoformat(
        timespec="seconds"
    )
    with get_conn() as conn:
        conn.execute(
            "DELETE FROM auth_tokens WHERE user_id = ? AND purpose = ?",
            (int(user_id), "2fa"),
        )
        conn.execute(
            """
            INSERT INTO auth_tokens (token, user_id, purpose, expires_at, created_at)
            VALUES (?, ?, '2fa', ?, ?)
            """,
            (token, int(user_id), expires_at, now_iso()),
        )
    return token


def consume_pending_2fa(token: str) -> int | None:
    now = now_iso()
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT user_id, expires_at FROM auth_tokens
            WHERE token = ? AND purpose = '2fa'
            """,
            (token,),
        ).fetchone()
        if not row:
            return None
        if str(row["expires_at"]) < now:
            conn.execute("DELETE FROM auth_tokens WHERE token = ?", (token,))
            return None
        uid = int(row["user_id"])
        conn.execute("DELETE FROM auth_tokens WHERE token = ?", (token,))
        return uid


def delete_user_account(user_id: int, *, password: str) -> None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE id = ?",
            (int(user_id),),
        ).fetchone()
        if not row or not _verify_password(password, row["password_hash"]):
            raise ValueError("비밀번호가 올바르지 않습니다.")
        uid = int(user_id)
        # Leave teams first
        conn.execute("DELETE FROM team_members WHERE user_id = ?", (uid,))
        conn.execute(
            "UPDATE users SET active_team_id = NULL WHERE id = ?", (uid,)
        )
        for table in (
            "sessions",
            "auth_tokens",
            "ad_connections",
            "oauth_states",
            "chat_messages",
            "expenses",
            "sticky_notes",
            "task_categories",
            "report_email_recipients",
            "alert_slack_webhooks",
            "metric_snapshots",
            "agent_api_usage",
            "agent_tokens",
        ):
            conn.execute(f"DELETE FROM {table} WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM task_completions WHERE task_id IN (SELECT id FROM tasks WHERE user_id = ?)", (uid,))
        conn.execute("DELETE FROM tasks WHERE user_id = ?", (uid,))
        conn.execute("DELETE FROM users WHERE id = ?", (uid,))
