"""Provably-optimal cop pursuit solver (full information).

Minimax value iteration over the pursuit game on the grid. For every
(cop_cell, thief_cell) with the COP to move, we compute the minimum number of
plies to capture under optimal play — the cop minimises, the thief maximises.

Because the king-grid is a "cop-win" graph (every corner is dominated by its
diagonal neighbour, so the graph is dismantlable), every state is solvable:
with full information the cop can ALWAYS force capture, in a bounded number of
plies far under the 25-move budget. Barriers are not needed and are ignored —
the optimal cop never places them, so the board stays empty and this
barrier-free analysis is exact.
"""
from __future__ import annotations

from functools import cache

from ..constants import DIRECTIONS, ORTHOGONAL

INF = 10**9


def _move_set(allow_diagonal: bool):
    names = DIRECTIONS.keys() if allow_diagonal else ORTHOGONAL
    return [(n, DIRECTIONS[n]) for n in names]


@cache
def solve_pursuit(rows: int, cols: int, allow_diagonal: bool = True):
    """Return ``(best_move, max_plies, solved)``.

    * ``best_move[(cop, thief)]`` -> the optimal cop direction name when the cop
      is to move and the thief is at ``thief``.
    * ``max_plies`` -> worst-case plies to capture over all states.
    * ``solved`` -> True iff every non-terminal cop-to-move state is winnable.
    """
    cells = [(r, c) for r in range(rows) for c in range(cols)]
    moves = _move_set(allow_diagonal)

    def nbrs(pos):
        out = []
        for name, (dr, dc) in moves:
            nr, nc = pos[0] + dr, pos[1] + dc
            if 0 <= nr < rows and 0 <= nc < cols:
                out.append((name, (nr, nc)))
        return out

    nb = {p: nbrs(p) for p in cells}
    vc = {(c, t): (0 if c == t else INF) for c in cells for t in cells}  # cop to move
    vt = {(c, t): (0 if c == t else INF) for c in cells for t in cells}  # thief to move
    best: dict = {}

    changed, guard = True, 0
    while changed and guard < rows * cols * 8:
        changed, guard = False, guard + 1
        for cop in cells:
            for thief in cells:
                if cop == thief:
                    continue
                # COP to move (minimise plies to capture)
                bv, bd = INF, None
                for name, cnew in nb[cop]:
                    vv = 0 if cnew == thief else vt[(cnew, thief)]
                    cand = vv + 1 if vv < INF else INF
                    if cand < bv:
                        bv, bd = cand, name
                if bv != vc[(cop, thief)]:
                    vc[(cop, thief)] = bv
                    changed = True
                best[(cop, thief)] = bd
                # THIEF to move (maximise survival)
                worst = 0
                for _name, tnew in nb[thief]:
                    vv = 0 if tnew == cop else vc[(cop, tnew)]
                    worst = max(worst, vv)
                nv = worst + 1 if worst < INF else INF
                if nv != vt[(cop, thief)]:
                    vt[(cop, thief)] = nv
                    changed = True

    finite = [vc[(c, t)] for c in cells for t in cells if c != t and vc[(c, t)] < INF]
    solved = len(finite) == len([1 for c in cells for t in cells if c != t])
    return best, (max(finite) if finite else 0), solved
