"""Reconnect flow: same login keeps selection; expiry warning window."""

import os
import tempfile
from datetime import datetime, timedelta, timezone

os.environ.setdefault(
    "DATABASE_PATH", os.path.join(tempfile.mkdtemp(), "reconnect-test.db")
)
os.environ.setdefault("DEMO_MODE", "false")

from app.db import get_conn, init_db  # noqa: E402
from app.services.auth import create_user  # noqa: E402
from app.services.connections import expires_soon, upsert_connection  # noqa: E402
from app.services.oauth import save_meta_connection  # noqa: E402


def _user():
    init_db()
    with get_conn() as conn:
        conn.execute("DELETE FROM ad_connections")
        conn.execute("DELETE FROM sessions")
        conn.execute("DELETE FROM users")
    return create_user("reconnect-test@example.com", "password1234")


def test_meta_reconnect_keeps_selected_accounts():
    user = _user()
    upsert_connection(
        user["id"],
        "meta",
        connection_key="fb-1",
        label="Tester",
        access_token="old-token",
        account_ids=["act_111"],
        status="connected",
    )
    saved = save_meta_connection(
        user["id"],
        {
            "connection_key": "fb-1",
            "label": "Tester",
            "access_token": "new-token",
            "available_accounts": [
                {"id": "act_111", "name": "A"},
                {"id": "act_222", "name": "B"},
            ],
        },
    )
    assert saved["account_ids_list"] == ["act_111"]
    assert saved["status"] == "connected"
    assert saved["access_token"] == "new-token"


def test_expires_soon_window():
    now = datetime.now(timezone.utc)
    assert expires_soon((now + timedelta(days=3)).isoformat()) is True
    assert expires_soon((now + timedelta(days=30)).isoformat()) is False
    assert expires_soon((now - timedelta(days=1)).isoformat()) is False
    assert expires_soon(None) is False
    assert expires_soon("not-a-date") is False
