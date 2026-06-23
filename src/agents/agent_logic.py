"""Agent decision logic: a heuristic policy and an LLM-backed policy.

Both agents speak in *natural language* (the ``message`` field) — that message
is the only thing the opponent receives about intent/position when out of
sight, and it may be deceptive. The agent also keeps a running *belief* about
where the opponent is, updated from (a) direct sight and (b) parsing the
opponent's free-text messages.

An agent is a callable object: ``agent(observation, opponent_message, history)``.
One instance is created per role per series so belief persists across turns.
"""
from __future__ import annotations

import json
import random
import re
from typing import Any

from ..game.board import DIRECTIONS
from .llm import LLMClient, LLMError

Cell = tuple[int, int]

_COMPASS = {
    "north": (-1, 0), "south": (1, 0), "east": (0, 1), "west": (0, -1),
    "northeast": (-1, 1), "northwest": (-1, -1),
    "southeast": (1, 1), "southwest": (1, -1),
    "up": (-1, 0), "down": (1, 0), "right": (0, 1), "left": (0, -1),
}


def _chebyshev(a: Cell, b: Cell) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def _clamp(cell: Cell, rows: int, cols: int) -> Cell:
    return (max(0, min(rows - 1, cell[0])), max(0, min(cols - 1, cell[1])))


def _parse_coords(text: str) -> Cell | None:
    """Pull an explicit ``(r, c)`` / ``r,c`` coordinate out of free text."""
    m = re.search(r"\(?\s*(\d+)\s*[,;]\s*(\d+)\s*\)?", text or "")
    if m:
        return int(m.group(1)), int(m.group(2))
    return None


def _parse_compass(text: str) -> Cell | None:
    """Return a unit direction implied by a compass word in the text."""
    t = (text or "").lower()
    for word, vec in _COMPASS.items():
        if word in t:
            return vec
    return None


def _dir_to_compass(direction: str) -> str:
    return {
        "N": "north", "S": "south", "E": "east", "W": "west",
        "NE": "northeast", "NW": "northwest", "SE": "southeast", "SW": "southwest",
        "STAY": "here",
    }.get(direction, "around")


