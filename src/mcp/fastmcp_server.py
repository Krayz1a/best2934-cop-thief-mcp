"""Protocol-compliant MCP server built on FastMCP (production / cloud path).

This is the implementation referenced by assignment §5 (FastMCP) and §6/§7
(deploy each agent's MCP server to the cloud, e.g. Prefect Cloud, behind token
auth). It requires the cloud extra (``uv sync --extra cloud``); the
dependency-free ``server.py`` is provided for environments where packages
cannot be installed.

Each agent role runs as its own FastMCP server exposing a ``decide_turn`` tool.
Run::

    uv run python -m src.mcp.fastmcp_server --role cop --port 8801
    uv run python -m src.mcp.fastmcp_server --role thief --port 8802

Expose the two public URLs (one per role) and protect them with a bearer token
as required by §5.2.
"""
from __future__ import annotations

import argparse
from typing import Any

from ..agents.agent_logic import make_agent
from ..config import load_config


def build_server(role: str, cfg: dict[str, Any]):
    try:
        from fastmcp import FastMCP
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise SystemExit(
            "FastMCP is not installed. Either `uv add fastmcp` or use the "
            f"stdlib server: uv run python -m src.mcp.server --role {role}"
        ) from exc

    agent = make_agent(role, cfg)
    mcp = FastMCP(name=f"{role}-agent")

    @mcp.tool()
    def decide_turn(observation: dict[str, Any],
                    opponent_message: str = "",
                    history: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """Decide this agent's next action and natural-language reply.

        observation: the agent's partial view of the board.
        opponent_message: the opponent's last natural-language message.
        history: recent dialogue (list of {actor, message}).
        """
        return agent(observation, opponent_message, history or [])

    @mcp.tool()
    def ping() -> dict[str, Any]:
        """Health / identity probe."""
        return {"role": role, "ok": True}

    return mcp


def main(argv=None):
    ap = argparse.ArgumentParser(description="FastMCP agent server")
    ap.add_argument("--role", required=True, choices=["cop", "thief"])
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--config", default=None)
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    mcp = cfg.get("mcp", {})
    port = args.port or (mcp.get("cop_port") if args.role == "cop" else mcp.get("thief_port"))
    server = build_server(args.role, cfg)
    # FastMCP exposes a streamable-HTTP transport suitable for cloud hosting.
    server.run(transport="http", host=args.host, port=port)


if __name__ == "__main__":
    main()
