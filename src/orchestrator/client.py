"""Orchestrator: the MCP *client* that drives a full series end to end.

Two execution modes:

* ``inprocess`` — agents are instantiated in this process. Fastest; good for
  unit tests and quick runs. Still routes every decision through the same agent
  logic the servers use.
* ``http`` — launches the two independent MCP servers (cop + thief) on separate
  ports and talks to them over JSON-RPC, exactly as the assignment's
  client/server architecture prescribes. This is the default for ``run_local``.

The orchestrator itself never decides a move — it only relays observations to
each agent's MCP server and applies the returned action (§3: fully autonomous,
no manual intervention).
"""
from __future__ import annotations

import subprocess
import sys
import time
from typing import Any

from ..agents.agent_logic import make_agent
from ..game.engine import SeriesResult, run_series
from ..mcp.client import MCPClientError, MCPToolClient


def run_inprocess(cfg: dict[str, Any], **kwargs) -> SeriesResult:
    cop = make_agent("cop", cfg)
    thief = make_agent("thief", cfg)
    return run_series(cfg, cop, thief, **kwargs)


def _wait_ready(client: MCPToolClient, retries: int = 50, delay: float = 0.1) -> None:
    last = None
    for _ in range(retries):
        try:
            client.ping()
            return
        except MCPClientError as exc:  # server not up yet
            last = exc
            time.sleep(delay)
    raise RuntimeError(f"MCP server at {client.url} never became ready: {last}")


def run_over_mcp(
    cfg: dict[str, Any],
    *,
    launch_servers: bool = True,
    **kwargs,
) -> SeriesResult:
    """Run the series with each agent behind its own MCP server.

    If ``launch_servers`` is True the two stdlib servers are spawned as
    subprocesses and torn down at the end; otherwise the orchestrator assumes
    they are already running (e.g. deployed in the cloud) at the configured URLs.
    """
    mcp = cfg["mcp"]
    token = mcp.get("auth_token", "")
    cop_url = mcp.get("cop_url", f"http://{mcp['host']}:{mcp['cop_port']}")
    thief_url = mcp.get("thief_url", f"http://{mcp['host']}:{mcp['thief_port']}")

    procs: list[subprocess.Popen] = []
    try:
        if launch_servers:
            for role, port in (("cop", mcp["cop_port"]), ("thief", mcp["thief_port"])):
                p = subprocess.Popen(
                    [sys.executable, "-m", "src.mcp.server",
                     "--role", role, "--host", mcp["host"], "--port", str(port)],
                    stdout=subprocess.DEVNULL,
                )
                procs.append(p)

        cop_client = MCPToolClient(cop_url, token=token, timeout=cfg["llm"].get("request_timeout", 60))
        thief_client = MCPToolClient(thief_url, token=token, timeout=cfg["llm"].get("request_timeout", 60))
        _wait_ready(cop_client)
        _wait_ready(thief_client)

        ident_cop = cop_client.ping()
        ident_thief = thief_client.ping()
        print(f"[orchestrator] cop server  -> {cop_url}  {ident_cop}")
        print(f"[orchestrator] thief server-> {thief_url}  {ident_thief}")

        return run_series(cfg, cop_client.as_agent_fn(), thief_client.as_agent_fn(), **kwargs)
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