class BaseAgent:
    def __init__(self, role: str, cfg: dict[str, Any], rng: random.Random | None = None):
        self.role = role
        self.cfg = cfg
        # Deterministic per-role stream so results are reproducible across
        # processes (Python salts str hashing per process, so never seed from
        # hash(role)). Derived from the config seed.
        base_seed = cfg.get("seed", 42)
        self.rng = rng or random.Random(base_seed * 2 + (1 if role == "thief" else 0))
        self.belief: Cell | None = None     # estimate from sight OR messages
        self.last_seen: Cell | None = None  # only ever set by direct sight
        self._patrol: list[Cell] = []          # cop search route
        self._patrol_idx = 0

    # -- shared helpers -------------------------------------------------
    def _update_belief(self, obs: dict[str, Any], opponent_message: str) -> Cell:
        rows, cols = obs["grid_size"]
        if obs["opponent_visible"] and obs["opponent_position"] is not None:
            self.belief = tuple(obs["opponent_position"])
            self.last_seen = self.belief  # trusted knowledge
            return self.belief

        coords = _parse_coords(opponent_message)
        if coords is not None:
            self.belief = _clamp(coords, rows, cols)
            return self.belief

        compass = _parse_compass(opponent_message)
        if compass is not None:
            base = self.belief or (rows // 2, cols // 2)
            self.belief = _clamp((base[0] + compass[0] * 2, base[1] + compass[1] * 2), rows, cols)
            return self.belief

        if self.belief is None:
            # No information at all: cop guesses centre (good interception
            # point on a small board); thief assumes cop is central too.
            self.belief = (rows // 2, cols // 2)
        return self.belief

    def _move_scoring(self, obs: dict[str, Any], target: Cell, *, toward: bool) -> str:
        me = tuple(obs["self_position"])
        legal = obs["legal_moves"] or ["STAY"]
        def score(d: str) -> int:
            dr, dc = DIRECTIONS[d]
            nxt = (me[0] + dr, me[1] + dc)
            dist = _chebyshev(nxt, target)
            return dist if toward else -dist
        # toward => minimise distance; away => maximise distance.
        best = min(legal, key=score)
        return best


class HeuristicAgent(BaseAgent):
    """Rule-based policy used standalone or as the LLM fallback."""

    def __call__(self, obs: dict[str, Any], opponent_message: str, history: list[dict[str, Any]]) -> dict[str, Any]:
        belief = self._update_belief(obs, opponent_message)
        me = tuple(obs["self_position"])
        if self.role == "cop":
            return self._cop_turn(obs, me, belief)
        return self._thief_turn(obs, me, belief)

    def _next_waypoint(self, me: Cell, rows: int, cols: int) -> Cell:
        if not self._patrol:
            # A coverage route: corners, edge mid-points and centre.
            self._patrol = [
                (0, 0), (0, cols - 1), (rows - 1, cols - 1), (rows - 1, 0),
                (rows // 2, cols // 2),
            ]
        target = self._patrol[self._patrol_idx % len(self._patrol)]
        if me == target:  # arrived — advance to the next waypoint
            self._patrol_idx += 1
            target = self._patrol[self._patrol_idx % len(self._patrol)]
        return target

    def _cop_turn(self, obs, me, belief) -> dict[str, Any]:
        rows, cols = obs["grid_size"]
        # Navigation target: trust direct sight; otherwise patrol the centre
        # rather than chase the thief's (possibly deceptive) NL hints. On a
        # small board the centre minimises worst-case interception distance —
        # this is what stops a naive cop from being lured into a corner.
        if obs["opponent_visible"]:
            nav_target = belief
        elif self.last_seen is not None and tuple(me) != self.last_seen:
            nav_target = self.last_seen   # head to where we actually saw them
        else:
            # Reached the last-seen cell (or never saw them): the thief moved
            # on. Sweep the board on a fixed search route rather than camp —
            # active search is how a pursuer copes with partial observability.
            self.last_seen = None
            nav_target = self._next_waypoint(tuple(me), rows, cols)
        dist = _chebyshev(me, belief)
        # Optionally cut off the thief with a barrier when it is close and seen.
        if (
            obs["opponent_visible"]
            and obs.get("barriers_remaining", 0) > 0
            and dist <= 2
            and obs.get("legal_barriers")
        ):
            # place a barrier between us and the thief
            br = min(obs["legal_barriers"], key=lambda d: _chebyshev(
                (me[0] + DIRECTIONS[d][0], me[1] + DIRECTIONS[d][1]), belief))
            action = f"BARRIER_{br}"
            msg = (f"I'm at {list(me)} and I can see you near {list(belief)}. "
                   f"Sealing the route — you won't slip past.")
            return {"action": action, "message": msg, "reasoning": f"barrier toward {belief}"}

        move = self._move_scoring(obs, nav_target, toward=True)
        if obs["opponent_visible"]:
            msg = f"I'm at {list(me)} closing in — I see you at {list(belief)}. Surrender."
        else:
            msg = (f"I'm patrolling near {list(me)} toward the centre {list(nav_target)}; "
                   f"your messages won't lure me into a corner. Heading {_dir_to_compass(move)}.")
        return {"action": f"MOVE_{move}", "message": msg, "reasoning": f"nav toward {nav_target}"}

    def _thief_turn(self, obs, me, belief) -> dict[str, Any]:
        move = self._move_scoring(obs, belief, toward=False)  # flee from believed cop
        # No agent is perfect: under pressure the thief occasionally missteps
        # (exploration noise), which gives a disciplined cop the chance to
        # capture. Without this, equal-speed open-board pursuit never ends.
        if self.rng.random() < 0.12:
            move = self.rng.choice(obs["legal_moves"] or ["STAY"])
        # Natural-language message, sometimes deceptive when unseen.
        if obs["opponent_visible"]:
            msg = f"You found me at {list(me)} — but I'm faster, breaking {_dir_to_compass(move)}!"
        else:
            if self.rng.random() < 0.5:
                # Deception: claim to be going the opposite way.
                opp = {"N": "south", "S": "north", "E": "west", "W": "east",
                       "NE": "southwest", "NW": "southeast", "SE": "northwest",
                       "SW": "northeast", "STAY": "nowhere"}.get(move, "around")
                msg = f"Catch me if you can — I'm slipping {opp}!"
            else:
                msg = f"Quiet over here. I'm drifting {_dir_to_compass(move)}, far from you."
        return {"action": f"MOVE_{move}", "message": msg, "reasoning": f"evade from {belief}"}


SYSTEM_PROMPT = """\
You are an autonomous agent playing a pursuit game on an {rows}x{cols} grid as the {role}.
Rules:
- The COP tries to land on the THIEF's exact cell (capture). The THIEF tries to
  survive {max_moves} moves without being caught.
- You move one step per turn in any of 8 directions (N,NE,E,SE,S,SW,W,NW) or STAY.
- The COP may instead place a barrier on an adjacent cell with BARRIER_<DIR>.
- Observation is PARTIAL: you only see the opponent within your vision radius.
  Otherwise you must infer their location from their messages, which MAY be
  deceptive. You communicate back in free natural language.

Respond with ONLY a JSON object, no other text:
{{"message": "<one short natural-language line to your opponent>",
  "action": "<MOVE_DIR | STAY | BARRIER_DIR>",
  "reasoning": "<one short private line>"}}
The action MUST be chosen from the legal actions provided."""


class LLMAgent(BaseAgent):
    """LLM-backed policy. Falls back to the heuristic if the model is
    unreachable or returns something unparseable — so a series never stalls."""

    def __init__(self, role, cfg, llm: LLMClient, rng=None):
        super().__init__(role, cfg, rng)
        self.llm = llm
        self._fallback = HeuristicAgent(role, cfg, self.rng)

    def __call__(self, obs, opponent_message, history) -> dict[str, Any]:
        self._update_belief(obs, opponent_message)  # keep belief warm either way
        if not self.llm.usable:
            return self._fallback(obs, opponent_message, history)
        rows, cols = obs["grid_size"]
        system = SYSTEM_PROMPT.format(
            rows=rows, cols=cols, role=self.role, max_moves=obs["max_moves"])
        legal = list(obs["legal_moves"])
        if self.role == "cop":
            legal += [f"BARRIER_{d}" for d in obs.get("legal_barriers", [])]
        user = json.dumps({
            "your_observation": obs,
            "opponents_last_message": opponent_message,
            "recent_dialogue": history[-6:],
            "legal_actions": legal,
            "estimated_opponent_cell": list(self.belief) if self.belief else None,
        }, indent=2)
        try:
            raw = self.llm.complete(system, user)
            decision = self._parse(raw, legal)
            if decision is not None:
                return decision
        except LLMError:
            pass
        return self._fallback(obs, opponent_message, history)

    @staticmethod
    def _parse(raw: str, legal: list[str]) -> dict[str, Any] | None:
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if not m:
            return None
        try:
            obj = json.loads(m.group(0))
        except json.JSONDecodeError:
            return None
        action = str(obj.get("action", "STAY")).upper().strip()
        if action not in {a.upper() for a in legal} and action != "STAY":
            action = "STAY"  # coerce illegal model output
        return {
            "action": action,
            "message": str(obj.get("message", "")),
            "reasoning": str(obj.get("reasoning", "")),
        }


def make_agent(role: str, cfg: dict[str, Any], rng: random.Random | None = None) -> BaseAgent:
    """Factory: pick LLM or heuristic agent based on config."""
    llm_cfg = cfg.get("llm", {})
    provider = llm_cfg.get("provider", "heuristic")
    if provider == "heuristic":
        return HeuristicAgent(role, cfg, rng)
    return LLMAgent(role, cfg, LLMClient(llm_cfg), rng)
