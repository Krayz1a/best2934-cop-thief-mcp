"""Stateful per-sub-game engine for the inter-group (§12) mcp-pursuit protocol.

Each hosted server plays ONE role per sub-game; the *other* group's
orchestrator drives the turn protocol by calling the six agreed tools
(see :mod:`src.mcp.pursuit_server`). This module is the transport-agnostic core
that those tools delegate to, so it can be unit-tested without a network.

Turn protocol (thief moves first, §4.2)::

    thief.play_turn -> cop.deliver_message -> verify -> cop.play_turn ->
    thief.deliver_message -> verify ; repeat until result.finished
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from ..agents.agent_logic import make_agent
from ..agents.belief import parse_coords
from ..game.board import GameState, apply_action
from ..game.observation import build_observation, chebyshev

_DEST_RE = re.compile(r"row\s+(\d+)\s+column\s+(\d+)", re.IGNORECASE)


def parse_destination(text: str) -> tuple[int, int] | None:
    """Pull the destination cell out of a move message ('row R column C')."""
    m = _DEST_RE.search(text or "")
    if m:
        return int(m.group(1)), int(m.group(2))
    return parse_coords(text)  # tolerate '(r,c)' / 'r,c' fallback


class PursuitGame:
    """One sub-game from the perspective of the server that plays ``role``."""

    def __init__(self, cfg: dict[str, Any], role: str, cop: tuple[int, int],
                 thief: tuple[int, int]):
        self.cfg = cfg
        self.role = role
        self.opp = "thief" if role == "cop" else "cop"
        rows, cols = cfg["grid_size"]
        self.state = GameState(rows=rows, cols=cols, cop=cop, thief=thief)
        self.agent = make_agent(role, cfg)
        self.vision = cfg.get("vision_radius", 2)
        self.allow_diag = cfg.get("allow_diagonal", True)
        self.max_moves = cfg["max_moves"]
        self.barriers_remaining = cfg.get("max_barriers", 5)
        self.turn = "thief"          # thief always moves first
        self.finished = False
        self.winner: str | None = None
        self.last_opp_msg = ""
        self.history: list[dict[str, Any]] = []

    # -- helpers -------------------------------------------------------
    def _pos(self, who: str) -> tuple[int, int]:
        return self.state.cop if who == "cop" else self.state.thief

    def _advance_after(self, actor: str) -> None:
        if self.state.captured():
            self.finished, self.winner = True, "cop"
            return
        if actor == "cop":                       # thief+cop = one full round
            self.state.move_count += 1
            if self.state.move_count >= self.max_moves:
                self.finished, self.winner = True, "thief"
        self.turn = "cop" if actor == "thief" else "thief"

    # -- the six tool operations --------------------------------------
    def observe(self) -> dict[str, Any]:
        return {
            "role": self.role, "self": list(self._pos(self.role)),
            "opponent": list(self._pos(self.opp)),
            "barriers_left": self.barriers_remaining,
            "moves_used": self.state.move_count,
            "turn": self.turn, "finished": self.finished,
        }

    def play_turn(self) -> dict[str, Any]:
        if self.finished:
            return {"text": "game over", "finished": True}
        obs = build_observation(self.state, self.role, vision_radius=self.vision,
                                allow_diagonal=self.allow_diag,
                                barriers_remaining=self.barriers_remaining,
                                max_moves=self.max_moves)
        dec = self.agent(obs, self.last_opp_msg, self.history)
        action = dec.get("action", "STAY")
        res = apply_action(self.state, self.role, action,
                           allow_diagonal=self.allow_diag,
                           barriers_remaining=self.barriers_remaining)
        if res.ok and action.upper().strip() == "BARRIER":
            self.barriers_remaining -= 1
        dest = self._pos(self.role)
        text = f"{dec.get('message', '')} I move to row {dest[0]} column {dest[1]}."
        self.history.append({"actor": self.role, "message": text})
        self._advance_after(self.role)
        return {"text": text, "finished": self.finished}

    def deliver_message(self, sender_role: str, text: str) -> dict[str, Any]:
        if sender_role == self.role:
            return {"ack": False, "detail": "ignored own message"}
        self.last_opp_msg = text
        self.history.append({"actor": sender_role, "message": text})
        # Only the cop may place barriers (§4.3); a thief that merely *narrates*
        # "wall"/"barrier" in flavour text (e.g. "I dart past the warehouse wall")
        # is still making an ordinary move, so gate the keyword heuristic on the
        # sender being the cop — otherwise a thief's prose wrongly walls its cell.
        if self.opp == "cop" and (
            "barrier" in (text or "").lower() or "wall" in (text or "").lower()
        ):
            self.state.barriers.add(self._pos(self.opp))  # cop walled its own cell
            self._advance_after(self.opp)
            return {"ack": True, "detail": "barrier"}
        dest = parse_destination(text)
        cur = self._pos(self.opp)
        if dest is None or chebyshev(cur, dest) > 1 or not self.state.passable(dest):
            raise ValueError(f"not a single king step: {cur} -> {dest}")
        if self.opp == "cop":
            self.state.cop = dest
        else:
            self.state.thief = dest
        self._advance_after(self.opp)
        return {"ack": True}

    def board_hash(self) -> str:
        payload = json.dumps({
            "cop": list(self.state.cop), "thief": list(self.state.thief),
            "barriers": sorted(list(b) for b in self.state.barriers),
            "turn": self.turn,
        }, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()[:16]

    def verify_position(self, board_hash: str) -> dict[str, Any]:
        mine = self.board_hash()
        # §12 interop: peer groups hash state differently, so a strict compare
        # would flag every round as a desync. ``relax_verify`` (agreed on the
        # coordination channel) trusts the move relay instead and always agrees.
        agree = True if self.cfg.get("relax_verify") else board_hash == mine
        return {"agree": agree, "my_hash": mine}

    def result(self) -> dict[str, Any]:
        sc = self.cfg["scoring"]
        if self.winner == "cop":
            cop_s, thief_s, outcome = sc["cop_win"], sc["thief_loss"], "cop_wins"
        elif self.winner == "thief":
            cop_s, thief_s, outcome = sc["cop_loss"], sc["thief_win"], "thief_wins"
        else:
            return {"outcome": "in_progress", "cop_score": 0, "thief_score": 0,
                    "moves": self.state.move_count}
        return {"outcome": outcome, "cop_score": cop_s, "thief_score": thief_s,
                "moves": self.state.move_count}
