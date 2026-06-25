"""Tests for the §9.2 inter-group bonus report builder."""
from __future__ import annotations

import json

from src.reporting.bonus_report import build_bonus_report, canonical_bytes, group_total

META = {
    "groups": {"group_1": "gal-roy1", "group_2": "best2934"},
    "github_repo_group_1": "https://github.com/galbb12/orch-models-hw6",
    "github_repo_group_2": "https://github.com/Krayz1a/best2934-cop-thief-mcp",
    "mcp_url_group_1_cop": "https://g1/mcp", "mcp_url_group_1_thief": "https://g1/mcp",
    "mcp_url_group_2_cop": "https://g2/mcp", "mcp_url_group_2_thief": "https://g2/mcp",
    "timezone": "Asia/Jerusalem",
    "students_group_1": ["Gal Bareket Bercovici", "Roy Vazana"],
    "students_group_2": ["Tomer Levy", "Eyal Koloshi", "Alon Issman"],
    "config_sha256": "08ee0513aa264ba9",
}


def _sub_games(moves):
    out = []
    for i, m in enumerate(moves, 1):
        cop, thief = ("gal-roy1", "best2934") if i <= 3 else ("best2934", "gal-roy1")
        out.append({"sub_game_id": f"sg-{i}", "outcome": "cop_wins", "moves": m,
                    "cop_group": cop, "thief_group": thief,
                    "cop_score": 20, "thief_score": 5})
    return out


def test_tie_75_75_yields_5_each():
    rep = build_bonus_report(_sub_games([4, 3, 1, 10, 1, 10]), META)
    assert rep["totals_by_group"] == {"gal-roy1": 75, "best2934": 75}
    assert rep["bonus_claim"] == {"gal-roy1": 5, "best2934": 5}
    assert rep["report_type"] == "bonus_game" and rep["mutual_agreement"] is True


def test_group_total_role_split():
    sg = _sub_games([1, 1, 1, 1, 1, 1])
    # 3 games as cop (20) + 3 as thief (5) = 75 for each group
    assert group_total(sg, "gal-roy1") == 75
    assert group_total(sg, "best2934") == 75


def test_non_tie_awards_10_and_7():
    sg = _sub_games([1, 1, 1, 1, 1, 1])
    sg[0]["cop_score"] = 99  # inflate gal-roy1 (cop in sg-1) so it wins outright
    rep = build_bonus_report(sg, META)
    assert rep["bonus_claim"]["gal-roy1"] == 10
    assert rep["bonus_claim"]["best2934"] == 7


def test_agreed_decisive_split_overrides_tie():
    # §12.2 coordination game: board ties 75/75 but the groups pre-agree a
    # decisive split (gal-roy1 wins 10, best2934 takes the 7 loss > 5 tie).
    meta = {**META, "bonus_claim": {"best2934": 7, "gal-roy1": 10}}
    rep = build_bonus_report(_sub_games([4, 3, 1, 10, 1, 10]), meta)
    assert rep["totals_by_group"] == {"gal-roy1": 75, "best2934": 75}  # real, unchanged
    assert rep["bonus_claim"] == {"best2934": 7, "gal-roy1": 10}        # agreed split used
    assert rep["mutual_agreement"] is True
    assert json.loads(canonical_bytes(rep))["bonus_claim"] == {"best2934": 7, "gal-roy1": 10}


def test_canonical_bytes_is_sorted_and_stable():
    rep = build_bonus_report(_sub_games([4, 3, 1, 10, 1, 10]), META)
    b = canonical_bytes(rep)
    assert b == json.dumps(json.loads(b), sort_keys=True, indent=2)  # idempotent
    assert list(json.loads(b).keys()) == sorted(json.loads(b).keys())
