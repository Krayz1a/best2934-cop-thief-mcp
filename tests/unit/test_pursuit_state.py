"""Tests for the §12 mcp-pursuit stateful engine (no network)."""
from __future__ import annotations

import pytest

from src.mcp.pursuit_state import PursuitGame, parse_destination

CFG = {
    "grid_size": [5, 5], "max_moves": 25, "max_barriers": 5, "vision_radius": 2,
    "allow_diagonal": True, "cop_policy": "optimal", "seed": 14,
    "llm": {"provider": "heuristic"},
    "scoring": {"cop_win": 20, "thief_win": 10, "cop_loss": 5, "thief_loss": 5},
}


def test_parse_destination_variants():
    assert parse_destination("I move to row 3 column 4.") == (3, 4)
    assert parse_destination("heading to (2, 1) now") == (2, 1)
    assert parse_destination("no coords here") is None


def _orchestrate(cop: PursuitGame, thief: PursuitGame, max_rounds=30):
    """Drive two servers through the agreed turn protocol until finished."""
    for _ in range(max_rounds):
        tmsg = thief.play_turn()
        cop.deliver_message("thief", tmsg["text"])
        if cop.observe()["finished"] or thief.observe()["finished"]:
            break
        cmsg = cop.play_turn()
        thief.deliver_message("cop", cmsg["text"])
        if cop.observe()["finished"] or thief.observe()["finished"]:
            break


def test_full_subgame_cop_wins_and_results_agree():
    cop = PursuitGame(CFG, "cop", (0, 0), (4, 4))
    thief = PursuitGame(CFG, "thief", (0, 0), (4, 4))
    _orchestrate(cop, thief)
    cr, tr = cop.result(), thief.result()
    assert cr["outcome"] == "cop_wins"          # forced cop-win board
    assert cr["cop_score"] == 20 and cr["thief_score"] == 5
    assert cr == tr                             # both servers agree on the result
    # both replicas converge on the same captured cell
    assert cop.state.cop == cop.state.thief
    assert cop.observe()["self"] == cop.observe()["opponent"]


def test_verify_position_echo_agrees():
    g = PursuitGame(CFG, "cop", (1, 1), (3, 3))
    h = g.verify_position("nonsense")
    assert h["agree"] is False
    assert g.verify_position(h["my_hash"])["agree"] is True


def test_relax_verify_always_agrees():
    g = PursuitGame({**CFG, "relax_verify": True}, "cop", (1, 1), (3, 3))
    assert g.verify_position("any-foreign-hash")["agree"] is True


def test_deliver_rejects_non_king_step():
    g = PursuitGame(CFG, "cop", (0, 0), (4, 4))
    with pytest.raises(ValueError, match="king step"):
        g.deliver_message("thief", "teleporting to row 0 column 4")
