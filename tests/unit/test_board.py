"""Board mechanics: movement, bounds, barriers (§4)."""
from __future__ import annotations

from src.game.board import (
    GameState,
    apply_action,
    legal_barrier_directions,
    legal_move_directions,
    step_cell,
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


def test_cop_places_barrier_thief_cannot():
    st = GameState(rows=5, cols=5, cop=(2, 2), thief=(0, 0))
    dirs = legal_barrier_directions(st, allow_diagonal=True)
    assert dirs
    res = apply_action(st, "cop", f"BARRIER_{dirs[0]}", allow_diagonal=True, barriers_remaining=5)
    assert res.ok
    assert step_cell((2, 2), dirs[0]) in st.barriers

    res2 = apply_action(st, "thief", "BARRIER_E", allow_diagonal=True, barriers_remaining=5)
    assert not res2.ok


def test_barrier_rejected_when_none_remaining():
    st = GameState(rows=5, cols=5, cop=(2, 2), thief=(0, 0))
    res = apply_action(st, "cop", "BARRIER_N", allow_diagonal=True, barriers_remaining=0)
    assert not res.ok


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
