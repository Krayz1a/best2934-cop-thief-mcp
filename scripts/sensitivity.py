#!/usr/bin/env python3
"""Parameter sensitivity analysis (assignment §9.1).

One-at-a-time (OAT) sweeps of two key parameters and their effect on the cop
win rate (heuristic agents): the vision radius (on a 5x5) and the board size
(at vision 2). Saves ``assets/sensitivity.png`` and prints a small table.

Run:  uv run python -m scripts.sensitivity
"""
from __future__ import annotations

import copy

from src.config import load_config
from src.orchestrator.client import run_inprocess

SEEDS = range(8)


def _cop_win_rate(base: dict, **overrides) -> float:
    wins = total = 0
    for seed in SEEDS:
        cfg = copy.deepcopy(base)
        cfg.update(overrides)
        cfg["seed"] = seed
        res = run_inprocess(cfg)
        wins += sum(1 for g in res.sub_games if g.winner == "cop")
        total += len(res.sub_games)
    return wins / total


def sweep_vision(base):
    return {v: _cop_win_rate(base, vision_radius=v, grid_size=[5, 5]) for v in (1, 2, 3, 4)}


def sweep_grid(base):
    return {n: _cop_win_rate(base, vision_radius=2, grid_size=[n, n]) for n in (5, 7, 9)}


def main():
    base = load_config()
    base["num_games"] = 6
    vision = sweep_vision(base)
    grid = sweep_grid(base)

    print("vision_radius -> cop win rate:", {k: f"{v:.0%}" for k, v in vision.items()})
    print("grid NxN (vision 2) -> cop win rate:", {k: f"{v:.0%}" for k, v in grid.items()})

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:  # noqa: BLE001
        print("matplotlib unavailable; skipped plot.")
        return 0
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))
    ax1.plot(list(vision), [vision[k] for k in vision], "o-")
    ax1.set_title("Cop win rate vs vision radius (5x5)")
    ax1.set_xlabel("vision_radius")
    ax1.set_ylabel("cop win rate")
    ax1.set_ylim(0, 1.05)
    ax1.set_xticks(list(vision))
    ax2.bar([str(k) for k in grid], [grid[k] for k in grid], color="tab:green")
    ax2.set_title("Cop win rate vs board size (vision 2)")
    ax2.set_xlabel("grid NxN")
    ax2.set_ylabel("cop win rate")
    ax2.set_ylim(0, 1.05)
    fig.tight_layout()
    fig.savefig("assets/sensitivity.png", dpi=120)
    print("saved assets/sensitivity.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
