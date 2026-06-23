"""Immutable project-wide constants (assignment §7.3).

Values that are genuinely fixed (paths, the action vocabulary, the version
baseline) live here, separate from the tunable game parameters which belong in
``config/setup.json``. Nothing here is read from user input.
"""
from __future__ import annotations

import os

# Project version baseline (§8.1 — versions start at "1.00").
PROJECT_VERSION = "1.00"

# Repository root and the canonical config locations.
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR = os.path.join(ROOT_DIR, "config")
SETUP_CONFIG = os.path.join(CONFIG_DIR, "setup.json")
RATE_LIMITS_CONFIG = os.path.join(CONFIG_DIR, "rate_limits.json")
REPORTS_DIR = os.path.join(ROOT_DIR, "reports")

# The 8 king-move directions plus STAY (drow, dcol). The single source of truth
# for the movement vocabulary, imported by the board and the RL components.
DIRECTIONS = {
    "N": (-1, 0), "NE": (-1, 1), "E": (0, 1), "SE": (1, 1),
    "S": (1, 0), "SW": (1, -1), "W": (0, -1), "NW": (-1, -1),
    "STAY": (0, 0),
}
ORTHOGONAL = frozenset({"N", "E", "S", "W", "STAY"})
MOVE_ACTIONS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]  # excludes STAY
