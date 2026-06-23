"""Partial-observation model (§11 — the Ω/O of the Dec-POMDP)."""
from __future__ import annotations

from src.game.board import GameState
from src.game.observation import build_observation, chebyshev


def _obs(state, role, radius):
    return build_observation(state, role, vision_radius=radius, allow_diagonal=True,
                             barriers_remaining=5, max_moves=25)


def test_opponent_hidden_beyond_radius():
    st = GameState(rows=5, cols=5, cop=(0, 0), thief=(4, 4))
    obs = _obs(st, "cop", 1)
    assert obs["opponent_visible"] is False
    assert obs["opponent_position"] is None


def test_opponent_visible_within_radius():
    st = GameState(rows=5, cols=5, cop=(0, 0), thief=(1, 1))
    obs = _obs(st, "cop", 1)
    assert obs["opponent_visible"] is True
    assert obs["opponent_position"] == [1, 1]


def test_radius_edge_is_visible():
    st = GameState(rows=5, cols=5, cop=(0, 0), thief=(2, 2))
    assert chebyshev((0, 0), (2, 2)) == 2
    assert _obs(st, "cop", 2)["opponent_visible"] is True
    assert _obs(st, "cop", 1)["opponent_visible"] is False


def test_cop_observation_has_barrier_flag():
    st = GameState(rows=5, cols=5, cop=(2, 2), thief=(4, 4))
    obs = _obs(st, "cop", 1)
    assert obs["can_place_barrier"] is True          # §4.3: own-cell barrier
    assert "can_place_barrier" not in _obs(st, "thief", 1)
    st.barriers.add((2, 2))                           # already barriered -> False
    assert _obs(st, "cop", 1)["can_place_barrier"] is False


def test_only_local_barriers_reported():
    st = GameState(rows=5, cols=5, cop=(0, 0), thief=(4, 4))
    st.barriers.update({(0, 1), (4, 3)})
    obs = _obs(st, "cop", 1)
    assert [0, 1] in obs["barriers_visible"]
    assert [4, 3] not in obs["barriers_visible"]
    assert obs["all_barriers_count"] == 2
