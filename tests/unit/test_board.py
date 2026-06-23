"""Board mechanics: movement, bounds, barriers (§4)."""
from __future__ import annotations

from src.game.board import (
    GameState,
    apply_action,
    can_place_barrier,
    legal_move_directions,
)


def test_bounds_and_passable():
    st = GameState(rows=5, cols=5, cop=(0, 0), thief=(4, 4))
    assert st.in_bounds((0, 0))
    assert not st.in_bounds((5, 0))
    st.barriers.add((0, 1))
    assert not st.passable((0, 1))


def test_blocked_move_coerced_to_stay():
    st = GameState(rows=5, cols=5, cop=(0, 0), thief=(4, 4))
    st.barriers.add((0, 1))
    res = apply_action(st, "cop", "MOVE_E", allow_diagonal=True, barriers_remaining=5)
    assert not res.ok
    assert st.cop == (0, 0)


def test_legal_moves_from_corner():
    st = GameState(rows=5, cols=5, cop=(0, 0), thief=(4, 4))
    legal = legal_move_directions(st, "cop", allow_diagonal=True)
    assert {"E", "SE", "S", "STAY"} <= set(legal)
    assert "N" not in legal and "W" not in legal


def test_orthogonal_only_when_diagonal_disabled():
    st = GameState(rows=5, cols=5, cop=(2, 2), thief=(4, 4))
    legal = legal_move_directions(st, "cop", allow_diagonal=False)
    assert "NE" not in legal
    res = apply_action(st, "cop", "MOVE_NE", allow_diagonal=False, barriers_remaining=5)
    assert not res.ok


def test_cop_barrier_lands_on_own_cell_and_blocks_both():
    # §4.3: barrier on the cop's CURRENT cell, impassable to BOTH agents.
    st = GameState(rows=5, cols=5, cop=(2, 2), thief=(0, 0))
    assert can_place_barrier(st)
    res = apply_action(st, "cop", "BARRIER", allow_diagonal=True, barriers_remaining=5)
    assert res.ok
    assert (2, 2) in st.barriers          # own cell
    assert not st.passable((2, 2))        # blocked for both now
    # the thief cannot enter the barriered cell...
    st.thief = (2, 1)
    assert not apply_action(st, "thief", "MOVE_E", allow_diagonal=True, barriers_remaining=5).ok
    # ...but the cop standing on it may step OFF
    assert apply_action(st, "cop", "MOVE_N", allow_diagonal=True, barriers_remaining=4).ok
    assert st.cop == (1, 2)


def test_thief_cannot_place_barrier():
    st = GameState(rows=5, cols=5, cop=(0, 0), thief=(2, 2))
    res = apply_action(st, "thief", "BARRIER", allow_diagonal=True, barriers_remaining=5)
    assert not res.ok
    assert len(st.barriers) == 0


def test_barrier_rejected_when_none_remaining_or_already_barriered():
    st = GameState(rows=5, cols=5, cop=(2, 2), thief=(0, 0))
    assert not apply_action(st, "cop", "BARRIER", allow_diagonal=True, barriers_remaining=0).ok
    st.barriers.add((2, 2))
    assert not can_place_barrier(st)
    assert not apply_action(st, "cop", "BARRIER", allow_diagonal=True, barriers_remaining=5).ok


def test_unknown_action_is_stay():
    st = GameState(rows=5, cols=5, cop=(2, 2), thief=(0, 0))
    res = apply_action(st, "cop", "FLY", allow_diagonal=True, barriers_remaining=5)
    assert not res.ok
    assert st.cop == (2, 2)


def test_successful_move_updates_position_and_capture():
    st = GameState(rows=5, cols=5, cop=(0, 0), thief=(1, 1))
    res = apply_action(st, "cop", "MOVE_SE", allow_diagonal=True, barriers_remaining=5)
    assert res.ok
    assert st.cop == (1, 1)
    assert st.captured()
