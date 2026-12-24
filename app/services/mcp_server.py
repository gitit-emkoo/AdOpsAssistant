"""Minimal MCP (Model Context Protocol) server over streamable HTTP.

Read-only tools wrapping the agent API v1 payloads. Authentication is the
same personal Bearer token as /api/v1/agent/*, enforced by the caller.
Implements the JSON-RPC subset MCP clients need: initialize, ping,
tools/list and tools/call. Notifications get no response body.
"""

from __future__ import annotations

import json
from typing import Any, Callable

PROTOCOL_VERSION = "2025-03-26"
SERVER_INFO = {"name": "adpulse", "version": "1.0.0"}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_summary",
        "description": (
            "광고 성과 요약. 최근 N일(어제까지) 플랫폼별 지출·노출·클릭·전환·CTR·CPC와 "
            "총지출을 반환한다. '광고 성과 어때?' 같은 질문에 먼저 쓴다."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "days": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 90,
                    "default": 7,
                    "description": "조회 기간(일). 기본 7일.",
                }
            },
        },
    },
    {
        "name": "get_metrics",
        "description": "날짜별 광고 지표 행을 반환한다. 기간을 지정하거나 최근 N일을 조회한다.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "days": {"type": "integer", "minimum": 1, "maximum": 90, "default": 7},
                "start": {"type": "string", "description": "시작일 YYYY-MM-DD"},
                "end": {"type": "string", "description": "종료일 YYYY-MM-DD"},
            },
        },
    },
    {
        "name": "get_active_ads",
        "description": "현재 실행 중인 광고 목록을 반환한다. refresh=true면 채널 API를 실시간 조회한다.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "refresh": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "get_connections_status",
        "description": "광고 채널 연동 상태(연결 여부, 재연결 필요 여부)를 반환한다.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _result(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_mcp_message(
    message: Any,
    handlers: dict[str, Callable[[dict[str, Any]], Any]],
) -> dict[str, Any] | None:
    """Dispatch one JSON-RPC message. Returns None for notifications."""
    if not isinstance(message, dict):
        return _error(None, -32600, "Invalid Request")
    method = message.get("method")
    req_id = message.get("id")
    params = message.get("params") or {}
    if not isinstance(params, dict):
        params = {}

    # Notifications (no id) need no response.
    if req_id is None:
        return None

    if method == "initialize":
        client_version = params.get("protocolVersion")
        return _result(
            req_id,
            {
                "protocolVersion": client_version or PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        )
    if method == "ping":
        return _result(req_id, {})
    if method == "tools/list":
        return _result(req_id, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            arguments = {}
        handler = handlers.get(str(name))
        if handler is None:
            return _error(req_id, -32602, f"Unknown tool: {name}")
        try:
            payload = handler(arguments)
        except Exception:  # noqa: BLE001 - never leak internals to clients
            import traceback

            traceback.print_exc()
            return _result(
                req_id,
                {
                    "content": [
                        {"type": "text", "text": "도구 실행 중 오류가 발생했습니다."}
                    ],
                    "isError": True,
                },
            )
        return _result(
            req_id,
            {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(payload, ensure_ascii=False),
                    }
                ],
                "structuredContent": payload if isinstance(payload, dict) else None,
                "isError": False,
            },
        )
    return _error(req_id, -32601, f"Method not found: {method}")
