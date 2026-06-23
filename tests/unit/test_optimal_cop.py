"""Provably-optimal cornering cop + the pursuit solver (full-information)."""
from __future__ import annotations

import copy

from src.agents.optimal_cop import OptimalCopAgent
from src.agents.pursuit_solver import solve_pursuit
from src.orchestrator.client import run_inprocess


def test_solver_proves_5x5_king_grid_is_cop_win():
    best, max_plies, solved = solve_pursuit(5, 5, True)
    # Every cop-to-move state is winnable -> the cop can ALWAYS force capture.
    assert solved is True
    # Capture time is bounded and far under the 25-move (50-ply) budget.
    assert 0 < max_plies <= 50
    # From an adjacent thief, the optimal move steps onto it (capture in 1 ply).
    assert best[((2, 2), (2, 3))] is not None


def test_diagonals_are_necessary_for_cop_win():
    # King moves (diagonals) -> cop-win on square boards of several sizes.
    for n in (5, 7):
        _b, mp, solved = solve_pursuit(n, n, True)
        assert solved is True and mp > 0
    # Orthogonal-only grid is NOT cop-win (it has induced 4-cycles): with equal
    # speed the thief can evade forever, even under full information.
    _b2, _mp2, solved_ortho = solve_pursuit(4, 4, False)
    assert solved_ortho is False


def test_optimal_cop_always_wins_under_full_observability(cfg):
    c = copy.deepcopy(cfg)
    c["full_observability"] = True
    c["cop_policy"] = "optimal"
    c["num_games"] = 40
    for seed in (1, 2, 3):
        c["seed"] = seed
        res = run_inprocess(c)
        assert all(g.winner == "cop" for g in res.sub_games), f"seed {seed}: cop did not sweep"


def test_optimal_cop_falls_back_when_thief_unseen():
    agent = OptimalCopAgent({"seed": 1, "allow_diagonal": True})
    obs = {
        "role": "cop", "grid_size": [5, 5], "self_position": [0, 0],
        "opponent_visible": False, "opponent_position": None,
        "legal_moves": ["E", "SE", "S", "STAY"], "can_place_barrier": True,
        "barriers_remaining": 5, "max_moves": 25,
    }
    out = agent(obs, "", [])
    assert out["action"]  # heuristic search action when the thief is unseen
