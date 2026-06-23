"""API Gatekeeper: rate limit, concurrency, queue, retries (§5)."""
from __future__ import annotations

import pytest

from src.shared.gatekeeper import ApiGatekeeper, QueueFullError


class FakeClock:
    def __init__(self):
        self.t = 0.0
        self.slept = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.slept.append(s)
        self.t += s  # advancing the clock models time passing while blocked


def test_rate_limit_blocks_third_call_in_window(rate_limits_fast):
    clk = FakeClock()
    gk = ApiGatekeeper(rate_limits_fast, clock=clk.now, sleep=clk.sleep)
    for _ in range(3):
        gk.execute(lambda: "ok")
    # rpm=2 → the 3rd call had to wait for the window to roll.
    assert any(s > 0 for s in clk.slept)


def test_queue_full_raises(rate_limits_fast):
    gk = ApiGatekeeper(rate_limits_fast, clock=lambda: 0.0, sleep=lambda s: None)
    gk._waiting = gk.queue_max  # simulate a saturated queue
    with pytest.raises(QueueFullError):
        gk.execute(lambda: "ok")


def test_retries_then_succeeds(rate_limits_fast):
    gk = ApiGatekeeper(rate_limits_fast, clock=lambda: 0.0, sleep=lambda s: None)
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        if calls["n"] == 1:
            raise ValueError("transient")
        return "ok"

    assert gk.execute(flaky) == "ok"
    assert calls["n"] == 2


def test_retries_exhausted_reraises(rate_limits_fast):
    gk = ApiGatekeeper(rate_limits_fast, clock=lambda: 0.0, sleep=lambda s: None)

    def always_fail():
        raise ValueError("nope")

    with pytest.raises(ValueError):
        gk.execute(always_fail)


def test_from_config_picks_service_and_status():
    rl = {"services": {"default": {"requests_per_minute": 9},
                       "ollama": {"requests_per_minute": 99}}}
    gk = ApiGatekeeper.from_config(rl, service="ollama")
    assert gk.rpm == 99
    status = gk.get_queue_status()
    assert status["queue_max"] == gk.queue_max
    # unknown service falls back to default
    assert ApiGatekeeper.from_config(rl, service="missing").rpm == 9
