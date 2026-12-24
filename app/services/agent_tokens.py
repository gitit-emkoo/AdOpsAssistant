"""Read-only personal API tokens for AI agents (Muse, Pickle, MCP clients).

Tokens are shown once at creation and stored only as SHA-256 hashes.
Every agent endpoint is read-only; there is no write scope.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Any

from fastapi import HTTPException, Request

from app.db import get_conn, now_iso, row_to_dict

TOKEN_PREFIX = "adp_"
DEFAULT_EXPIRES_DAYS = 90
MAX_TOKENS_PER_USER = 10
# Per-token request budget for agent endpoints.
RATE_LIMIT_MAX = 120
RATE_LIMIT_WINDOW = 60


def _hash_token(plain: str) -> str:
    return hashlib.sha256(plain.encode("utf-8")).hexdigest()


def _public_record(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "name": row.get("name") or "",
        "token_prefix": row.get("token_prefix") or "",
        "scopes": row.get("scopes") or "read",
        "expires_at": row.get("expires_at"),
        "last_used_at": row.get("last_used_at"),
        "revoked_at": row.get("revoked_at"),
        "created_at": row.get("created_at"),
    }


def create_agent_token(
    user_id: int,
    name: str = "",
    *,
    expires_days: int | None = DEFAULT_EXPIRES_DAYS,
) -> tuple[str, dict[str, Any]]:
    """Create a token. Returns (plain token shown once, public record)."""
    uid = int(user_id)
    with get_conn() as conn:
        active = conn.execute(
            "SELECT COUNT(*) AS c FROM agent_tokens WHERE user_id = ? AND revoked_at IS NULL "
            "AND (expires_at IS NULL OR expires_at >= ?)",
            (uid, now_iso()),
        ).fetchone()
        if int(active["c"]) >= MAX_TOKENS_PER_USER:
            raise ValueError(
                f"활성 토큰은 최대 {MAX_TOKENS_PER_USER}개까지 만들 수 있습니다. "
                "쓰지 않는 토큰을 먼저 폐기하세요."
            )
        plain = TOKEN_PREFIX + secrets.token_urlsafe(32)
        now = datetime.now()
        expires_at = None
        if expires_days:
            expires_at = (now + timedelta(days=int(expires_days))).isoformat(
                timespec="seconds"
            )
        cur = conn.execute(
            """
            INSERT INTO agent_tokens
                (user_id, name, token_hash, token_prefix, scopes, expires_at, created_at)
            VALUES (?, ?, ?, ?, 'read', ?, ?)
            """,
            (
                uid,
                (name or "").strip()[:80],
                _hash_token(plain),
                plain[:12],
                expires_at,
                now.isoformat(timespec="seconds"),
            ),
        )
        row = conn.execute(
            "SELECT * FROM agent_tokens WHERE id = ?", (int(cur.lastrowid),)
        ).fetchone()
    return plain, _public_record(row_to_dict(row) or {})


def list_agent_tokens(user_id: int) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM agent_tokens WHERE user_id = ? ORDER BY id DESC",
            (int(user_id),),
        ).fetchall()
    return [_public_record(row_to_dict(r) or {}) for r in rows]


def revoke_agent_token(user_id: int, token_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute(
            """
            UPDATE agent_tokens SET revoked_at = ?
            WHERE id = ? AND user_id = ? AND revoked_at IS NULL
            """,
            (now_iso(), int(token_id), int(user_id)),
        )
        return cur.rowcount > 0


def require_agent_user(request: Request) -> dict[str, Any]:
    """FastAPI dependency: Bearer token -> owning user (read scope only)."""
    header = request.headers.get("authorization") or ""
    scheme, _, plain = header.partition(" ")
    plain = plain.strip()
    if scheme.lower() != "bearer" or not plain.startswith(TOKEN_PREFIX):
        raise HTTPException(
            status_code=401,
            detail="에이전트 API 토큰이 필요합니다. Authorization: Bearer <token> 헤더를 보내세요.",
        )
    now = now_iso()
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT t.*, u.email, u.email_verified
            FROM agent_tokens t
            JOIN users u ON u.id = t.user_id
            WHERE t.token_hash = ?
            """,
            (_hash_token(plain),),
        ).fetchone()
        if not row or row["revoked_at"]:
            raise HTTPException(status_code=401, detail="유효하지 않은 토큰입니다.")
        if row["expires_at"] and str(row["expires_at"]) < now:
            raise HTTPException(status_code=401, detail="만료된 토큰입니다.")
        if "read" not in str(row["scopes"] or "").split():
            raise HTTPException(status_code=403, detail="조회 권한이 없는 토큰입니다.")
        if not row["email_verified"]:
            raise HTTPException(
                status_code=403, detail="이메일 인증이 완료된 계정만 조회할 수 있습니다."
            )
        # DB-backed limit so it survives restarts and multiple processes.
        window_start = (
            datetime.now() - timedelta(seconds=RATE_LIMIT_WINDOW)
        ).isoformat(timespec="seconds")
        recent = conn.execute(
            "SELECT COUNT(*) AS c FROM agent_api_usage WHERE token_id = ? AND created_at >= ?",
            (int(row["id"]), window_start),
        ).fetchone()
        if int(recent["c"]) >= RATE_LIMIT_MAX:
            raise HTTPException(
                status_code=429, detail="요청이 너무 많습니다. 잠시 후 다시 시도하세요."
            )
        conn.execute(
            "UPDATE agent_tokens SET last_used_at = ? WHERE id = ?",
            (now, int(row["id"])),
        )
        conn.execute(
            """
            INSERT INTO agent_api_usage (token_id, user_id, path, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (int(row["id"]), int(row["user_id"]), request.url.path, now),
        )
    return {
        "id": int(row["user_id"]),
        "email": row["email"],
        "email_verified": bool(row["email_verified"]),
        "agent_token_id": int(row["id"]),
    }
