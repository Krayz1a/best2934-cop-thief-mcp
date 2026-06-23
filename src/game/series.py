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
    """Run ``num_games`` sub-games and tally totals (deterministic from seed)."""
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
