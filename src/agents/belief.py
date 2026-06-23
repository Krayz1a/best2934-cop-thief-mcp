"""Belief tracking and natural-language parsing shared by both agents.

An agent only sees its opponent within the vision radius; otherwise it must
maintain a *belief* about the opponent's cell, updated from direct sight and
from parsing the opponent's free-text (possibly deceptive) messages.
"""
from __future__ import annotations

import random
import re
from typing import Any

from ..constants import DIRECTIONS

Cell = tuple[int, int]

_COMPASS = {
    "north": (-1, 0), "south": (1, 0), "east": (0, 1), "west": (0, -1),
    "northeast": (-1, 1), "northwest": (-1, -1),
    "southeast": (1, 1), "southwest": (1, -1),
    "up": (-1, 0), "down": (1, 0), "right": (0, 1), "left": (0, -1),
}


def chebyshev(a: Cell, b: Cell) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def clamp(cell: Cell, rows: int, cols: int) -> Cell:
    return (max(0, min(rows - 1, cell[0])), max(0, min(cols - 1, cell[1])))


def parse_coords(text: str) -> Cell | None:
    """Pull an explicit ``(r, c)`` / ``r,c`` coordinate out of free text."""
    m = re.search(r"\(?\s*(\d+)\s*[,;]\s*(\d+)\s*\)?", text or "")
    if m:
        return int(m.group(1)), int(m.group(2))
    return None


def parse_compass(text: str) -> Cell | None:
    """Return a unit direction implied by a compass word in the text."""
    t = (text or "").lower()
    for word, vec in _COMPASS.items():
        if word in t:
            return vec
    return None


def dir_to_compass(direction: str) -> str:
    return {
        "N": "north", "S": "south", "E": "east", "W": "west",
        "NE": "northeast", "NW": "northwest", "SE": "southeast", "SW": "southwest",
        "STAY": "here",
    }.get(direction, "around")


class BaseAgent:
    """Holds per-role state (RNG + belief) and the shared decision helpers.

    One instance per role per series, so belief persists across turns.
    """

    def __init__(self, role: str, cfg: dict[str, Any], rng: random.Random | None = None):
        self.role = role
        self.cfg = cfg
        # Deterministic per-role stream so results reproduce across processes
        # (Python salts str hashing per process — never seed from hash(role)).
        base_seed = cfg.get("seed", 42)
        self.rng = rng or random.Random(base_seed * 2 + (1 if role == "thief" else 0))
        self.belief: Cell | None = None     # estimate from sight OR messages
        self.last_seen: Cell | None = None  # only ever set by direct sight
        self._patrol: list[Cell] = []       # cop search route
        self._patrol_idx = 0

    def _update_belief(self, obs: dict[str, Any], opponent_message: str) -> Cell:
        rows, cols = obs["grid_size"]
        if obs["opponent_visible"] and obs["opponent_position"] is not None:
            self.belief = tuple(obs["opponent_position"])
            self.last_seen = self.belief  # trusted knowledge
            return self.belief

        coords = parse_coords(opponent_message)
        if coords is not None:
            self.belief = clamp(coords, rows, cols)
            return self.belief

        compass = parse_compass(opponent_message)
        if compass is not None:
            base = self.belief or (rows // 2, cols // 2)
            self.belief = clamp((base[0] + compass[0] * 2, base[1] + compass[1] * 2), rows, cols)
            return self.belief

        if self.belief is None:
            # No information at all: centre is the best small-board prior.
            self.belief = (rows // 2, cols // 2)
        return self.belief

    def _move_scoring(self, obs: dict[str, Any], target: Cell, *, toward: bool) -> str:
        """Pick the legal move that minimises (toward) / maximises (away) the
        Chebyshev distance to ``target``."""
        me = tuple(obs["self_position"])
        legal = obs["legal_moves"] or ["STAY"]

        def score(d: str) -> int:
            dr, dc = DIRECTIONS[d]
            dist = chebyshev((me[0] + dr, me[1] + dc), target)
            return dist if toward else -dist

        return min(legal, key=score)
