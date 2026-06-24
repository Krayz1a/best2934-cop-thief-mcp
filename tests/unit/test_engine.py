"""Sub-game / series engine + scoring (§4)."""
from __future__ import annotations

import random

from src.agents.agent_logic import make_agent
from src.game.series import run_series
from src.game.subgame import random_start, run_sub_game


def test_subgame_completes_and_scores(fast_cfg):
    rng = random.Random(0)
    cop = make_agent("cop", fast_cfg, rng)
    thief = make_agent("thief", fast_cfg, rng)
    res = run_sub_game(fast_cfg, 0, cop, thief, rng)
    assert res.winner in ("cop", "thief")
    assert res.transcript
    sc = fast_cfg["scoring"]
    if res.winner == "cop":
        assert (res.cop_score, res.thief_score) == (sc["cop_win"], sc["thief_loss"])
    else:
        assert (res.cop_score, res.thief_score) == (sc["cop_loss"], sc["thief_win"])


def test_series_totals_role_split(fast_cfg):
    """§4.4: first half scored as cop, second half as thief; group total ≤ 90."""
    cop = make_agent("cop", fast_cfg)
    thief = make_agent("thief", fast_cfg)
    series = run_series(fast_cfg, cop, thief)
    n = fast_cfg["num_games"]
    cop_games = n // 2
    assert len(series.sub_games) == n
    assert [g.scored_role for g in series.sub_games] == \
        ["cop"] * cop_games + ["thief"] * (n - cop_games)
    assert series.totals["cop"] == sum(g.cop_score for g in series.sub_games[:cop_games])
    assert series.totals["thief"] == sum(g.thief_score for g in series.sub_games[cop_games:])
    sc = fast_cfg["scoring"]
    max_possible = cop_games * sc["cop_win"] + (n - cop_games) * sc["thief_win"]
    assert series.group_total <= max_possible


def test_series_is_reproducible(fast_cfg):
    def run():
        return run_series(fast_cfg, make_agent("cop", fast_cfg),
                          make_agent("thief", fast_cfg)).totals
    assert run() == run()


def test_random_start_respects_min_distance():
    rng = random.Random(3)
    cop, thief = random_start(5, 5, rng, min_dist=3)
    assert max(abs(cop[0] - thief[0]), abs(cop[1] - thief[1])) >= 3


def test_callbacks_fire(fast_cfg):
    turns, subs = [], []
    run_series(fast_cfg, make_agent("cop", fast_cfg), make_agent("thief", fast_cfg),
               on_turn=lambda s, t: turns.append(t), on_subgame=lambda r: subs.append(r))
    assert turns and len(subs) == fast_cfg["num_games"]


def test_agent_exception_does_not_crash(fast_cfg):
    def boom(obs, msg, hist):
        raise RuntimeError("boom")
    rng = random.Random(0)
    res = run_sub_game(fast_cfg, 0, boom, make_agent("thief", fast_cfg), rng)
    # A crashing cop just STAYs; the series still finishes.
    assert res.winner in ("cop", "thief")
