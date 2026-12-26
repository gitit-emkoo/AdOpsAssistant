"""Core flow tests: login, password hashing, startup idempotency."""

import os
import tempfile

os.environ.setdefault(
    "DATABASE_PATH", os.path.join(tempfile.mkdtemp(), "core-test.db")
)
os.environ.setdefault("DEMO_MODE", "false")

from fastapi.testclient import TestClient  # noqa: E402

from app.db import get_conn, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.auth import authenticate, create_user  # noqa: E402


def _reset_users():
    init_db()
    with get_conn() as conn:
        conn.execute("DELETE FROM sessions")
        conn.execute("DELETE FROM users")


def test_init_db_is_idempotent_across_restarts():
    init_db()
    init_db()
    init_db()


def test_password_hashing_and_authenticate():
    _reset_users()
    user = create_user("core-test@example.com", "password1234")
    with get_conn() as conn:
        stored = conn.execute(
            "SELECT password_hash FROM users WHERE id = ?", (user["id"],)
        ).fetchone()["password_hash"]
    assert "password1234" not in stored
    assert authenticate("core-test@example.com", "password1234") is not None
    assert authenticate("core-test@example.com", "wrong-password") is None
    assert authenticate("nobody@example.com", "password1234") is None


def test_health_and_login_page_render():
    init_db()
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/login").status_code == 200
        assert client.get("/privacy").status_code == 200
        assert client.get("/support").status_code == 200


def test_protected_api_requires_login():
    init_db()
    with TestClient(app) as client:
        assert client.get("/api/metrics").status_code in (401, 403, 302, 307)
