"""Belief tracking + NL parsing (§5.1 deception, §11 inference)."""
from __future__ import annotations

from src.agents.belief import (
    BaseAgent,
    chebyshev,
    clamp,
    dir_to_compass,
    parse_compass,
    parse_coords,
)


def test_parse_coords_and_compass():
    assert parse_coords("I'm at (3, 4) now") == (3, 4)
    assert parse_coords("no coords here") is None
    assert parse_compass("heading north") == (-1, 0)
    assert parse_compass("silence") is None


def test_clamp_and_chebyshev_and_compass_label():
    assert clamp((9, -1), 5, 5) == (4, 0)
    assert chebyshev((0, 0), (2, 3)) == 3
    assert dir_to_compass("NE") == "northeast"
    assert dir_to_compass("STAY") == "here"


def _obs(visible, pos, me=(0, 0), grid=(5, 5)):
    return {
        "grid_size": list(grid), "self_position": list(me),
        "opponent_visible": visible, "opponent_position": list(pos) if pos else None,
        "legal_moves": ["N", "E", "S", "W", "STAY"],
    }


def test_belief_from_sight_sets_last_seen():
    a = BaseAgent("cop", {"seed": 1})
    a._update_belief(_obs(True, (2, 2)), "")
    assert a.belief == (2, 2)
    assert a.last_seen == (2, 2)


def test_belief_from_message_coords_not_last_seen():
    a = BaseAgent("cop", {"seed": 1})
    a._update_belief(_obs(False, None), "I'm at (1,3)")
    assert a.belief == (1, 3)
    assert a.last_seen is None  # messages are untrusted


def test_belief_defaults_to_centre_without_info():
    a = BaseAgent("cop", {"seed": 1})
    a._update_belief(_obs(False, None), "")
    assert a.belief == (2, 2)


def test_move_scoring_toward_and_away():
    a = BaseAgent("cop", {"seed": 1})
    obs = _obs(False, None, me=(0, 0))
    assert a._move_scoring(obs, (4, 4), toward=True) in {"S", "E"}
    assert a._move_scoring(obs, (4, 4), toward=False) in {"N", "W", "STAY"}
