"""Config loading + versioning (§7.2, §8.1)."""
from __future__ import annotations

import json

import pytest

from src.config import load_config, load_rate_limits
from src.shared.version import VersionMismatchError, check_config_version


def test_load_config_and_rate_limits():
    cfg = load_config()
    assert cfg["version"] == "1.00"
    assert "default" in load_rate_limits()["services"]


def test_version_check_ok_and_mismatch():
    assert check_config_version({"version": "1.05"}, code_version="1.00") == "1.05"
    assert check_config_version({}) == "1.00"  # missing => backward compatible
    with pytest.raises(VersionMismatchError):
        check_config_version({"version": "2.00"}, code_version="1.00")


def test_load_config_rejects_bad_grid(tmp_path):
    bad = {"version": "1.00", "grid_size": [5], "num_games": 1, "max_moves": 1,
           "scoring": {"cop_win": 1, "thief_win": 1, "cop_loss": 1, "thief_loss": 1}}
    p = tmp_path / "bad.json"
    p.write_text(json.dumps(bad))
    with pytest.raises(ValueError):
        load_config(str(p))


def test_load_config_rejects_missing_scoring(tmp_path):
    bad = {"version": "1.00", "grid_size": [5, 5], "num_games": 1, "max_moves": 1,
           "scoring": {"cop_win": 1}}
    p = tmp_path / "bad2.json"
    p.write_text(json.dumps(bad))
    with pytest.raises(ValueError):
        load_config(str(p))
