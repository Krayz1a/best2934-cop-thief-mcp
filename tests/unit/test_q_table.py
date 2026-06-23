"""Optional tabular Q-learning (§8)."""
from __future__ import annotations

from src.rl.q_table import ACTIONS, QTable


def test_update_moves_value_toward_reward():
    q = QTable(num_states=25, learning_rate=0.5, discount_factor=0.9)
    before = q.q[0][0]
    td = q.update(state=0, action=0, reward=1.0, next_state=1, done=False)
    assert q.q[0][0] > before
    assert td != 0.0


def test_done_ignores_next_state():
    q = QTable(num_states=4)
    q.q[1] = [5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 5.0]
    q.update(state=0, action=0, reward=1.0, next_state=1, done=True)
    # with done=True the next-state max must not contribute
    assert q.q[0][0] == 0.1 * 1.0


def test_best_action_and_actions_vocab():
    q = QTable(num_states=2)
    q.q[0][3] = 9.0
    assert q.best_action(0) == 3
    assert len(ACTIONS) == 8


def test_save_and_load_roundtrip(tmp_path):
    q = QTable(num_states=3)
    q.q[0][0] = 1.23
    path = q.save(str(tmp_path / "q.json"))
    loaded = QTable.load(path)
    assert loaded.q[0][0] == 1.23
    assert loaded.num_states == 3
