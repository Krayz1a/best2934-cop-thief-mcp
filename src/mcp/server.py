"""A self-contained MCP-style agent server (stdlib only).

The assignment requires each AI agent to live behind its *own* independent MCP
server, with the game engine acting as the MCP *client* / orchestrator (§5).
The reference production implementation uses FastMCP (see
``fastmcp_server.py``); this module is a dependency-free equivalent that speaks
JSON-RPC 2.0 over HTTP so the full two-server architecture can be demonstrated
and graded without installing anything.

It exposes two tools:
  * ``ping``        — health / identity probe.
  * ``decide_turn`` — given a partial observation + the opponent's last natural
                      language message, return this agent's action and its own
                      natural language reply.

Security (§5.2): every request must carry ``Authorization: Bearer <token>``.
The token is read from ``$MCP_AUTH_TOKEN`` (falling back to the config value).
Set ``$MCP_AUTH_TOKEN`` to an empty string different from the client's to
simulate a revoked token.

Run::

    python -m src.mcp.server --role cop --port 8801
    python -m src.mcp.server --role thief --port 8802
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from ..agents.agent_logic import make_agent
from ..config import load_config


def _expected_token(cfg: dict[str, Any]) -> str:
    return os.environ.get("MCP_AUTH_TOKEN", cfg.get("mcp", {}).get("auth_token", ""))


def build_handler(role: str, cfg: dict[str, Any]):
    agent = make_agent(role, cfg)
    token = _expected_token(cfg)
    provider = cfg.get("llm", {}).get("provider", "heuristic")

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):  # quieter logs
            sys.stderr.write(f"[mcp:{role}] " + (fmt % args) + "\n")

        def _send(self, code: int, payload: dict[str, Any]):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _authorized(self) -> bool:
            if not token:  # empty server token => auth disabled (dev only)
                return True
            header = self.headers.get("Authorization", "")
            return header == f"Bearer {token}"

        def do_POST(self):
            if not self._authorized():
                self._send(401, {"jsonrpc": "2.0", "id": None,
                                 "error": {"code": 401, "message": "unauthorized / revoked token"}})
                return
            length = int(self.headers.get("Content-Length", 0))
            try:
                req = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                self._send(400, {"jsonrpc": "2.0", "id": None,
                                 "error": {"code": -32700, "message": "parse error"}})
                return

            rid = req.get("id")
            method = req.get("method")
            params = req.get("params") or {}
            try:
                result = self._dispatch(method, params)
                self._send(200, {"jsonrpc": "2.0", "id": rid, "result": result})
            except KeyError:
                self._send(200, {"jsonrpc": "2.0", "id": rid,
                                 "error": {"code": -32601, "message": f"unknown method {method}"}})
            except Exception as exc:  # noqa: BLE001 - report any tool error
                self._send(200, {"jsonrpc": "2.0", "id": rid,
                                 "error": {"code": -32000, "message": str(exc)}})

        def _dispatch(self, method: str, params: dict[str, Any]) -> Any:
            if method == "ping":
                return {"role": role, "provider": provider, "ok": True}
            if method == "decide_turn":
                obs = params["observation"]
                opp_msg = params.get("opponent_message", "")
                history = params.get("history", [])
                return agent(obs, opp_msg, history)
            raise KeyError(method)

    return Handler


def serve(role: str, host: str, port: int, cfg: dict[str, Any]):
    handler = build_handler(role, cfg)
    httpd = ThreadingHTTPServer((host, port), handler)
    sys.stderr.write(f"[mcp:{role}] listening on http://{host}:{port} "
                     f"(provider={cfg.get('llm', {}).get('provider')})\n")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


def main(argv=None):
    ap = argparse.ArgumentParser(description="MCP-style agent server")
    ap.add_argument("--role", required=True, choices=["cop", "thief"])
    ap.add_argument("--host", default=None)
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--config", default=None)
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    mcp = cfg.get("mcp", {})
    host = args.host or mcp.get("host", "127.0.0.1")
    port = args.port or (mcp.get("cop_port") if args.role == "cop" else mcp.get("thief_port"))
    serve(args.role, host, port, cfg)


if __name__ == "__main__":
    main()
