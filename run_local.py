#!/usr/bin/env python3
"""End-to-end local runner (CLI consumer of the SDK).

This is a thin presentation layer: it parses flags, builds the visualiser, and
calls :class:`~src.sdk.sdk.GameSDK` for all business logic (§4.1 — consumers hold
no domain logic). Default flow (§6 step 1, Localhost):

  1. SDK launches two independent MCP servers and drives a full series.
  2. Save the JSON report + transcripts.
  3. Render the pursuit (GIF if matplotlib is present, else ASCII).
  4. Optionally e-mail the JSON report to the instructor (§9).

Usage::

    uv run python run_local.py                 # MCP servers + orchestrator
    uv run python run_local.py --mode inprocess
    uv run python run_local.py --live          # stream the board each turn
    uv run python run_local.py --send-email    # force-send the JSON report
"""
from __future__ import annotations

import argparse
import json
import sys

from src.config import load_config
from src.gui.visualizer import Recorder
from src.sdk.sdk import GameSDK


def _parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default=None)
    ap.add_argument("--mode", choices=["http", "inprocess"], default="http")
    ap.add_argument("--live", action="store_true", help="print the board each turn")
    ap.add_argument("--send-email", action="store_true", help="force-send the report")
    ap.add_argument("--no-email", action="store_true", help="never send e-mail")
    return ap.parse_args(argv)


def main(argv=None):
    args = _parse_args(argv)
    cfg = load_config(args.config)
    if args.send_email:
        cfg.setdefault("reporting", {})["send_email"] = True
    if args.no_email:
        cfg.setdefault("reporting", {})["send_email"] = False

    sdk = GameSDK(cfg)
    recorder = Recorder(cfg, live=args.live)
    print(f"=== Cop & Thief MARL (SDK v{sdk.version}) — "
          f"provider={cfg['llm']['provider']} mode={args.mode} ===")
    series = sdk.run_series(mode=args.mode, on_turn=recorder.on_turn)

    print("\n--- Sub-game results (group scored as cop in first half, thief in second) ---")
    for g in series.sub_games:
        print(f"  game {g.index}: {g.winner:5s} by {g.reason:7s} "
              f"in {g.moves_used:2d} moves  (cop {g.cop_score} / thief {g.thief_score}) "
              f"[as {g.scored_role}: +{g.group_points()}]")
    print(f"--- Totals: cop {series.totals['cop']} | thief {series.totals['thief']} "
          f"| group {series.group_total} / 90 ---")

    report = sdk.build_report(series)
    print(f"\nReport      -> {sdk.save_report(report)}")
    print(f"Transcripts -> {sdk.save_transcripts(series)}")
    print(f"ASCII frames-> {recorder.save_ascii('reports/pursuit_ascii.txt')}")
    gif = recorder.save_gif("reports/pursuit.gif")
    png = recorder.save_png("reports/pursuit_final.png")
    print(f"GIF         -> {gif}" if gif else
          "(matplotlib not installed — `uv sync --extra viz` for GIF/PNG)")
    if png:
        print(f"PNG         -> {png}")

    method, detail = sdk.deliver_report(report)
    print(f"\nReport delivery: {method} — {detail}")
    print(f"Recipient: {cfg.get('report_recipient')}")
    print("\nReport JSON:\n" + json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
