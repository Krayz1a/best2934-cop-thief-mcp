#!/usr/bin/env python3
"""Train the tabular Q-learning cop and plot learning curves (assignment §8, §9).

Self-contained training loop over the joint state (cop_cell, thief_cell): the cop
learns to capture a fleeing (heuristic) thief via the Bellman update in
``src.rl.q_table``. Produces ``assets/qlearning_curve.png`` (rolling capture rate
and steps-to-capture) and saves the learned table.

Run:  uv run python -m scripts.train_qlearning
"""
from __future__ import annotations

import random

from src.constants import DIRECTIONS, MOVE_ACTIONS
from src.game.board import GameState, apply_action
from src.rl.q_table import QTable

ROWS = COLS = 5
NCELLS = ROWS * COLS
EPISODES = 4000
MAX_STEPS = 40
EPSILON = 0.15
CAPTURE_REWARD, STEP_PENALTY = 10.0, -0.1


def _cheb(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def _idx(cop, thief):
    return (cop[0] * COLS + cop[1]) * NCELLS + (thief[0] * COLS + thief[1])


def _thief_flee(state: GameState, rng: random.Random) -> str:
    opts = []
    for name in [*MOVE_ACTIONS, "STAY"]:
        dr, dc = DIRECTIONS[name]
        nt = (state.thief[0] + dr, state.thief[1] + dc)
        if state.passable(nt):
            opts.append((name, nt))
    if rng.random() < 0.1:
        return rng.choice(opts)[0]
    return max(opts, key=lambda o: _cheb(o[1], state.cop))[0]


def _rolling(values, window=100):
    out, acc = [], 0.0
    from collections import deque
    buf: deque = deque()
    for v in values:
        buf.append(v)
        acc += v
        if len(buf) > window:
            acc -= buf.popleft()
        out.append(acc / len(buf))
    return out


def train(seed: int = 0):
    rng = random.Random(seed)
    q = QTable(NCELLS * NCELLS, len(MOVE_ACTIONS), learning_rate=0.2, discount_factor=0.95)
    captures, steps_hist = [], []
    for _ in range(EPISODES):
        cells = [(r, c) for r in range(ROWS) for c in range(COLS)]
        cop, thief = rng.choice(cells), rng.choice(cells)
        while _cheb(cop, thief) < 2:
            thief = rng.choice(cells)
        state = GameState(ROWS, COLS, cop, thief)
        captured, steps = False, 0
        while steps < MAX_STEPS:
            steps += 1
            s = _idx(state.cop, state.thief)
            a = rng.randrange(len(MOVE_ACTIONS)) if rng.random() < EPSILON else q.best_action(s)
            apply_action(state, "cop", f"MOVE_{MOVE_ACTIONS[a]}",
                         allow_diagonal=True, barriers_remaining=0)
            if state.captured():
                captured = True
                q.update(s, a, CAPTURE_REWARD, _idx(state.cop, state.thief), True)
                break
            apply_action(state, "thief", f"MOVE_{_thief_flee(state, rng)}",
                         allow_diagonal=True, barriers_remaining=0)
            done = state.captured()
            r = CAPTURE_REWARD if done else STEP_PENALTY
            q.update(s, a, r, _idx(state.cop, state.thief), done)
            if done:
                captured = True
                break
        captures.append(1.0 if captured else 0.0)
        steps_hist.append(steps)
    return q, captures, steps_hist


def main():
    q, captures, steps = train()
    final = sum(captures[-200:]) / 200
    print(f"trained {EPISODES} episodes; final capture rate (last 200): {final:.0%}")
    q.save("reports/q_table.json")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:  # noqa: BLE001
        print("matplotlib unavailable; skipped plot (table saved).")
        return 0
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4))
    ax1.plot(_rolling(captures))
    ax1.set_title("Capture rate (rolling 100)")
    ax1.set_xlabel("episode")
    ax1.set_ylabel("capture rate")
    ax1.set_ylim(0, 1.05)
    ax2.plot(_rolling(steps), color="tab:orange")
    ax2.set_title("Steps to capture (rolling 100)")
    ax2.set_xlabel("episode")
    ax2.set_ylabel("steps")
    fig.tight_layout()
    fig.savefig("assets/qlearning_curve.png", dpi=120)
    print("saved assets/qlearning_curve.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
