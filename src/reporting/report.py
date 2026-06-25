"""Build the structured JSON game report (assignment §9.1).

The report body is pure JSON — no prose — so the grading system can ingest it
automatically (§9). This module produces the *internal game* report (§9.1); the
inter-group bonus report (§9.2) is built by :mod:`src.reporting.bonus_report`.
"""
from __future__ import annotations

import json
import os
from typing import Any

from ..game.engine import SeriesResult


def build_report(cfg: dict[str, Any], series: SeriesResult) -> dict[str, Any]:
    mcp = cfg.get("mcp", {})
    sc = cfg["scoring"]
    n = cfg["num_games"]
    # §4.4: the series is scored 3 games as cop + 3 as thief, so the best
    # achievable group total is cop_games*cop_win + thief_games*thief_win (=90).
    cop_games = n // 2
    max_possible = cop_games * sc["cop_win"] + (n - cop_games) * sc["thief_win"]
    report = {
        "report_type": "internal_game",
        "group_name": cfg.get("group_name", ""),
        "students": cfg.get("students", []),
        "github_repo": cfg.get("github_repo", ""),
        "cop_mcp_url": mcp.get("cop_url", ""),
        "thief_mcp_url": mcp.get("thief_url", ""),
        "timezone": cfg.get("timezone", "Asia/Jerusalem"),
        "num_games": n,
        "grid_size": cfg["grid_size"],
        "max_moves": cfg["max_moves"],
        "llm_provider": cfg.get("llm", {}).get("provider", "heuristic"),
        "sub_games": [g.to_dict() for g in series.sub_games],
        "totals": series.totals,
        "group_total": series.totals["cop"] + series.totals["thief"],
        "max_possible_score": max_possible,
        "technical_losses": sum(1 for g in series.sub_games if g.technical_loss),
    }
    return report


def save_report(report: dict[str, Any], path: str) -> str:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    return path


def save_transcripts(series: SeriesResult, path: str) -> str:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    payload = {
        "sub_games": [
            {**g.to_dict(), "transcript": g.transcript} for g in series.sub_games
        ]
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
    return path
