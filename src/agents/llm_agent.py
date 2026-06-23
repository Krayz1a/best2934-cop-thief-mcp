"""LLM-backed policy. Falls back to the heuristic on any failure."""
from __future__ import annotations

import json
import re
from typing import Any

from .belief import BaseAgent
from .heuristic import HeuristicAgent
from .llm import LLMClient, LLMError

SYSTEM_PROMPT = """\
You are an autonomous agent playing a pursuit game on an {rows}x{cols} grid as the {role}.
Rules:
- The COP tries to land on the THIEF's exact cell (capture). The THIEF tries to
  survive {max_moves} moves without being caught.
- You move one step per turn in any of 8 directions (N,NE,E,SE,S,SW,W,NW) or STAY.
- The COP may instead place a barrier on its OWN current cell with BARRIER; that
  cell becomes impassable to both players (the COP can step off it next turn).
- Observation is PARTIAL: you only see the opponent within your vision radius.
  Otherwise you must infer their location from their messages, which MAY be
  deceptive. You communicate back in free natural language.

Respond with ONLY a JSON object, no other text:
{{"message": "<one short natural-language line to your opponent>",
  "action": "<MOVE_DIR | STAY | BARRIER>",
  "reasoning": "<one short private line>"}}
The action MUST be chosen from the legal actions provided."""


class LLMAgent(BaseAgent):
    """Drives decisions through an LLM; degrades to the heuristic so a series
    never stalls when the model is unreachable or returns junk."""

    def __init__(self, role, cfg, llm: LLMClient, rng=None):
        super().__init__(role, cfg, rng)
        self.llm = llm
        self._fallback = HeuristicAgent(role, cfg, self.rng)

    def __call__(self, obs, opponent_message, history) -> dict[str, Any]:
        self._update_belief(obs, opponent_message)  # keep belief warm either way
        if not self.llm.usable:
            return self._fallback(obs, opponent_message, history)
        legal = self._legal_actions(obs)
        system = SYSTEM_PROMPT.format(
            rows=obs["grid_size"][0], cols=obs["grid_size"][1],
            role=self.role, max_moves=obs["max_moves"])
        user = json.dumps({
            "your_observation": obs,
            "opponents_last_message": opponent_message,
            "recent_dialogue": history[-6:],
            "legal_actions": legal,
            "estimated_opponent_cell": list(self.belief) if self.belief else None,
        }, indent=2)
        try:
            decision = self._parse(self.llm.complete(system, user), legal)
            if decision is not None:
                return decision
        except LLMError:
            pass
        return self._fallback(obs, opponent_message, history)

    def _legal_actions(self, obs) -> list[str]:
        # Present the same MOVE_<DIR> / STAY / BARRIER vocabulary the prompt
        # describes (legal_moves holds bare direction tokens incl. STAY).
        legal = ["STAY" if d == "STAY" else f"MOVE_{d}" for d in obs["legal_moves"]]
        if self.role == "cop" and obs.get("can_place_barrier"):
            legal.append("BARRIER")
        return legal

    @staticmethod
    def _parse(raw: str, legal: list[str]) -> dict[str, Any] | None:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if not m:
            return None
        try:
            obj = json.loads(m.group(0))
        except json.JSONDecodeError:
            return None
        action = str(obj.get("action", "STAY")).upper().strip()
        if action not in {a.upper() for a in legal} and action != "STAY":
            action = "STAY"  # coerce illegal model output
        return {
            "action": action,
            "message": str(obj.get("message", "")),
            "reasoning": str(obj.get("reasoning", "")),
        }
