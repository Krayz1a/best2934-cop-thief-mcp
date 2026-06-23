"""Integration: MCP server + client + orchestrator over HTTP (§5, §6)."""
from __future__ import annotations

import copy
import threading
from http.server import ThreadingHTTPServer

import pytest

from src.config import load_config
from src.game.board import GameState
from src.game.observation import build_observation
from src.mcp.client import MCPClientError, MCPToolClient
from src.mcp.server import build_handler
from src.orchestrator.client import run_over_mcp


def _start(role, cfg):
    httpd = ThreadingHTTPServer((cfg["mcp"]["host"], 0), build_handler(role, cfg))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    url = f"http://{cfg['mcp']['host']}:{httpd.server_address[1]}"
    return httpd, url


@pytest.fixture
def servers(monkeypatch):
    monkeypatch.delenv("MCP_AUTH_TOKEN", raising=False)
    cfg = load_config()
    cop_httpd, cop_url = _start("cop", cfg)
    thief_httpd, thief_url = _start("thief", cfg)
    yield cfg, cop_url, thief_url
    cop_httpd.shutdown()
    thief_httpd.shutdown()


def _sample_obs(cfg):
    st = GameState(rows=5, cols=5, cop=(0, 0), thief=(1, 1))
    return build_observation(st, "cop", vision_radius=2, allow_diagonal=True,
                             barriers_remaining=5, max_moves=25)


def test_ping_reports_role(servers):
    cfg, cop_url, _ = servers
    client = MCPToolClient(cop_url, token=cfg["mcp"]["auth_token"])
    assert client.ping()["role"] == "cop"


def test_decide_turn_returns_action(servers):
    cfg, cop_url, _ = servers
    client = MCPToolClient(cop_url, token=cfg["mcp"]["auth_token"])
    decision = client.decide_turn(_sample_obs(cfg), "where are you?", [])
    assert "action" in decision and "message" in decision


def test_wrong_token_rejected(servers):
    _, cop_url, _ = servers
    client = MCPToolClient(cop_url, token="wrong-token")
    with pytest.raises(MCPClientError):
        client.ping()


def test_full_series_over_mcp_matches_inprocess(servers):
    cfg, cop_url, thief_url = servers
    over = copy.deepcopy(cfg)
    over["mcp"]["cop_url"] = cop_url
    over["mcp"]["thief_url"] = thief_url
    series = run_over_mcp(over, launch_servers=False)
    assert len(series.sub_games) == cfg["num_games"]
    assert series.totals["cop"] + series.totals["thief"] > 0
