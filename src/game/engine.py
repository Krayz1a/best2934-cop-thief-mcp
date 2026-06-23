"""Game rules engine: sub-games and full series.

The engine is transport-agnostic. It is handed two *agent functions* — one for
the cop, one for the thief — and it drives the turn order, applies actions,
checks win conditions and tallies the score. Whether an agent function talks to
a remote MCP server, a local LLM, or a heuristic is irrelevant here.

Agent function contract::

    decide(observation: dict, opponent_message: str, history: list) -> dict

returning at least ``{"action": "MOVE_NE", "message": "...", "reasoning": "..."}``.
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

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "winner": self.winner,
            "reason": self.reason,
            "moves_used": self.moves_used,
            "cop_score": self.cop_score,
            "thief_score": self.thief_score,
            "final_cop": list(self.final_cop),
            "final_thief": list(self.final_thief),
            "barriers": [list(b) for b in self.barriers],
            "technical_loss": self.technical_loss,
        }


def _random_start(rows: int, cols: int, rng: random.Random, min_dist: int) -> tuple[tuple[int, int], tuple[int, int]]:
    """Place cop and thief at least ``min_dist`` apart (so they start unseen)."""
    cells = [(r, c) for r in range(rows) for c in range(cols)]
    for _ in range(500):
        cop = rng.choice(cells)
        thief = rng.choice(cells)
        if max(abs(cop[0] - thief[0]), abs(cop[1] - thief[1])) >= min_dist:
            return cop, thief
    return (0, 0), (rows - 1, cols - 1)


def run_sub_game(
    cfg: dict[str, Any],
    index: int,
    cop_agent: AgentFn,
    thief_agent: AgentFn,
    rng: random.Random,
    *,
    on_turn: Callable[[GameState, dict[str, Any]], None] | None = None,
) -> SubGameResult:
    """Run one sub-game (one pursuit) and return its result."""
    rows, cols = cfg["grid_size"]
    max_moves = cfg["max_moves"]
    allow_diag = cfg.get("allow_diagonal", True)
    max_barriers = cfg.get("max_barriers", 5)
    vision = cfg.get("vision_radius", 1)
    sc = cfg["scoring"]

    cop_start, thief_start = _random_start(rows, cols, rng, min_dist=max(2, vision + 1))
    state = GameState(rows=rows, cols=cols, cop=cop_start, thief=thief_start)
    barriers_remaining = max_barriers

    transcript: list[dict[str, Any]] = []
    history: list[dict[str, Any]] = []      # shared running NL dialogue
    last_msg = {"cop": "", "thief": ""}

    winner: str | None = None
    reason = ""

    def do_turn(actor: str) -> bool:
        """Run one ply. Returns True if the game ended (capture)."""
        nonlocal barriers_remaining
        agent = cop_agent if actor == "cop" else thief_agent
        opp = "thief" if actor == "cop" else "cop"
        obs = build_observation(
            state, actor,
            vision_radius=vision, allow_diagonal=allow_diag,
            barriers_remaining=barriers_remaining, max_moves=max_moves,
        )
        try:
            decision = agent(obs, last_msg[opp], history)
        except Exception as exc:  # never let an agent crash the series
            decision = {"action": "STAY", "message": f"(agent error: {exc})", "reasoning": "error"}

        action = decision.get("action", "STAY")
        message = decision.get("message", "")
        reasoning = decision.get("reasoning", "")
        result = apply_action(
            state, actor, action,
            allow_diagonal=allow_diag, barriers_remaining=barriers_remaining,
        )
        if result.ok and action.upper().startswith("BARRIER_"):
            barriers_remaining -= 1

        last_msg[actor] = message
        turn_rec = {
            "move_index": state.move_count,
            "actor": actor,
            "action": action,
            "message": message,
            "reasoning": reasoning,
            "result": result.detail,
            "cop": list(state.cop),
            "thief": list(state.thief),
            "barriers": [list(b) for b in sorted(state.barriers)],
        }
        transcript.append(turn_rec)
        history.append({"actor": actor, "message": message})
        if on_turn:
            on_turn(state, turn_rec)
        return state.captured()

    for _ in range(max_moves):
        if do_turn("thief"):          # thief moves first
            winner, reason = "cop", "capture"
            break
        if do_turn("cop"):
            winner, reason = "cop", "capture"
            break
        state.move_count += 1

    if winner is None:
        winner, reason = "thief", "evaded"

    if winner == "cop":
        cop_score, thief_score = sc["cop_win"], sc["thief_loss"]
    else:
        cop_score, thief_score = sc["cop_loss"], sc["thief_win"]

    return SubGameResult(
        index=index,
        winner=winner,
        reason=reason,
        moves_used=state.move_count + (1 if reason == "capture" else 0),
        cop_score=cop_score,
        thief_score=thief_score,
        final_cop=state.cop,
        final_thief=state.thief,
        barriers=sorted(state.barriers),
        transcript=transcript,
    )


@dataclass
class SeriesResult:
    sub_games: list[SubGameResult]
    totals: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return {
            "sub_games": [g.to_dict() for g in self.sub_games],
            "totals": self.totals,
        }


def run_series(
    cfg: dict[str, Any],
    cop_agent: AgentFn,
    thief_agent: AgentFn,
    *,
    on_turn: Callable[[GameState, dict[str, Any]], None] | None = None,
    on_subgame: Callable[[SubGameResult], None] | None = None,
) -> SeriesResult:
    """Run the full series of ``num_games`` sub-games and tally totals."""
    rng = random.Random(cfg.get("seed", 42))
    results: list[SubGameResult] = []
    cop_total = thief_total = 0
    for i in range(cfg["num_games"]):
        res = run_sub_game(cfg, i, cop_agent, thief_agent, rng, on_turn=on_turn)
        results.append(res)
        cop_total += res.cop_score
        thief_total += res.thief_score
        if on_subgame:
            on_subgame(res)
    return SeriesResult(sub_games=results, totals={"cop": cop_total, "thief": thief_total})
