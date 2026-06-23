"""Token & cost accounting (§11)."""
from __future__ import annotations

from src.shared.cost import CostTracker, estimate_tokens


def test_estimate_tokens():
    assert estimate_tokens("") == 0
    assert estimate_tokens("abcd") == 1
    assert estimate_tokens("a" * 400) == 100


def test_tracker_accumulates_and_costs():
    t = CostTracker(prices={"m": (10.0, 30.0)})
    t.record("m", input_tokens=1_000_000, output_tokens=1_000_000)
    t.record("m", input_tokens=1_000_000, output_tokens=0)
    rows = t.breakdown()
    assert len(rows) == 1
    row = rows[0]
    assert row["calls"] == 2
    assert row["input_tokens"] == 2_000_000
    # 2M input * $10/M + 1M output * $30/M = 20 + 30 = 50
    assert row["cost_usd"] == 50.0
    assert t.total_cost() == 50.0


def test_tracker_estimates_from_text():
    t = CostTracker(prices={"m": (1.0, 1.0)})
    t.record("m", input_text="x" * 4000, output_text="y" * 400)
    row = t.breakdown()[0]
    assert row["input_tokens"] == 1000
    assert row["output_tokens"] == 100
