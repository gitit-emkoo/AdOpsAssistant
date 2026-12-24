"""Agent API v1 tests. Run: .venv/bin/python -m pytest tests/ -q
(pytest is not in requirements.txt; install it separately for tests.)
"""

import os
import re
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
        # Take the token from the rendered form and mirror it into the cookie,
        # so the double-submit check passes regardless of cookie-jar behavior.
        match = re.search(r'name="csrf_token" value="([^"]+)"', page.text)
        assert match, "csrf_token not found in /account page"
        csrf = match.group(1)
        client.cookies.set("adops_csrf", csrf)
        r = client.post(
            "/account/agent-tokens",
            data={"name": "뮤즈", "expires_days": "90", "csrf_token": csrf},
        )
        assert r.status_code == 200
        assert "adp_" in r.text


def test_agent_token_expiry_and_isolation():
    user_a = _setup_user()
    user_b = create_user("agent-test-b@example.com", "password1234")
    with get_conn() as conn:
        conn.execute(
            "UPDATE users SET email_verified = 1 WHERE id = ?", (user_b["id"],)
        )
        # One metric row per user, different spend.
        for uid, spend in ((user_a["id"], 1000), (user_b["id"], 2000)):
            conn.execute(
                """
                INSERT INTO metric_snapshots
                    (user_id, platform, metric_date, entity_id, spend, created_at)
                VALUES (?, 'meta', date('now', '-1 day'), ?, ?, '2026-12-24T00:00:00')
                """,
                (uid, f"camp-{uid}", spend),
            )
    plain_a, _ = create_agent_token(user_a["id"], "a")
    plain_b, record_b = create_agent_token(user_b["id"], "b")
    with TestClient(app) as client:
        ra = client.get(
            "/api/v1/agent/summary?days=7",
            headers={"Authorization": f"Bearer {plain_a}"},
        )
        rb = client.get(
            "/api/v1/agent/summary?days=7",
            headers={"Authorization": f"Bearer {plain_b}"},
        )
        assert ra.json()["total_spend"] == 1000
        assert rb.json()["total_spend"] == 2000
        # raw_json / user_id must not leak through agent metrics.
        rm = client.get(
            "/api/v1/agent/metrics?days=7",
            headers={"Authorization": f"Bearer {plain_a}"},
        )
        for item in rm.json()["items"]:
            assert "raw_json" not in item
            assert "user_id" not in item
        # A cannot revoke B's token.
        assert not revoke_agent_token(user_a["id"], record_b["id"])
        # Expired token is rejected and does not count toward the limit.
        with get_conn() as conn:
            conn.execute(
                "UPDATE agent_tokens SET expires_at = '2000-01-01T00:00:00' WHERE id = ?",
                (record_b["id"],),
            )
        rb2 = client.get(
            "/api/v1/agent/summary?days=7",
            headers={"Authorization": f"Bearer {plain_b}"},
        )
        assert rb2.status_code == 401


def test_init_db_survives_orphan_metric_duplicates():
    """Orphan (user_id=0) rows duplicating the first user's rows must not
    crash startup: _migrate_assign_user_id runs on every init_db()."""
    user = _setup_user()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO metric_snapshots "
            "(user_id, platform, metric_date, entity_id, spend, created_at) "
            "VALUES (?, 'meta', '2026-12-20', 'ad-1', 1000, '2026-12-20T00:00:00')",
            (user["id"],),
        )
        # Orphan duplicate of the row above (would UNIQUE-conflict on assign).
        conn.execute(
            "INSERT INTO metric_snapshots "
            "(user_id, platform, metric_date, entity_id, spend, created_at) "
            "VALUES (0, 'meta', '2026-12-20', 'ad-1', 1000, '2026-12-20T00:00:00')"
        )
        # Orphan with no conflict: should be assigned to the first user.
        conn.execute(
            "INSERT INTO metric_snapshots "
            "(user_id, platform, metric_date, entity_id, spend, created_at) "
            "VALUES (0, 'meta', '2026-12-21', 'ad-1', 500, '2026-12-21T00:00:00')"
        )
    init_db()  # must not raise
    init_db()  # idempotent on restart
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT user_id, metric_date FROM metric_snapshots ORDER BY metric_date"
        ).fetchall()
    assert [(r["user_id"], r["metric_date"]) for r in rows] == [
        (user["id"], "2026-12-20"),
        (user["id"], "2026-12-21"),
    ]


def test_mcp_endpoint():
    user = _setup_user()
    plain, _record = create_agent_token(user["id"], "mcp-test")
    headers = {"Authorization": f"Bearer {plain}"}
    with TestClient(app) as client:
        # No token: 401.
        r = client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        )
        assert r.status_code == 401
        # Initialize.
        r = client.post(
            "/mcp",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-03-26"},
            },
        )
        assert r.status_code == 200
        assert r.json()["result"]["serverInfo"]["name"] == "adpulse"
        # Notification: 202, no body required.
        r = client.post(
            "/mcp",
            headers=headers,
            json={"jsonrpc": "2.0", "method": "notifications/initialized"},
        )
        assert r.status_code == 202
        # Tools list.
        r = client.post(
            "/mcp",
            headers=headers,
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        )
        names = [t["name"] for t in r.json()["result"]["tools"]]
        assert names == [
            "get_summary",
            "get_metrics",
            "get_active_ads",
            "get_connections_status",
        ]
        # Tool call returns structured summary.
        r = client.post(
            "/mcp",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "get_summary", "arguments": {"days": 7}},
            },
        )
        result = r.json()["result"]
        assert result["isError"] is False
        assert "total_spend" in result["structuredContent"]
        # Unknown tool: JSON-RPC error.
        r = client.post(
            "/mcp",
            headers=headers,
            json={
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "nope", "arguments": {}},
            },
        )
        assert r.json()["error"]["code"] == -32602


def test_mcp_all_tools():
    """Every MCP tool must work with default arguments (regression:
    get_metrics with days only used to fail on the Query default)."""
    user = _setup_user()
    plain, _record = create_agent_token(user["id"], "mcp-all")
    headers = {"Authorization": f"Bearer {plain}"}
    calls = [
        ("get_summary", {"days": 7}),
        ("get_metrics", {"days": 7}),
        ("get_metrics", {}),
        ("get_active_ads", {}),
        ("get_active_ads", {"refresh": "false"}),
        ("get_connections_status", {}),
    ]
    with TestClient(app) as client:
        for i, (name, arguments) in enumerate(calls):
            r = client.post(
                "/mcp",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "id": i,
                    "method": "tools/call",
                    "params": {"name": name, "arguments": arguments},
                },
            )
            assert r.status_code == 200, (name, arguments, r.text)
            assert r.json()["result"]["isError"] is False, (name, arguments, r.text)
