"""Game engine facade — backward-compatible re-exports.

The engine is split to keep each file under the 150-line cap (§3.2):
  * ``subgame`` — one pursuit (turn order, win checks, scoring).
  * ``series``  — a full series and the accumulated score.

Existing imports (``from ..game.engine import run_series`` etc.) keep working.
"""
from __future__ import annotations

from .series import SeriesResult, run_series
from .subgame import AgentFn, SubGameResult, random_start, run_sub_game

__all__ = [
    "AgentFn", "SubGameResult", "SeriesResult",
    "run_sub_game", "run_series", "random_start",
]
