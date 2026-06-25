"""FastMCP server exposing the §12 inter-group ``mcp-pursuit/1.0`` tool surface.

Each group hosts its own cop + thief server (the spec's 4-URL model); the other
group's orchestrator drives the match by calling these six tools. The heavy
lifting lives in :class:`src.mcp.pursuit_state.PursuitGame` so this module is a
thin transport adapter.

Run::

    uv run python -m src.mcp.pursuit_server --role cop --port 9101
    uv run python -m src.mcp.pursuit_server --role thief --port 9102

Auth is enforced at the ngrok edge with a bearer traffic-policy (§5.2,
``docs/DEPLOYMENT.md``), so the bare server stays simple.
"""
from __future__ import annotations

import argparse
from typing import Any

from fastmcp import FastMCP

from ..config import load_config
from .pursuit_state import PursuitGame

mcp = FastMCP("mcp-pursuit")
_GAMES: dict[str, PursuitGame] = {}
_CFG: dict[str, Any] = {}


def _game(sub_game_id: str) -> PursuitGame:
    if sub_game_id not in _GAMES:
        raise ValueError(sub_game_id)  # mirrors gal-roy1's KeyError-style fault
    return _GAMES[sub_game_id]


@mcp.tool
def start_subgame(sub_game_id: str, role: str, cop_row: int, cop_col: int,
                  thief_row: int, thief_col: int) -> dict[str, Any]:
    """Provision a fresh sub-game for the assigned role + start positions."""
    _GAMES[sub_game_id] = PursuitGame(_CFG, role, (cop_row, cop_col),
                                      (thief_row, thief_col))
    return {"ok": True}


@mcp.tool
def observe(sub_game_id: str) -> dict[str, Any]:
    """Return this agent's view (own + opponent position, turn, finished)."""
    return _game(sub_game_id).observe()


@mcp.tool
def play_turn(sub_game_id: str) -> dict[str, Any]:
    """Apply this agent's move; return the NL message + whether the game ended."""
    return _game(sub_game_id).play_turn()


@mcp.tool
def deliver_message(sub_game_id: str, sender_role: str, text: str) -> dict[str, Any]:
    """Receive the opponent's natural-language move and update the replica."""
    return _game(sub_game_id).deliver_message(sender_role, text)


@mcp.tool
def verify_position(sub_game_id: str, board_hash: str) -> dict[str, Any]:
    """Reconcile replicas by comparing state hashes."""
    return _game(sub_game_id).verify_position(board_hash)


@mcp.tool
def result(sub_game_id: str) -> dict[str, Any]:
    """Return the finished sub-game's outcome and Table-1 scores."""
    return _game(sub_game_id).result()


@mcp.tool
def group_meta() -> dict[str, Any]:
    """Return this group's §9.2 metadata so peers fetch it over MCP.

    Lets the other group's orchestrator pull our identity/URLs live instead of
    hard-coding the peer in config (which goes stale on a rename). All values
    come from ``config/setup.json`` — names only, never student IDs (PII).
    """
    return {
        "name": _CFG.get("group_name", ""),
        "github_repo": _CFG.get("github_repo", ""),
        "cop_url": _CFG.get("cop_mcp_url", ""),
        "thief_url": _CFG.get("thief_mcp_url", ""),
        "students": list(_CFG.get("students", [])),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", choices=["cop", "thief"], default="cop")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=9101)
    ap.add_argument("--config", default=None)
    ap.add_argument("--play-to-lose", action="store_true",
                    help="§12 cooperatively-planned concede: genuinely lose the decisive series")
    args = ap.parse_args()
    global _CFG
    _CFG = load_config(args.config)
    pursuit = _CFG.get("pursuit", {})
    _CFG["cop_policy"] = pursuit.get("cop_policy", "optimal")  # host our strongest cop
    _CFG["relax_verify"] = pursuit.get("relax_verify", True)   # §12 interop: trust move relay
    # §12 only: concede every ply (real legal moves) so totals come out decisive.
    _CFG["play_to_lose"] = args.play_to_lose or pursuit.get("play_to_lose", False)
    mcp.run(transport="http", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
