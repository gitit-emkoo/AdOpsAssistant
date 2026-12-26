"""DB WAL/indexes and HTTP retry behavior."""

import os
import tempfile

os.environ.setdefault(
    "DATABASE_PATH", os.path.join(tempfile.mkdtemp(), "hardening-test.db")
)
os.environ.setdefault("DEMO_MODE", "false")

import httpx  # noqa: E402

from app.collectors.http_client import RetryTransport  # noqa: E402
from app.db import get_conn, init_db  # noqa: E402


def test_wal_and_indexes():
    init_db()
    with get_conn() as conn:
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        indexes = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='index'"
            ).fetchall()
        }
    assert str(mode).lower() == "wal"
    assert "idx_metrics_user_date" in indexes


class _FlakyTransport(httpx.BaseTransport):
    def __init__(self, statuses):
        self.statuses = list(statuses)
        self.calls = 0

    def handle_request(self, request):
        self.calls += 1
        status = self.statuses.pop(0)
        return httpx.Response(status, request=request, json={"ok": status == 200})


def test_retry_on_503_then_success(monkeypatch):
    monkeypatch.setattr("app.collectors.http_client.time.sleep", lambda _: None)
    flaky = _FlakyTransport([503, 200])
    client = httpx.Client(transport=RetryTransport(flaky), base_url="https://x.test")
    assert client.get("/").status_code == 200
    assert flaky.calls == 2


def test_no_retry_on_auth_error(monkeypatch):
    monkeypatch.setattr("app.collectors.http_client.time.sleep", lambda _: None)
    flaky = _FlakyTransport([401])
    client = httpx.Client(transport=RetryTransport(flaky), base_url="https://x.test")
    assert client.get("/").status_code == 401
    assert flaky.calls == 1
