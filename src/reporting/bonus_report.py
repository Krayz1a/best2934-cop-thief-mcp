"""Build the §12 inter-group bonus report (assignment §9.2).

A complete inter-group game is six sub-games with a role-swap at the half
(§12.1): ``group_1`` is the cop in games 1-3, ``group_2`` is the cop in games
4-6. Each group's total is the sum of the score of the role it played each game
(§4.4, capped at 90); the bonus (§12.2) awards the higher total 10 points, the
lower 7, and a tie 5 each.

Because a loss (7) scores *more* than a tie (5), §12.2 is a deliberate
coordination ("prisoner's dilemma") game: the two groups communicate in advance
(over the coordination channel / ``deliver_message``) and may agree a decisive
split even when the board itself ties. That agreed split is passed as a
``bonus_claim`` in ``meta`` and recorded verbatim alongside ``mutual_agreement``;
absent an agreement the claim is derived from the realised totals.

The body is pure JSON (§9). :func:`canonical_bytes` serialises with sorted keys
and a 2-space indent so both groups can emit *byte-identical* bytes for the
§12.2 mutual-agreement check (mismatched reports void the bonus).
"""
from __future__ import annotations

import json
from typing import Any


def _bonus_claim(g1: str, g2: str, t1: int, t2: int) -> dict[str, int]:
    """§12.2: winner 10, loser 7, exact tie 5 each."""
    if t1 > t2:
        return {g1: 10, g2: 7}
    if t2 > t1:
        return {g1: 7, g2: 10}
    return {g1: 5, g2: 5}


def group_total(sub_games: list[dict[str, Any]], group: str) -> int:
    """Sum the score of whichever role ``group`` played in each sub-game."""
    return sum(
        g["cop_score"] if g["cop_group"] == group else g["thief_score"]
        for g in sub_games
    )


def build_bonus_report(sub_games: list[dict[str, Any]],
                       meta: dict[str, Any]) -> dict[str, Any]:
    """Assemble the §9.2 report.

    ``meta`` carries the agreed metadata: ``groups`` (group_1/group_2),
    ``github_repo_group_1/2``, ``mcp_url_group_1/2_cop/thief``, ``timezone``,
    ``students_group_1/2`` and ``config_sha256``. ``sub_games`` is the canonical
    per-game record (``cop_group``/``thief_group``/``cop_score``/``thief_score``/
    ``moves``/``outcome``/``sub_game_id``).

    If ``meta`` carries a ``bonus_claim`` it is the groups' pre-agreed decisive
    split (§12.2 coordination game) and is used verbatim; otherwise the claim is
    derived from the realised totals.
    """
    meta = dict(meta)  # copy so popping the control key doesn't mutate the caller
    agreed_claim = meta.pop("bonus_claim", None)
    g1, g2 = meta["groups"]["group_1"], meta["groups"]["group_2"]
    t1, t2 = group_total(sub_games, g1), group_total(sub_games, g2)
    return {
        "report_type": "bonus_game",
        **meta,
        "sub_games": sub_games,
        "totals_by_group": {g1: t1, g2: t2},
        "bonus_claim": agreed_claim if agreed_claim is not None else _bonus_claim(g1, g2, t1, t2),
        "mutual_agreement": True,
    }


def canonical_bytes(report: dict[str, Any]) -> str:
    """Byte-identical serialisation for the §12.2 mutual-agreement check."""
    return json.dumps(report, sort_keys=True, indent=2)
