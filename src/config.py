"""Central configuration loader.

Hard-coding of game parameters is forbidden (assignment §10): every tunable
lives in ``config.json``. This module loads that file and exposes it as a plain
dict plus a couple of typed helpers. No third-party dependency (pure stdlib),
so it runs anywhere Python 3.9+ is available.
"""
from __future__ import annotations

import json
import os
from typing import Any

_DEFAULT_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.json"
)


def load_config(path: str | None = None) -> dict[str, Any]:
    """Load and lightly validate the JSON configuration file."""
    path = path or os.environ.get("HW6_CONFIG", _DEFAULT_PATH)
    with open(path, encoding="utf-8") as fh:
        cfg = json.load(fh)

    # Minimal sanity checks so a typo fails loudly rather than mid-game.
    grid = cfg.get("grid_size", [5, 5])
    if not (isinstance(grid, list) and len(grid) == 2 and all(isinstance(x, int) and x > 0 for x in grid)):
        raise ValueError(f"grid_size must be [rows, cols] of positive ints, got {grid!r}")
    if cfg.get("num_games", 6) <= 0:
        raise ValueError("num_games must be positive")
    if cfg.get("max_moves", 25) <= 0:
        raise ValueError("max_moves must be positive")
    for key in ("cop_win", "thief_win", "cop_loss", "thief_loss"):
        if key not in cfg.get("scoring", {}):
            raise ValueError(f"scoring.{key} missing from config")
    return cfg


if __name__ == "__main__":  # pragma: no cover - manual smoke test
    print(json.dumps(load_config(), indent=2))
