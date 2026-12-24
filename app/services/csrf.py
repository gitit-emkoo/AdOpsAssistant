"""Double-submit CSRF cookie for form POSTs and JSON APIs."""

from __future__ import annotations

import hmac
import secrets
from typing import Any

from fastapi import Request
from fastapi.responses import Response

from app.config import get_settings

CSRF_COOKIE = "adops_csrf"
CSRF_HEADER = "x-csrf-token"
CSRF_FORM_FIELD = "csrf_token"

# Paths that do not require CSRF (pre-auth or read-only style).
CSRF_EXEMPT_PATHS = {
    "/login",
    "/login/2fa",
    "/register",
    "/forgot-password",
    "/reset-password",
    "/verify-email",
    "/verify-email/resend",
    "/onboarding/profile",
    "/api/health",
    # MCP uses Bearer token auth, not cookies, so CSRF does not apply.
    "/mcp",
}


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def set_csrf_cookie(response: Response, token: str | None = None) -> str:
    value = token or new_csrf_token()
    secure = (get_settings().app_base_url or "").lower().startswith("https")
    response.set_cookie(
        CSRF_COOKIE,
        value,
        httponly=False,
        samesite="lax",
        secure=secure,
        max_age=30 * 24 * 3600,
        path="/",
    )
    return value


def clear_csrf_cookie(response: Response) -> None:
    response.delete_cookie(CSRF_COOKIE, path="/")


def get_request_csrf(request: Request) -> str | None:
    header = request.headers.get(CSRF_HEADER)
    if header:
        return header.strip()
    # Form body is consumed later — callers pass form value explicitly when needed.
    return request.cookies.get(CSRF_COOKIE)


def tokens_match(expected: str | None, provided: str | None) -> bool:
    if not expected or not provided:
        return False
    return hmac.compare_digest(expected, provided)


async def extract_csrf_from_request(request: Request) -> str | None:
    header = request.headers.get(CSRF_HEADER)
    if header and header.strip():
        return header.strip()
    content_type = (request.headers.get("content-type") or "").lower()
    if "application/x-www-form-urlencoded" in content_type or "multipart/form-data" in content_type:
        form = await request.form()
        value = form.get(CSRF_FORM_FIELD)
        if isinstance(value, str) and value.strip():
            return value.strip()
    elif "application/json" in content_type:
        # JSON clients must send header; body field optional.
        return None
    return None


def should_check_csrf(request: Request) -> bool:
    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return False
    path = request.url.path
    if path in CSRF_EXEMPT_PATHS:
        return False
    if path.startswith("/static/") or path.startswith("/oauth/") and path.endswith("/callback"):
        return False
    # OAuth provider callbacks are GET usually; keep POST callbacks exempt by prefix
    if path.startswith("/oauth/") and "/callback" in path:
        return False
    return True
