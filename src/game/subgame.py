"""One sub-game (a single pursuit): turn order, win checks, scoring.

Transport-agnostic: handed two *agent functions* (cop, thief), it drives the
plies and returns a :class:`SubGameResult`. Whether an agent function talks to a
remote MCP server, a local LLM, or a heuristic is irrelevant here.

Agent function contract::

    decide(observation: dict, opponent_message: str, history: list) -> dict
"""
from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .board import GameState, apply_action
from .observation import build_observation

AgentFn = Callable[[dict[str, Any], str, list[dict[str, Any]]], dict[str, Any]]


@dataclass
class SubGameResult:
    index: int
    winner: str            # "cop" or "thief"
    reason: str            # "capture" or "evaded"
    moves_used: int
    cop_score: int
    thief_score: int
    final_cop: tuple[int, int]
    final_thief: tuple[int, int]
    barriers: list[tuple[int, int]]
    transcript: list[dict[str, Any]] = field(default_factory=list)
    technical_loss: bool = False
    scored_role: str = ""  # which role this game counts toward the group total (§4.4)

    def group_points(self) -> int:
        """Points the group earns from this game, given its assigned role (§4.4)."""
        return self.cop_score if self.scored_role == "cop" else self.thief_score

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index, "winner": self.winner, "reason": self.reason,
            "moves_used": self.moves_used, "cop_score": self.cop_score,
            "thief_score": self.thief_score, "final_cop": list(self.final_cop),
            "final_thief": list(self.final_thief),
            "barriers": [list(b) for b in self.barriers],
            "technical_loss": self.technical_loss,
            "scored_role": self.scored_role,
            "group_points": self.group_points(),
        }


def random_start(rows: int, cols: int, rng: random.Random,
                 min_dist: int) -> tuple[tuple[int, int], tuple[int, int]]:
    """Place cop and thief at least ``min_dist`` apart (so they start unseen)."""
    cells = [(r, c) for r in range(rows) for c in range(cols)]
    for _ in range(500):
        cop, thief = rng.choice(cells), rng.choice(cells)
        if max(abs(cop[0] - thief[0]), abs(cop[1] - thief[1])) >= min_dist:
            return cop, thief
    return (0, 0), (rows - 1, cols - 1)


def run_sub_game(
    cfg: dict[str, Any], index: int, cop_agent: AgentFn, thief_agent: AgentFn,
    rng: random.Random, *,
    on_turn: Callable[[GameState, dict[str, Any]], None] | None = None,
) -> SubGameResult:
    """Run one sub-game (one pursuit) and return its result."""
    rows, cols = cfg["grid_size"]
    max_moves, allow_diag = cfg["max_moves"], cfg.get("allow_diagonal", True)
    vision, sc = cfg.get("vision_radius", 1), cfg["scoring"]
    full_obs = cfg.get("full_observability", False)
    cop_start, thief_start = random_start(rows, cols, rng, min_dist=max(2, vision + 1))
    state = GameState(rows=rows, cols=cols, cop=cop_start, thief=thief_start)
    barriers_remaining = cfg.get("max_barriers", 5)
    transcript: list[dict[str, Any]] = []
    history: list[dict[str, Any]] = []
    last_msg = {"cop": "", "thief": ""}

    def do_turn(actor: str) -> bool:
        """Run one ply; return True on capture."""
        nonlocal barriers_remaining
        agent = cop_agent if actor == "cop" else thief_agent
        opp = "thief" if actor == "cop" else "cop"
        obs = build_observation(state, actor, vision_radius=vision,
                                allow_diagonal=allow_diag,
                                barriers_remaining=barriers_remaining, max_moves=max_moves,
                                full_observability=full_obs)
        try:
            decision = agent(obs, last_msg[opp], history)
        except Exception as exc:  # noqa: BLE001 - never let an agent crash the series
            decision = {"action": "STAY", "message": f"(agent error: {exc})", "reasoning": "error"}
        action = decision.get("action", "STAY")
        result = apply_action(state, actor, action, allow_diagonal=allow_diag,
                              barriers_remaining=barriers_remaining)
        if result.ok and action.upper().strip() == "BARRIER":
            barriers_remaining -= 1
        last_msg[actor] = decision.get("message", "")
        turn_rec = {
            "move_index": state.move_count, "actor": actor, "action": action,
            "message": decision.get("message", ""), "reasoning": decision.get("reasoning", ""),
            "result": result.detail, "cop": list(state.cop), "thief": list(state.thief),
            "barriers": [list(b) for b in sorted(state.barriers)],
        }
        transcript.append(turn_rec)
        history.append({"actor": actor, "message": decision.get("message", "")})
        if on_turn:
            on_turn(state, turn_rec)
        return state.captured()

    winner: str | None = None
    for _ in range(max_moves):
        if do_turn("thief") or do_turn("cop"):  # thief moves first
            winner = "cop"
            break
        state.move_count += 1
    winner = winner or "thief"
    reason = "capture" if winner == "cop" else "evaded"
    cop_score, thief_score = ((sc["cop_win"], sc["thief_loss"]) if winner == "cop"
                              else (sc["cop_loss"], sc["thief_win"]))
    return SubGameResult(
        index=index, winner=winner, reason=reason,
        moves_used=state.move_count + (1 if reason == "capture" else 0),
        cop_score=cop_score, thief_score=thief_score,
        final_cop=state.cop, final_thief=state.thief,
        barriers=sorted(state.barriers), transcript=transcript,
    )
