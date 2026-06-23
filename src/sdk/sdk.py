"""SDK layer — the single entry point for all business logic (assignment §4.1).

Every consumer (the CLI runner, a future GUI/REST front-end, tests, or a
third-party integration) drives the system through :class:`GameSDK` and never
reaches into the domain/infrastructure modules directly. The SDK orchestrates
the domain services (game engine, MCP orchestrator, reporting) and exposes a
small, stable surface.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..game.series import SeriesResult
from ..orchestrator.client import run_inprocess, run_over_mcp
from ..reporting.gmail_sender import send_report
from ..reporting.report import build_report, save_report, save_transcripts
from ..shared.version import __version__


class GameSDK:
    """High-level operations for the Cop & Thief pursuit pipeline."""

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg
        self.version = __version__

    def run_series(self, *, mode: str = "http",
                   on_turn: Callable | None = None,
                   launch_servers: bool = True) -> SeriesResult:
        """Run a full series. ``mode='http'`` drives the two MCP servers via the
        client orchestrator; ``mode='inprocess'`` runs the agents locally."""
        if mode == "inprocess":
            return run_inprocess(self.cfg, on_turn=on_turn)
        if mode == "http":
            return run_over_mcp(self.cfg, launch_servers=launch_servers, on_turn=on_turn)
        raise ValueError(f"unknown mode {mode!r} (expected 'http' or 'inprocess')")

    def build_report(self, series: SeriesResult) -> dict[str, Any]:
        """Build the structured JSON game report (§9.1)."""
        return build_report(self.cfg, series)

    def save_report(self, report: dict[str, Any], path: str = "reports/report.json") -> str:
        return save_report(report, path)

    def save_transcripts(self, series: SeriesResult,
                         path: str = "reports/transcripts.json") -> str:
        return save_transcripts(series, path)

    def deliver_report(self, report: dict[str, Any]) -> tuple[str, str]:
        """E-mail the JSON report per config (Gmail API / SMTP / file)."""
        return send_report(report, self.cfg)
