"""Structured JSON logging for AdPulse.

One JSON object per line so production logs can be searched by field
(event, path, status, duration_ms) instead of free text. Only fields
explicitly passed via ``extra=`` are emitted; request bodies, headers,
cookies and tokens are never logged here.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone

# Fields callers may attach with extra={...}. Anything else is ignored so
# a stray extra can never leak unexpected data into the log line.
_ALLOWED_FIELDS = ("event", "method", "path", "status", "duration_ms", "user_id")

_configured = False


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for field in _ALLOWED_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info and record.exc_info[0] is not None:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def setup_logging(level: int = logging.INFO) -> None:
    """Configure the ``adops`` logger tree once; safe to call repeatedly."""
    global _configured
    if _configured:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger("adops")
    root.handlers = [handler]
    root.setLevel(level)
    root.propagate = False
    _configured = True


def get_logger(name: str) -> logging.Logger:
    setup_logging()
    return logging.getLogger(f"adops.{name}")
