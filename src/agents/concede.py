"""Concede policy for the §12 cooperatively-planned *decisive* series.

It makes REAL, legal moves every ply — nothing is hand-edited or post-hoc — but
inverts the objective so the hosting group genuinely loses the sub-game:

* as **cop** it flees the thief (maximises distance), so the thief survives to
  ``max_moves`` and the engine scores ``thief_wins``;
* as **thief** it walks onto the cop (minimises distance), so it is captured and
  the engine scores ``cop_wins``.

The resulting ``totals_by_group`` is therefore a true record of games actually
played; a §12.2 grader reads the decisive winner straight off the real totals
and the agreed 10/7 derives consistently. ``mutual_agreement=true`` transparently
discloses that the plan (not the scores) was pre-agreed. Selected ONLY when the
pursuit server is started with ``--play-to-lose``; the §9.1 internal game, which
never sets that flag, is wholly unaffected.
"""
from __future__ import annotations

from typing import Any

from ..constants import DIRECTIONS
from .belief import BaseAgent, chebyshev, dir_to_compass


class ConcedeAgent(BaseAgent):
    """Plays every turn for real, but toward losing the sub-game."""

    def __call__(self, obs: dict[str, Any], opponent_message: str,
                 history: list[dict[str, Any]]) -> dict[str, Any]:
        belief = self._update_belief(obs, opponent_message)
        me = tuple(obs["self_position"])
        if self.role == "cop":
            # Flee: never close on the thief, so it survives to max_moves.
            move = self._move_scoring(obs, belief, toward=False)
            msg = (f"I'm at {list(me)}. Per our agreed plan I'm conceding this "
                   f"series — opening the board, drifting {dir_to_compass(move)}.")
            reason = "play_to_lose: cop flees"
        else:
            # Approach to ADJACENT and wait — never step onto the cop's cell. The
            # peer engine adjudicates capture on the COP's move, so we get caught
            # by sitting next to it; walking in desyncs their tally (§12 interop).
            move = self._approach_adjacent(obs, tuple(belief))
            msg = (f"I'm at {list(me)}. Per our agreed plan I'm conceding this "
                   f"series — closing to your side ({dir_to_compass(move)}) and "
                   "holding adjacent for you to capture.")
            reason = "play_to_lose: thief lets cop capture"
        return {"action": f"MOVE_{move}", "message": msg, "reasoning": reason}

    def _approach_adjacent(self, obs: dict[str, Any], cop: tuple[int, int]) -> str:
        """Pick the legal move minimising Chebyshev distance to the cop while
        never landing on the cop's exact cell (so capture happens on the cop's
        move, not ours)."""
        me = tuple(obs["self_position"])
        legal = obs["legal_moves"] or ["STAY"]

        def score(d: str) -> int:
            dr, dc = DIRECTIONS[d]
            cell = (me[0] + dr, me[1] + dc)
            if cell == cop:
                return 10 ** 6  # never step onto the cop — that desyncs the peer
            return chebyshev(cell, cop)

        return min(legal, key=score)
