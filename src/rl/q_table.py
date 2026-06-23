"""Optional tabular Q-learning (assignment §8).

Provided as the optional reinforcement-learning component. It implements the
Bellman update from the spec without any heavy dependency (plain lists instead
of numpy), so it runs in a stdlib-only environment. It is **not** wired into the
default series — enable ``rl.enabled`` and train separately if you want a
learned policy and learning curves for the README.

State  s : flattened cell index  r * cols + c   (0 .. rows*cols-1)
Action a : index into the movement-direction list
Reward r : +capture / -step, as defined by your training loop.
"""
from __future__ import annotations

import json
import os

from ..constants import MOVE_ACTIONS as ACTIONS  # 8 king moves (single source)


class QTable:
    def __init__(self, num_states: int, num_actions: int = len(ACTIONS),
                 learning_rate: float = 0.1, discount_factor: float = 0.9):
        self.num_states = num_states
        self.num_actions = num_actions
        self.lr = learning_rate
        self.gamma = discount_factor
        self.q: list[list[float]] = [[0.0] * num_actions for _ in range(num_states)]

    def best_action(self, state: int) -> int:
        row = self.q[state]
        return max(range(self.num_actions), key=lambda a: row[a])

    def update(self, state: int, action: int, reward: float, next_state: int, done: bool) -> float:
        """Bellman temporal-difference update (spec §8.2).

        Q(s,a) <- Q(s,a) + α [ r + γ max_a' Q(s',a') - Q(s,a) ]
        """
        best_next_q = 0.0 if done else max(self.q[next_state])
        td_target = reward + self.gamma * best_next_q
        td_error = td_target - self.q[state][action]
        self.q[state][action] += self.lr * td_error
        return td_error

    def save(self, path: str) -> str:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"q": self.q, "lr": self.lr, "gamma": self.gamma}, fh)
        return path

    @classmethod
    def load(cls, path: str) -> QTable:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        t = cls(len(data["q"]), len(data["q"][0]), data["lr"], data["gamma"])
        t.q = data["q"]
        return t
