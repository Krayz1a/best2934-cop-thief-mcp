"""Rule-based cop/thief policy (used standalone or as the LLM fallback)."""
from __future__ import annotations

from typing import Any

from .belief import BaseAgent, Cell, chebyshev, dir_to_compass

_OPPOSITE = {
    "N": "south", "S": "north", "E": "west", "W": "east",
    "NE": "southwest", "NW": "southeast", "SE": "northwest",
    "SW": "northeast", "STAY": "nowhere",
}


class HeuristicAgent(BaseAgent):
    """Deterministic policy that still communicates in natural language."""

    def __call__(self, obs: dict[str, Any], opponent_message: str,
                 history: list[dict[str, Any]]) -> dict[str, Any]:
        belief = self._update_belief(obs, opponent_message)
        me = tuple(obs["self_position"])
        return self._cop_turn(obs, me, belief) if self.role == "cop" \
            else self._thief_turn(obs, me, belief)

    def _next_waypoint(self, me: Cell, rows: int, cols: int) -> Cell:
        if not self._patrol:  # coverage route: corners + centre
            self._patrol = [
                (0, 0), (0, cols - 1), (rows - 1, cols - 1), (rows - 1, 0),
                (rows // 2, cols // 2),
            ]
        target = self._patrol[self._patrol_idx % len(self._patrol)]
        if me == target:  # arrived — advance
            self._patrol_idx += 1
            target = self._patrol[self._patrol_idx % len(self._patrol)]
        return target

    def _cop_turn(self, obs, me, belief) -> dict[str, Any]:
        rows, cols = obs["grid_size"]
        # Trust direct sight; else go to the last cell actually seen; else sweep.
        # Never navigate on the thief's (possibly deceptive) NL hints.
        if obs["opponent_visible"]:
            nav_target = belief
        elif self.last_seen is not None and tuple(me) != self.last_seen:
            nav_target = self.last_seen
        else:
            self.last_seen = None
            nav_target = self._next_waypoint(tuple(me), rows, cols)

        dist = chebyshev(me, belief)
        # §4.3 barrier lands on the cop's OWN cell (walls it for both). Only use
        # it from distance 2 as area denial — never from distance 1, where the
        # cop should simply step onto the thief and capture.
        if (obs["opponent_visible"] and obs.get("can_place_barrier")
                and dist == 2 and self.rng.random() < 0.5):
            msg = (f"I'm at {list(me)} with you in sight at {list(belief)}. "
                   "Dropping a wall on this square to cut your escape lane.")
            return {"action": "BARRIER", "message": msg, "reasoning": "area-denial barrier"}

        move = self._move_scoring(obs, nav_target, toward=True)
        if obs["opponent_visible"]:
            msg = f"I'm at {list(me)} closing in — I see you at {list(belief)}. Surrender."
        else:
            msg = (f"I'm patrolling near {list(me)} toward {list(nav_target)}; "
                   f"your messages won't lure me into a corner. Heading {dir_to_compass(move)}.")
        return {"action": f"MOVE_{move}", "message": msg,
                "reasoning": f"nav toward {nav_target}"}

    def _thief_turn(self, obs, me, belief) -> dict[str, Any]:
        move = self._move_scoring(obs, belief, toward=False)  # flee believed cop
        # No agent is perfect: an occasional misstep gives a disciplined cop the
        # opening to capture — equal-speed open-board pursuit never ends otherwise.
        if self.rng.random() < 0.12:
            move = self.rng.choice(obs["legal_moves"] or ["STAY"])
        if obs["opponent_visible"]:
            msg = f"You found me at {list(me)} — but I'm faster, breaking {dir_to_compass(move)}!"
        elif self.rng.random() < 0.5:  # deception: claim the opposite heading
            msg = f"Catch me if you can — I'm slipping {_OPPOSITE.get(move, 'around')}!"
        else:
            msg = f"Quiet over here. I'm drifting {dir_to_compass(move)}, far from you."
        return {"action": f"MOVE_{move}", "message": msg, "reasoning": f"evade from {belief}"}
