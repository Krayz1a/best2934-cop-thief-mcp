"""A full series of sub-games and the accumulated score."""
from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .board import GameState
from .subgame import AgentFn, SubGameResult, run_sub_game


@dataclass
class SeriesResult:
    sub_games: list[SubGameResult]
    totals: dict[str, int]

    @property
    def group_total(self) -> int:
        """The group's overall series score (cop-role + thief-role points, ≤90)."""
        return self.totals["cop"] + self.totals["thief"]

    def to_dict(self) -> dict[str, Any]:
        return {
            "sub_games": [g.to_dict() for g in self.sub_games],
            "totals": self.totals,
        }


def run_series(
    cfg: dict[str, Any], cop_agent: AgentFn, thief_agent: AgentFn, *,
    on_turn: Callable[[GameState, dict[str, Any]], None] | None = None,
    on_subgame: Callable[[SubGameResult], None] | None = None,
) -> SeriesResult:
    """Run ``num_games`` sub-games and tally the group score (deterministic from seed).

    Per assignment §4.4 a complete game splits the series by role: the group is
    scored as the **cop** in the first half and as the **thief** in the second
    half. ``totals.cop`` sums only the cop-role games (≤3×20) and ``totals.thief``
    only the thief-role games (≤3×10), so the group total is capped at 90.
    """
    rng = random.Random(cfg.get("seed", 42))
    results: list[SubGameResult] = []
    n = cfg["num_games"]
    cop_games = n // 2  # first half scored as cop, remainder as thief
    cop_total = thief_total = 0
    for i in range(n):
        res = run_sub_game(cfg, i, cop_agent, thief_agent, rng, on_turn=on_turn)
        res.scored_role = "cop" if i < cop_games else "thief"
        results.append(res)
        if res.scored_role == "cop":
            cop_total += res.cop_score
        else:
            thief_total += res.thief_score
        if on_subgame:
            on_subgame(res)
    return SeriesResult(sub_games=results, totals={"cop": cop_total, "thief": thief_total})
