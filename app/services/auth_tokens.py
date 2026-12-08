from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from typing import Any, Literal

from app.db import get_conn, now_iso
from app.services.auth import _hash_password
from app.services.emailer import send_email
from app.config import get_settings

Purpose = Literal["reset", "verify"]
TOKEN_HOURS = {"reset": 2, "verify": 48}


def create_auth_token(*, user_id: int, purpose: Purpose) -> str:
    token = secrets.token_urlsafe(32)
    hours = TOKEN_HOURS.get(purpose, 2)
    expires = (datetime.utcnow() + timedelta(hours=hours)).isoformat(timespec="seconds")
    with get_conn() as conn:
        conn.execute(
            "DELETE FROM auth_tokens WHERE user_id = ? AND purpose = ?",
            (int(user_id), purpose),
        )
        conn.execute(
            """
            INSERT INTO auth_tokens (token, user_id, purpose, expires_at, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (token, int(user_id), purpose, expires, now_iso()),
        )
    return token


def consume_auth_token(token: str, *, purpose: Purpose) -> int | None:
    now = datetime.utcnow().isoformat(timespec="seconds")
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT user_id, expires_at FROM auth_tokens
            WHERE token = ? AND purpose = ?
            """,
            (token, purpose),
        ).fetchone()
        if not row:
            return None
        if str(row["expires_at"]) < now:
            conn.execute("DELETE FROM auth_tokens WHERE token = ?", (token,))
            return None
        uid = int(row["user_id"])
        conn.execute("DELETE FROM auth_tokens WHERE token = ?", (token,))
        return uid


def peek_auth_token(token: str, *, purpose: Purpose) -> int | None:
    now = datetime.utcnow().isoformat(timespec="seconds")
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT user_id, expires_at FROM auth_tokens
            WHERE token = ? AND purpose = ?
            """,
            (token, purpose),
        ).fetchone()
    if not row:
        return None
    if str(row["expires_at"]) < now:
        return None
    return int(row["user_id"])


def get_user_by_email(email: str) -> dict[str, Any] | None:
    email_norm = email.strip().lower()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT id, email, email_verified FROM users WHERE email = ?",
            (email_norm,),
        ).fetchone()
    return dict(row) if row else None


def set_password(user_id: int, password: str) -> None:
    if len(password) < 8:
        raise ValueError("비밀번호는 8자 이상이어야 합니다.")
    with get_conn() as conn:
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (_hash_password(password), int(user_id)),
        )


def mark_email_verified(user_id: int) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE users SET email_verified = 1 WHERE id = ?",
            (int(user_id),),
        )


def is_email_verified(user_id: int) -> bool:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT email_verified FROM users WHERE id = ?",
            (int(user_id),),
        ).fetchone()
    if not row:
        return False
    return bool(row["email_verified"])


def _app_url(path: str) -> str:
    base = (get_settings().app_base_url or "http://localhost:8000").rstrip("/")
    return f"{base}{path}"


def send_password_reset_email(*, user_id: int, email: str) -> dict:
    token = create_auth_token(user_id=user_id, purpose="reset")
    link = _app_url(f"/reset-password?token={token}")
    name = get_settings().app_name
    html = f"""
    <p>안녕하세요, <strong>{name}</strong> 비밀번호 재설정 요청을 받았습니다.</p>
    <p>아래 버튼을 눌러 새 비밀번호를 설정하세요. 링크는 <strong>2시간</strong> 동안만 유효합니다.</p>
    <p style="margin:20px 0">
      <a href="{link}" style="display:inline-block;background:#2960e2;color:#fff;text-decoration:none;
        padding:12px 18px;border-radius:8px;font-weight:600">비밀번호 다시 설정하기</a>
    </p>
    <p style="color:#667085;font-size:13px">버튼이 동작하지 않으면 이 주소를 브라우저에 붙여넣으세요.<br />{link}</p>
    <p style="color:#667085;font-size:13px">요청하지 않았다면 이 메일을 무시하셔도 됩니다. 비밀번호는 변경되지 않습니다.</p>
    """
    from app.services.email_brand import wrap_email_html

    text = (
        f"{name} 비밀번호 재설정 요청입니다.\n\n"
        f"다음 링크에서 새 비밀번호를 설정하세요 (2시간 유효):\n{link}\n\n"
        "요청하지 않았다면 이 메일을 무시하세요."
    )
    return send_email(
        f"{name} 비밀번호 재설정 안내",
        wrap_email_html("비밀번호 재설정", html, kind="auth"),
        text,
        recipients=[email],
        category="auth-reset",
    )


def send_verify_email(*, user_id: int, email: str) -> dict:
    token = create_auth_token(user_id=user_id, purpose="verify")
    link = _app_url(f"/verify-email?token={token}")
    name = get_settings().app_name
    html = f"""
    <p><strong>{name}</strong> 가입을 환영합니다.</p>
    <p>아래 버튼으로 이메일 인증을 완료해 주세요. 링크는 <strong>48시간</strong> 동안 유효합니다.</p>
    <p style="margin:20px 0">
      <a href="{link}" style="display:inline-block;background:#2960e2;color:#fff;text-decoration:none;
        padding:12px 18px;border-radius:8px;font-weight:600">이메일 인증하기</a>
    </p>
    <p style="color:#667085;font-size:13px">버튼이 동작하지 않으면 이 주소를 브라우저에 붙여넣으세요.<br />{link}</p>
    """
    from app.services.email_brand import wrap_email_html

    text = (
        f"{name} 가입을 환영합니다.\n\n"
        f"이메일 인증 링크 (48시간 유효):\n{link}\n"
    )
    return send_email(
        f"{name} 이메일 인증 안내",
        wrap_email_html("이메일 인증", html, kind="auth"),
        text,
        recipients=[email],
        category="auth-verify",
    )


def list_user_ids() -> list[int]:
    with get_conn() as conn:
        rows = conn.execute("SELECT id FROM users ORDER BY id ASC").fetchall()
    return [int(r["id"]) for r in rows]
