"""Provably-optimal cornering cop (full information).

Plays the minimax-optimal pursuit move (precomputed by ``pursuit_solver``)
whenever it knows the thief's cell, and falls back to the heuristic search when
the thief is unseen. With full observability the table move is used every turn,
so capture is guaranteed (the king-grid is cop-win) within the move budget.
"""
from __future__ import annotations

from typing import Any

from .heuristic import HeuristicAgent
from .pursuit_solver import solve_pursuit


class OptimalCopAgent(HeuristicAgent):
    def __init__(self, cfg: dict[str, Any], rng=None):
        super().__init__("cop", cfg, rng)
        self._key = None
        self._best: dict = {}

    def _ensure_table(self, rows: int, cols: int, allow_diag: bool) -> None:
        key = (rows, cols, allow_diag)
        if key != self._key:
            self._best, _max_plies, _solved = solve_pursuit(rows, cols, allow_diag)
            self._key = key

    def __call__(self, obs, opponent_message, history) -> dict[str, Any]:
        self._update_belief(obs, opponent_message)
        rows, cols = obs["grid_size"]
        self._ensure_table(rows, cols, self.cfg.get("allow_diagonal", True))
        me = tuple(obs["self_position"])
        if obs["opponent_visible"] and obs["opponent_position"] is not None:
            thief = tuple(obs["opponent_position"])
            direction = self._best.get((me, thief))
            if direction:
                action = "STAY" if direction == "STAY" else f"MOVE_{direction}"
                return {
                    "action": action,
                    "message": f"I see you at {list(thief)} — optimal pursuit, no escape.",
                    "reasoning": "minimax-optimal cornering move",
                }
        # Thief not in sight: revert to the heuristic search to re-localise.
        return super().__call__(obs, opponent_message, history)
