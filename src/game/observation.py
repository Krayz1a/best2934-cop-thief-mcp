"""Partial-observation model (the "Partially Observable" in Dec-POMDP).

Each agent knows its own position exactly, but only sees the opponent when the
opponent is within ``vision_radius`` (Chebyshev / king distance). Otherwise the
opponent's location is hidden and the agent must *infer* it from the natural
language messages exchanged over MCP (which may be deceptive).
"""
from __future__ import annotations

from typing import Any

from .board import GameState, can_place_barrier, legal_move_directions


def chebyshev(a, b) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def build_observation(
    state: GameState,
    role: str,
    *,
    vision_radius: int,
    allow_diagonal: bool,
    barriers_remaining: int,
    max_moves: int,
    full_observability: bool = False,
) -> dict[str, Any]:
    """Return the (partial) observation dict handed to ``role``'s agent.

    When ``full_observability`` is set the opponent is always revealed (used to
    study the fully-observable, cop-win regime); otherwise the opponent is seen
    only within ``vision_radius``.
    """
    me = state.cop if role == "cop" else state.thief
    opp = state.thief if role == "cop" else state.cop
    opp_role = "thief" if role == "cop" else "cop"

    opponent_visible = full_observability or chebyshev(me, opp) <= vision_radius
    obs: dict[str, Any] = {
        "role": role,
        "grid_size": [state.rows, state.cols],
        "self_position": list(me),
        "vision_radius": vision_radius,
        "barriers_visible": sorted(
            list(b) for b in state.barriers if chebyshev(me, b) <= vision_radius
        ),
        "all_barriers_count": len(state.barriers),
        "move_index": state.move_count,
        "max_moves": max_moves,
        "moves_remaining": max_moves - state.move_count,
        "opponent_role": opp_role,
        "opponent_visible": opponent_visible,
        "opponent_position": list(opp) if opponent_visible else None,
        "legal_moves": legal_move_directions(state, role, allow_diagonal),
        "barriers_remaining": barriers_remaining,
    }
    if role == "cop":
        # §4.3: the cop places a barrier on its OWN cell (no direction needed).
        obs["can_place_barrier"] = can_place_barrier(state) and barriers_remaining > 0
    return obs
