"""Unit / sanity tests (assignment §4.5, stage 1-2 sanity checks).

Run::  python -m unittest discover -s tests   (or python -m pytest)
Pure stdlib — no network, no third-party deps.
"""
from __future__ import annotations

import random
import unittest

from src.agents.agent_logic import HeuristicAgent, make_agent
from src.config import load_config
from src.game.board import GameState, apply_action, legal_move_directions
from src.game.engine import run_series, run_sub_game
from src.game.observation import build_observation


class BoardTests(unittest.TestCase):
    def test_bounds_and_barriers(self):
        st = GameState(rows=5, cols=5, cop=(0, 0), thief=(4, 4))
        self.assertTrue(st.in_bounds((0, 0)))
        self.assertFalse(st.in_bounds((5, 0)))
        st.barriers.add((0, 1))
        self.assertFalse(st.passable((0, 1)))
        # Moving into a barrier is coerced to STAY.
        res = apply_action(st, "cop", "MOVE_E", allow_diagonal=True, barriers_remaining=5)
        self.assertFalse(res.ok)
        self.assertEqual(st.cop, (0, 0))

    def test_legal_moves_corner(self):
        st = GameState(rows=5, cols=5, cop=(0, 0), thief=(4, 4))
        legal = legal_move_directions(st, "cop", allow_diagonal=True)
        # From a corner: E, SE, S, STAY are valid; N/W go off-board.
        self.assertIn("E", legal)
        self.assertIn("SE", legal)
        self.assertNotIn("N", legal)
        self.assertNotIn("W", legal)

    def test_thief_cannot_place_barrier(self):
        st = GameState(rows=5, cols=5, cop=(0, 0), thief=(2, 2))
        res = apply_action(st, "thief", "BARRIER_E", allow_diagonal=True, barriers_remaining=5)
        self.assertFalse(res.ok)
        self.assertEqual(len(st.barriers), 0)


class ObservationTests(unittest.TestCase):
    def test_partial_visibility(self):
        st = GameState(rows=5, cols=5, cop=(0, 0), thief=(4, 4))
        obs = build_observation(st, "cop", vision_radius=1, allow_diagonal=True,
                                barriers_remaining=5, max_moves=25)
        self.assertFalse(obs["opponent_visible"])
        self.assertIsNone(obs["opponent_position"])
        # Now place them adjacent.
        st.thief = (1, 1)
        obs = build_observation(st, "cop", vision_radius=1, allow_diagonal=True,
                                barriers_remaining=5, max_moves=25)
        self.assertTrue(obs["opponent_visible"])
        self.assertEqual(obs["opponent_position"], [1, 1])


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()

    def test_subgame_completes(self):
        rng = random.Random(0)
        cop = HeuristicAgent("cop", self.cfg, rng)
        thief = HeuristicAgent("thief", self.cfg, rng)
        res = run_sub_game(self.cfg, 0, cop, thief, rng)
        self.assertIn(res.winner, ("cop", "thief"))
        self.assertTrue(res.transcript)
        # Score must match the winner per the scoring table.
        sc = self.cfg["scoring"]
        if res.winner == "cop":
            self.assertEqual(res.cop_score, sc["cop_win"])
        else:
            self.assertEqual(res.thief_score, sc["thief_win"])

    def test_series_totals(self):
        cop = make_agent("cop", self.cfg)
        thief = make_agent("thief", self.cfg)
        series = run_series(self.cfg, cop, thief)
        self.assertEqual(len(series.sub_games), self.cfg["num_games"])
        cop_sum = sum(g.cop_score for g in series.sub_games)
        self.assertEqual(series.totals["cop"], cop_sum)


if __name__ == "__main__":
    unittest.main()
