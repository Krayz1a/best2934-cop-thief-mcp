"""SDK layer — single entry point for business logic (§4.1)."""
from __future__ import annotations

import pytest

from src.sdk.sdk import GameSDK


def test_sdk_run_inprocess_and_report(fast_cfg, tmp_path):
    sdk = GameSDK(fast_cfg)
    assert sdk.version == "1.00"
    series = sdk.run_series(mode="inprocess")
    assert len(series.sub_games) == fast_cfg["num_games"]

    report = sdk.build_report(series)
    assert report["totals"] == series.totals
    assert sdk.save_report(report, str(tmp_path / "r.json")).endswith("r.json")
    assert sdk.save_transcripts(series, str(tmp_path / "t.json")).endswith("t.json")


def test_sdk_deliver_disabled(fast_cfg):
    method, _ = GameSDK(fast_cfg).deliver_report({"report_type": "x"})
    assert method == "disabled"


def test_sdk_unknown_mode(fast_cfg):
    with pytest.raises(ValueError):
        GameSDK(fast_cfg).run_series(mode="telepathy")
