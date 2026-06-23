"""JSON-RPC client for the MCP-style agent servers (stdlib only).

The orchestrator uses this to call ``decide_turn`` on a remote cop/thief server
exactly the way an MCP client issues a tool call to an MCP server.
"""
from __future__ import annotations

import itertools
import json
import urllib.error
import urllib.request
from typing import Any


class MCPClientError(RuntimeError):
    pass


class MCPToolClient:
    def __init__(self, url: str, token: str = "", timeout: int = 60):
        self.url = url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self._ids = itertools.count(1)

    def _call(self, method: str, params: dict[str, Any]) -> Any:
        payload = json.dumps({
            "jsonrpc": "2.0",
            "id": next(self._ids),
            "method": method,
            "params": params,
        }).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(self.url, data=payload, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise MCPClientError(f"HTTP {exc.code}: {exc.read().decode('utf-8','replace')}") from exc
        except urllib.error.URLError as exc:
            raise MCPClientError(f"connection error to {self.url}: {exc}") from exc
        if "error" in data:
            raise MCPClientError(str(data["error"]))
        return data.get("result")

    def ping(self) -> dict[str, Any]:
        return self._call("ping", {})

    def decide_turn(self, observation: dict[str, Any], opponent_message: str,
                    history: list[dict[str, Any]]) -> dict[str, Any]:
        return self._call("decide_turn", {
            "observation": observation,
            "opponent_message": opponent_message,
            "history": history,
        })

    def as_agent_fn(self):
        """Adapt this remote tool into the engine's agent-function contract."""
        def fn(obs, opponent_message, history):
            return self.decide_turn(obs, opponent_message, history)
        return fn
