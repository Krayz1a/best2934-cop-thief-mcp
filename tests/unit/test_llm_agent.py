"""LLM-backed agent: parsing + heuristic fallback (§7)."""
from __future__ import annotations

from src.agents.llm import LLMError
from src.agents.llm_agent import LLMAgent


class StubLLM:
    def __init__(self, usable=True, reply="", raise_err=False):
        self.usable = usable
        self._reply = reply
        self._raise = raise_err

    def complete(self, system, user):
        if self._raise:
            raise LLMError("down")
        return self._reply


def _obs():
    return {
        "grid_size": [5, 5], "self_position": [2, 2], "max_moves": 25,
        "opponent_visible": True, "opponent_position": [2, 3],
        "legal_moves": ["N", "E", "S", "W", "STAY"], "can_place_barrier": True,
    }


def _agent(stub):
    return LLMAgent("cop", {"seed": 1}, stub)


def test_parse_valid_json():
    out = LLMAgent._parse('{"action":"MOVE_E","message":"hi","reasoning":"r"}',
                          ["MOVE_E", "STAY"])
    assert out["action"] == "MOVE_E" and out["message"] == "hi"


def test_parse_illegal_action_coerced():
    out = LLMAgent._parse('{"action":"MOVE_Z"}', ["MOVE_E", "STAY"])
    assert out["action"] == "STAY"


def test_parse_no_json_and_bad_json():
    assert LLMAgent._parse("no json here", ["STAY"]) is None
    assert LLMAgent._parse("{not valid}", ["STAY"]) is None


def test_uses_llm_decision_when_usable():
    a = _agent(StubLLM(reply='{"action":"MOVE_E","message":"m","reasoning":"r"}'))
    assert a(_obs(), "", [])["action"] == "MOVE_E"


def test_falls_back_when_not_usable():
    a = _agent(StubLLM(usable=False))
    assert a(_obs(), "", [])["action"].startswith(("MOVE_", "BARRIER", "STAY"))


def test_falls_back_on_junk_and_error():
    assert _agent(StubLLM(reply="garbage"))(_obs(), "", []) is not None
    assert _agent(StubLLM(raise_err=True))(_obs(), "", []) is not None
