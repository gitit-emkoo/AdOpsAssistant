import json
import logging

from app.services.logging_setup import JsonFormatter, setup_logging


def _record(**extra):
    record = logging.LogRecord(
        name="adops.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="request",
        args=(),
        exc_info=None,
    )
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_json_formatter_emits_allowed_fields():
    line = JsonFormatter().format(
        _record(event="http_request", method="GET", path="/api/health", status=200, duration_ms=1.5)
    )
    payload = json.loads(line)
    assert payload["level"] == "INFO"
    assert payload["event"] == "http_request"
    assert payload["path"] == "/api/health"
    assert payload["status"] == 200


def test_json_formatter_drops_unknown_fields():
    line = JsonFormatter().format(_record(event="x", token="secret-value", cookie="session=abc"))
    assert "secret-value" not in line
    assert "session=abc" not in line


def test_setup_logging_is_idempotent():
    setup_logging()
    setup_logging()
    ours = [h for h in logging.getLogger("adops").handlers if isinstance(h.formatter, JsonFormatter)]
    assert len(ours) == 1
