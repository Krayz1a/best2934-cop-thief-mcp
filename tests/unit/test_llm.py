"""LLM provider client (§7) — non-network branches + fast-failing network path."""
from __future__ import annotations

import pytest

from src.agents.llm import LLMClient, LLMError
from src.shared.gatekeeper import ApiGatekeeper

_NO_RETRY = {"requests_per_minute": 99, "concurrent_max": 1,
             "max_retries": 0, "retry_after_seconds": 0, "queue_max_depth": 10}


def _client(provider, monkeypatch, key=None):
    if key is not None:
        monkeypatch.setenv("ANTHROPIC_API_KEY", key)
    else:
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    cfg = {"provider": provider, "anthropic_base_url": "http://127.0.0.1:1",
           "ollama_base_url": "http://127.0.0.1:1", "request_timeout": 1}
    return LLMClient(cfg, gatekeeper=ApiGatekeeper(_NO_RETRY))


def test_usable_property(monkeypatch):
    assert _client("anthropic", monkeypatch, key="sk-x").usable is True
    assert _client("anthropic", monkeypatch).usable is False
    assert _client("ollama", monkeypatch).usable is True
    assert _client("heuristic", monkeypatch).usable is False


def test_heuristic_complete_raises(monkeypatch):
    with pytest.raises(LLMError):
        _client("heuristic", monkeypatch).complete("sys", "user")


def test_anthropic_without_key_raises(monkeypatch):
    with pytest.raises(LLMError):
        _client("anthropic", monkeypatch).complete("sys", "user")


def test_anthropic_network_failure_is_llmerror(monkeypatch):
    c = _client("anthropic", monkeypatch, key="sk-x")
    with pytest.raises(LLMError):
        c.complete("sys", "user")  # connection refused -> LLMError


def test_ollama_network_failure_is_llmerror(monkeypatch):
    c = _client("ollama", monkeypatch)
    monkeypatch.setenv("OLLAMA_AUTH_TOKEN", "tok")  # exercise the bearer branch
    with pytest.raises(LLMError):
        c.complete("sys", "user")


def test_build_gatekeeper_from_real_config(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    c = LLMClient({"provider": "anthropic"})  # no gatekeeper passed -> builds one
    assert c.gatekeeper.rpm > 0


def test_anthropic_oauth_token_uses_bearer(monkeypatch):
    # With only ANTHROPIC_AUTH_TOKEN set, anthropic is usable (subscription path).
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "sk-ant-oat-xyz")
    c = _client_raw("anthropic")
    assert c.usable is True
    with pytest.raises(LLMError):  # unreachable host -> network error (auth still built)
        c.complete("sys", "user")


def test_agent_sdk_usable(monkeypatch):
    c = _client_raw("agent_sdk")
    monkeypatch.setattr("src.agents.llm.shutil.which", lambda _name: "/usr/bin/claude")
    assert c.usable is True
    monkeypatch.setattr("src.agents.llm.shutil.which", lambda _name: None)
    assert c.usable is False


def test_agent_sdk_complete_and_error(monkeypatch):
    c = _client_raw("agent_sdk")

    class _OK:
        returncode = 0
        stdout = '{"action":"MOVE_E"}'
        stderr = ""

    monkeypatch.setattr("src.agents.llm.subprocess.run", lambda *a, **k: _OK())
    assert c.complete("sys", "user") == '{"action":"MOVE_E"}'

    class _Fail:
        returncode = 1
        stdout = ""
        stderr = "boom"

    monkeypatch.setattr("src.agents.llm.subprocess.run", lambda *a, **k: _Fail())
    with pytest.raises(LLMError):
        c.complete("sys", "user")


def _client_raw(provider):
    cfg = {"provider": provider, "anthropic_base_url": "http://127.0.0.1:1", "request_timeout": 1}
    return LLMClient(cfg, gatekeeper=ApiGatekeeper(_NO_RETRY))
