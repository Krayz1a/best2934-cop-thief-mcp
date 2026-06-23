"""Central configuration loader (assignment §7.2, §7.3).

Hard-coding of game parameters is forbidden: every tunable lives in
``config/setup.json`` and rate limits in ``config/rate_limits.json``. This module
loads them, validates the schema and the version, and returns plain dicts. Pure
stdlib, so it runs anywhere Python 3.10+ is available.
"""
from __future__ import annotations

import json
import os
from typing import Any

from .constants import RATE_LIMITS_CONFIG, SETUP_CONFIG
from .shared.version import check_config_version


def _read_json(path: str) -> dict[str, Any]:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load_config(path: str | None = None) -> dict[str, Any]:
    """Load and validate the main configuration file."""
    path = path or os.environ.get("HW6_CONFIG", SETUP_CONFIG)
    cfg = _read_json(path)
    check_config_version(cfg)  # §8.1 startup version validation
    _validate(cfg)
    return cfg


def load_rate_limits(path: str | None = None) -> dict[str, Any]:
    """Load the API rate-limit configuration (§5.2)."""
    path = path or os.environ.get("HW6_RATE_LIMITS", RATE_LIMITS_CONFIG)
    return _read_json(path)


def _validate(cfg: dict[str, Any]) -> None:
    """Fail loudly on a malformed config rather than mid-game."""
    grid = cfg.get("grid_size", [5, 5])
    if not (isinstance(grid, list) and len(grid) == 2
            and all(isinstance(x, int) and x > 0 for x in grid)):
        raise ValueError(f"grid_size must be [rows, cols] of positive ints, got {grid!r}")
    if cfg.get("num_games", 6) <= 0:
        raise ValueError("num_games must be positive")
    if cfg.get("max_moves", 25) <= 0:
        raise ValueError("max_moves must be positive")
    for key in ("cop_win", "thief_win", "cop_loss", "thief_loss"):
        if key not in cfg.get("scoring", {}):
            raise ValueError(f"scoring.{key} missing from config")
