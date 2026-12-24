"""Agent API v1 tests. Run: .venv/bin/python -m pytest tests/ -q
(pytest is not in requirements.txt; install it separately for tests.)
"""

import os
import tempfile

os.environ.setdefault(
    "DATABASE_PATH", os.path.join(tempfile.mkdtemp(), "agent-test.db")
)
os.environ.setdefault("DEMO_MODE", "false")

from fastapi.testclient import TestClient  # noqa: E402

from app.db import get_conn, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.agent_tokens import create_agent_token, revoke_agent_token  # noqa: E402
from app.services.auth import create_session, create_user  # noqa: E402


def _setup_user():
    init_db()
    with get_conn() as conn:
        conn.execute("DELETE FROM agent_api_usage")
        conn.execute("DELETE FROM agent_tokens")
        conn.execute("DELETE FROM metric_snapshots")
        conn.execute("DELETE FROM sessions")
        conn.execute("DELETE FROM users")
    user = create_user("agent-test@example.com", "password1234")
    with get_conn() as conn:
        conn.execute(
            "UPDATE users SET email_verified = 1 WHERE id = ?", (user["id"],)
        )
    return user


def test_agent_endpoints_require_token():
    _setup_user()
    with TestClient(app) as client:
        assert client.get("/api/v1/agent/metrics").status_code == 401
        assert client.get(
            "/api/v1/agent/metrics",
            headers={"Authorization": "Bearer adp_wrong"},
        ).status_code == 401


def test_agent_token_flow_and_revoke():
    user = _setup_user()
    plain, record = create_agent_token(user["id"], "test")
    headers = {"Authorization": f"Bearer {plain}"}
    with TestClient(app) as client:
        r = client.get("/api/v1/agent/connections", headers=headers)
        assert r.status_code == 200
        assert "meta" in r.json()["platforms"]

        r = client.get("/api/v1/agent/metrics?days=7", headers=headers)
        assert r.status_code == 200
        assert r.json()["mode"] == "recent"

        r = client.get("/api/v1/agent/summary?days=7", headers=headers)
        assert r.status_code == 200
        assert r.json()["total_spend"] == 0

        assert revoke_agent_token(user["id"], record["id"])
        r = client.get("/api/v1/agent/metrics", headers=headers)
        assert r.status_code == 401


def test_account_token_create_ui():
    user = _setup_user()
    session = create_session(user["id"])
    with TestClient(app) as client:
        client.cookies.set("adops_session", session)
        page = client.get("/account")
        assert page.status_code == 200
        assert "에이전트 API 토큰" in page.text
        csrf = client.cookies.get("adops_csrf")
        r = client.post(
            "/account/agent-tokens",
            data={"name": "뮤즈", "expires_days": "90", "csrf_token": csrf},
        )
        assert r.status_code == 200
        assert "adp_" in r.text
