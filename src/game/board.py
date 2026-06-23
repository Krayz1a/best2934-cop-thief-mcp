"""Grid, movement and barrier mechanics for the Cop & Thief pursuit game.

Pure stdlib. Coordinates are ``(row, col)``, 0-indexed, origin top-left.

Design notes (assignment §4):
* The board is a generic N×N grid driven entirely by the config file
  (default 5×5) — no hard-coded dimensions.
* Movement is 8-directional ("king" moves) including diagonals, plus STAY.
* The cop may, instead of moving, place a *barrier* on the cell it currently
  stands on (assignment §4.3: "במשבצת הנוכחית בה הוא עומד"). The barrier becomes
  impassable to BOTH agents thereafter ("בלתי-עבירה עבור הגנב והשוטר כאחד"), like
  a wall or board edge — a cell can no longer be *entered*, though the cop that
  placed it may step off on a later turn. Max 5 per sub-game; the thief cannot
  place barriers.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# Movement vocabulary is defined once in constants.py (DRY, §4.2) and re-exported
# here for the game modules that import it from the board.
from ..constants import DIRECTIONS, ORTHOGONAL

Cell = tuple[int, int]

__all__ = [
    "Cell", "DIRECTIONS", "ORTHOGONAL", "GameState", "ActionResult",
    "step_cell", "legal_move_directions", "can_place_barrier", "apply_action",
]


@dataclass
class GameState:
    """Mutable state of a single sub-game."""

    rows: int
    cols: int
    cop: Cell
    thief: Cell
    barriers: set[Cell] = field(default_factory=set)
    move_count: int = 0  # number of completed full turns (thief+cop)

    def in_bounds(self, cell: Cell) -> bool:
        r, c = cell
        return 0 <= r < self.rows and 0 <= c < self.cols

    def passable(self, cell: Cell) -> bool:
        """A cell can be entered if it is on the board and not barriered."""
        return self.in_bounds(cell) and cell not in self.barriers

    def captured(self) -> bool:
        return self.cop == self.thief


def step_cell(cell: Cell, direction: str) -> Cell:
    dr, dc = DIRECTIONS[direction]
    return (cell[0] + dr, cell[1] + dc)


def legal_move_directions(state: GameState, who: str, allow_diagonal: bool) -> list[str]:
    """Directions an agent may legally move into (does not include BARRIER)."""
    pos = state.cop if who == "cop" else state.thief
    dirs = DIRECTIONS.keys() if allow_diagonal else ORTHOGONAL
    legal = []
    for d in dirs:
        target = step_cell(pos, d)
        if state.passable(target):
            legal.append(d)
    return legal


def can_place_barrier(state: GameState) -> bool:
    """True if the cop may drop a barrier on its current cell (§4.3) — i.e. that
    cell is not already a barrier."""
    return state.cop not in state.barriers


@dataclass
class ActionResult:
    ok: bool
    detail: str


def apply_action(
    state: GameState,
    who: str,
    action: str,
    *,
    allow_diagonal: bool,
    barriers_remaining: int,
) -> ActionResult:
    """Apply one agent action to the state in place.

    ``action`` is one of:
      * ``MOVE_<DIR>`` / ``STAY``
      * ``BARRIER`` (cop only) — drop a barrier on the cop's current cell (§4.3)

    Illegal actions are coerced to STAY so a misbehaving LLM never crashes the
    game; the result records what happened for the transcript.
    """
    action = (action or "STAY").upper().strip()

    if action == "BARRIER":
        if who != "cop":
            return ActionResult(False, "thief cannot place barriers; treated as STAY")
        if barriers_remaining <= 0:
            return ActionResult(False, "no barriers left; treated as STAY")
        if not can_place_barrier(state):
            return ActionResult(False, "current cell already barriered; treated as STAY")
        # §4.3: barrier on the cop's current cell, impassable to both. The cop
        # stays put this turn (placing replaces moving) and may step off later.
        state.barriers.add(state.cop)
        return ActionResult(True, f"barrier placed at {state.cop}")

    # MOVE_<DIR> carries the direction; STAY / bare tokens are used as-is.
    direction = action[len("MOVE_"):] if action.startswith("MOVE_") else action

    if direction not in DIRECTIONS:
        return ActionResult(False, f"unknown action {action!r}; treated as STAY")
    if not allow_diagonal and direction not in ORTHOGONAL:
        return ActionResult(False, f"diagonal disabled; {direction} treated as STAY")

    target = step_cell(state.cop if who == "cop" else state.thief, direction)
    if not state.passable(target):
        return ActionResult(False, f"blocked move {direction}; treated as STAY")

    if who == "cop":
        state.cop = target
    else:
        state.thief = target
    return ActionResult(True, f"moved {direction} to {target}")
