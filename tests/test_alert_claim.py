"""Alert idempotency: claim before send prevents duplicate delivery."""

import os
import tempfile

os.environ.setdefault(
    "DATABASE_PATH", os.path.join(tempfile.mkdtemp(), "alert-test.db")
)
os.environ.setdefault("DEMO_MODE", "false")

from app.db import get_conn, init_db  # noqa: E402
from app.services.alerts import _claim_channel, _insert_alert, _release_channel  # noqa: E402
from app.services.auth import create_user  # noqa: E402


def _setup():
    init_db()
    with get_conn() as conn:
        conn.execute("DELETE FROM alert_events")
        conn.execute("DELETE FROM sessions")
        conn.execute("DELETE FROM users")
    user = create_user("alert-test@example.com", "password1234")
    _insert_alert(
        user_id=user["id"],
        alert_type="test",
        fingerprint="fp-1",
        title="t",
        body="b",
        alert_date="2026-12-26",
    )
    with get_conn() as conn:
        row = conn.execute("SELECT id FROM alert_events").fetchone()
    return user, int(row["id"])


def test_second_claim_gets_nothing():
    _, alert_id = _setup()
    claimed, _ = _claim_channel([alert_id], channel="email")
    assert claimed == [alert_id]
    claimed2, _ = _claim_channel([alert_id], channel="email")
    assert claimed2 == []


def test_release_allows_retry():
    _, alert_id = _setup()
    claimed, stamp = _claim_channel([alert_id], channel="slack")
    _release_channel(claimed, channel="slack", stamp=stamp)
    claimed2, _ = _claim_channel([alert_id], channel="slack")
    assert claimed2 == [alert_id]


def test_duplicate_fingerprint_ignored():
    user, _ = _setup()
    again = _insert_alert(
        user_id=user["id"],
        alert_type="test",
        fingerprint="fp-1",
        title="t",
        body="b",
        alert_date="2026-12-26",
    )
    assert again is False
