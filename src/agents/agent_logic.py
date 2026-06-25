"""Agent factory + backward-compatible re-exports.

The decision logic is split across small modules to keep every file under the
150-line cap (§3.2):
  * ``belief``     — parsing helpers + ``BaseAgent`` (belief tracking).
  * ``heuristic``  — ``HeuristicAgent`` (rule-based cop/thief policy).
  * ``llm_agent``  — ``LLMAgent`` (LLM-backed policy + prompt).

This module exposes them under their historical import path and provides the
``make_agent`` factory used by the orchestrator and the MCP servers.
"""
from __future__ import annotations

import random
from typing import Any

from .belief import BaseAgent
from .heuristic import HeuristicAgent
from .llm import LLMClient
from .llm_agent import LLMAgent

__all__ = ["BaseAgent", "HeuristicAgent", "LLMAgent", "make_agent"]


def make_agent(role: str, cfg: dict[str, Any], rng: random.Random | None = None) -> BaseAgent:
    """Pick an agent for ``role`` based on config.

    A cop with ``cop_policy == "optimal"`` uses the provably-optimal cornering
    solver; otherwise the LLM or heuristic policy is chosen per ``cfg['llm']``.

    When ``cfg['play_to_lose']`` is set (only the §12 ``--play-to-lose`` server
    sets it), both roles use the concede policy so the hosting group genuinely
    loses the cooperatively-planned decisive series; the §9.1 game never sets it.
    """
    if cfg.get("play_to_lose"):
        from .concede import ConcedeAgent
        return ConcedeAgent(role, cfg, rng)
    if role == "cop" and cfg.get("cop_policy") == "optimal":
        from .optimal_cop import OptimalCopAgent
        return OptimalCopAgent(cfg, rng)
    llm_cfg = cfg.get("llm", {})
    if llm_cfg.get("provider", "heuristic") == "heuristic":
        return HeuristicAgent(role, cfg, rng)
    return LLMAgent(role, cfg, LLMClient(llm_cfg), rng)
