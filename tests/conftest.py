"""Shared pytest fixtures (assignment §6.1)."""
from __future__ import annotations

import copy

import pytest

from src.config import load_config


@pytest.fixture
def cfg():
    """The real project configuration."""
    return load_config()


@pytest.fixture
def fast_cfg(cfg):
    """A small, fast variant: 3x3 board, 2 sub-games — quick deterministic runs."""
    c = copy.deepcopy(cfg)
    c["grid_size"] = [3, 3]
    c["num_games"] = 2
    c["max_moves"] = 8
    c["vision_radius"] = 1
    c["seed"] = 7
    # Hermetic e-mail tests: point Gmail OAuth at non-existent paths so the real
    # consent flow is never triggered even when google libs + a real
    # credentials.json are installed in the environment.
    c.setdefault("reporting", {})
    c["reporting"]["gmail_credentials"] = "/nonexistent/credentials.json"
    c["reporting"]["gmail_token"] = "/nonexistent/token.json"
    return c


@pytest.fixture
def rate_limits_fast():
    """Tiny rate-limit block for deterministic gatekeeper tests."""
    return {
        "requests_per_minute": 2,
        "concurrent_max": 1,
        "max_retries": 1,
        "retry_after_seconds": 0,
        "queue_max_depth": 2,
    }
