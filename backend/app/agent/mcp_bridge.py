from __future__ import annotations

import json
import time
from typing import Any, Optional

import httpx

from app.mcp.server import mcp_asgi_app


class MCPToolError(Exception):
    def __init__(self, message: str, payload: Optional[dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.message = message
        self.payload = payload or {}


class AuthenticatedMCPBridge:
    """
    Calls the real authenticated remote MCP Streamable HTTP endpoint (POST /mcp)
    using standard MCP JSON-RPC 2.0 protocol with the user's Bearer JWT token.
    Uses ASGI in-process transport against the exact same `mcp_asgi_app` middleware
    and MCPServer so tool calls always execute through authentication, schemas, and guardrails.
    """

    def __init__(self, bearer_token: str, *, base_url: str = "http://twiggy-mcp.local") -> None:
        self.bearer_token = bearer_token
        self.base_url = base_url.rstrip("/")
        self._req_id = 0
        self.traces: list[dict[str, Any]] = []

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.bearer_token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }

    def _next_id(self) -> int:
        self._req_id += 1
        return self._req_id

    async def _rpc(self, method: str, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": self._next_id(),
            "method": method,
        }
        if params is not None:
            payload["params"] = params

        transport = httpx.ASGITransport(app=mcp_asgi_app)
        async with httpx.AsyncClient(transport=transport, base_url=self.base_url, timeout=30.0) as client:
            resp = await client.post("/mcp", json=payload, headers=self._headers())
            if resp.status_code >= 400:
                raise MCPToolError(f"MCP HTTP {resp.status_code}: {resp.text}")
            content_type = resp.headers.get("content-type", "")
            if "text/event-stream" in content_type:
                # Parse SSE data frame if server streamed SSE
                data_lines = [
                    line[5:].strip()
                    for line in resp.text.splitlines()
                    if line.startswith("data:")
                ]
                if not data_lines:
                    raise MCPToolError("Empty SSE response from MCP server.")
                body = json.loads(data_lines[-1])
            else:
                body = resp.json()

        if "error" in body:
            err = body["error"]
            raise MCPToolError(err.get("message", "MCP RPC error"), err)
        return body.get("result", {})

    async def list_tools(self) -> list[dict[str, Any]]:
        result = await self._rpc("tools/list")
        return list(result.get("tools", []))

    async def call_tool(self, name: str, arguments: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        args = {k: v for k, v in (arguments or {}).items() if v is not None}
        start = time.perf_counter()
        try:
            result = await self._rpc("tools/call", {"name": name, "arguments": args})
            latency_ms = round((time.perf_counter() - start) * 1000.0, 2)

            is_error = bool(result.get("isError", False))
            content_blocks = result.get("content", [])
            text_out = ""
            for block in content_blocks:
                if block.get("type") == "text":
                    text_out = block.get("text", "")
                    break

            structured = result.get("structuredContent")
            parsed: Any = structured
            if parsed is None and text_out:
                try:
                    parsed = json.loads(text_out)
                except Exception:
                    parsed = {"text": text_out}

            if is_error:
                err_msg = text_out or "Tool execution failed"
                err_payload = parsed if isinstance(parsed, dict) else {"message": err_msg}
                if isinstance(err_payload, dict) and "message" in err_payload:
                    err_msg = str(err_payload["message"])
                self.traces.append({
                    "tool": name,
                    "arguments": args,
                    "status": "error",
                    "summary": err_msg[:200],
                    "latency_ms": latency_ms,
                    "result_preview": err_payload,
                })
                raise MCPToolError(err_msg, err_payload if isinstance(err_payload, dict) else None)

            status = "awaiting_confirmation" if name == "preview_order" else "completed"
            summary = self._summarize_result(name, parsed)
            self.traces.append({
                "tool": name,
                "arguments": args,
                "status": status,
                "summary": summary,
                "latency_ms": latency_ms,
                "result_preview": self._compact_preview(name, parsed),
            })
            return parsed if isinstance(parsed, dict) else {"data": parsed}
        except MCPToolError:
            raise
        except Exception as exc:
            latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
            self.traces.append({
                "tool": name,
                "arguments": args,
                "status": "error",
                "summary": str(exc)[:200],
                "latency_ms": latency_ms,
            })
            raise MCPToolError(str(exc)) from exc

    @staticmethod
    def _summarize_result(tool: str, data: Any) -> str:
        if not isinstance(data, dict):
            return "Completed"
        if tool == "search_restaurants":
            return f"Found {data.get('count', 0)} matching open restaurant(s)"
        if tool == "get_menu":
            return f"Loaded {data.get('dish_count', 0)} dish(es)"
        if tool == "add_to_cart":
            return f"Cart updated: {data.get('item_count', 0)} item(s), ₹{data.get('total', 0):.0f}"
        if tool == "view_cart":
            return f"{data.get('item_count', 0)} item(s), total ₹{data.get('total', 0):.0f}"
        if tool == "preview_order":
            return f"Awaiting confirmation · Total ₹{data.get('total', 0):.0f}"
        if tool == "place_order":
            return f"Order {data.get('order_id', '')} placed ({data.get('status', '')})"
        if tool == "track_order":
            return f"Order {data.get('order_id', '')}: {data.get('status', '')}"
        if tool == "cancel_order":
            return f"Order {data.get('order_id', '')} cancelled"
        return "Completed"

    @staticmethod
    def _compact_preview(tool: str, data: Any) -> Any:
        if not isinstance(data, dict):
            return None
        if tool == "search_restaurants":
            inner = data.get("restaurants", {})
            items = inner.get("content", []) if isinstance(inner, dict) else inner
            return {"count": data.get("count", 0), "top": [r.get("name") for r in (items or [])[:3]]}
        if tool == "preview_order":
            return {
                "confirmation_id": data.get("confirmation_id"),
                "total": data.get("total"),
                "requires_high_value_confirmation": data.get("requires_high_value_confirmation"),
            }
        if tool in ("add_to_cart", "view_cart"):
            return {"item_count": data.get("item_count"), "total": data.get("total")}
        if tool in ("place_order", "track_order", "cancel_order"):
            return {"order_id": data.get("order_id"), "status": data.get("status")}
        return None
