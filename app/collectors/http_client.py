"""HTTP client with small retry/backoff for ad platform APIs.

Retries only transient failures (network errors, 429, 5xx) up to two
extra attempts with short backoff. Auth errors (4xx other than 429)
return immediately so reconnect guidance is not delayed.
"""

from __future__ import annotations

import time

import httpx

_RETRY_STATUS = {429, 500, 502, 503, 504}


class RetryTransport(httpx.BaseTransport):
    def __init__(self, wrapped: httpx.BaseTransport | None = None, *, retries: int = 2):
        self._wrapped = wrapped or httpx.HTTPTransport()
        self._retries = retries

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        last_exc: Exception | None = None
        for attempt in range(self._retries + 1):
            try:
                response = self._wrapped.handle_request(request)
            except httpx.TransportError as exc:
                last_exc = exc
                if attempt >= self._retries:
                    raise
            else:
                if response.status_code not in _RETRY_STATUS or attempt >= self._retries:
                    return response
                response.read()
                response.close()
            time.sleep(0.5 * (2**attempt))
        raise last_exc or RuntimeError("retry exhausted")  # pragma: no cover


def make_client(timeout: float = 30) -> httpx.Client:
    return httpx.Client(timeout=timeout, transport=RetryTransport())
