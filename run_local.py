#!/usr/bin/env python3
"""End-to-end local runner for the Cop & Thief MCP pursuit game.

Default flow (assignment §6 step 1 — local Localhost run):
  1. Launch two independent MCP servers (cop + thief) on separate ports.
  2. The orchestrator (MCP client) drives a full series of sub-games, relaying
     partial observations and natural-language messages between the agents.
  3. Save the structured JSON report and full transcripts.
  4. Render the pursuit (GIF if matplotlib is available, else ASCII).
  5. Optionally e-mail the JSON report to the instructor (§9).

Usage::

    python run_local.py                 # MCP servers + orchestrator (default)
    python run_local.py --mode inprocess
    python run_local.py --live          # stream the board each turn
    python run_local.py --send-email    # force-send the JSON report
"""
from __future__ import annotations

import argparse
import json
import sys

from src.config import load_config
from src.gui.visualizer import Recorder
from src.orchestrator.client import run_inprocess, run_over_mcp
from src.reporting.gmail_sender import send_report
from src.reporting.report import build_report, save_report, save_transcripts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default=None)
    ap.add_argument("--mode", choices=["http", "inprocess"], default="http",
                    help="http = two MCP servers + orchestrator (default); "
                         "inprocess = agents in this process")
    ap.add_argument("--live", action="store_true", help="print the board each turn")
    ap.add_argument("--send-email", action="store_true",
                    help="force-send the JSON report regardless of config")
    ap.add_argument("--no-email", action="store_true", help="never send e-mail")
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    if args.send_email:
        cfg.setdefault("reporting", {})["send_email"] = True
    if args.no_email:
        cfg.setdefault("reporting", {})["send_email"] = False

    recorder = Recorder(cfg, live=args.live)

    print(f"=== Cop & Thief MARL — provider={cfg['llm']['provider']} mode={args.mode} ===")
    if args.mode == "inprocess":
        series = run_inprocess(cfg, on_turn=recorder.on_turn)
    else:
        series = run_over_mcp(cfg, on_turn=recorder.on_turn)

    # --- results -------------------------------------------------------
    print("\n--- Sub-game results ---")
    for g in series.sub_games:
        print(f"  game {g.index}: {g.winner:5s} by {g.reason:7s} "
              f"in {g.moves_used:2d} moves  (cop {g.cop_score} / thief {g.thief_score})")
    print(f"--- Totals: cop {series.totals['cop']} | thief {series.totals['thief']} ---")

    # --- artifacts -----------------------------------------------------
    report = build_report(cfg, series)
    rpath = save_report(report, "reports/report.json")
    tpath = save_transcripts(series, "reports/transcripts.json")
    apath = recorder.save_ascii("reports/pursuit_ascii.txt")
    print(f"\nReport      -> {rpath}")
    print(f"Transcripts -> {tpath}")
    print(f"ASCII frames-> {apath}")
    gif = recorder.save_gif("reports/pursuit.gif")
    png = recorder.save_png("reports/pursuit_final.png")
    if gif:
        print(f"GIF         -> {gif}")
    if png:
        print(f"PNG         -> {png}")
    if not gif:
        print("(matplotlib not installed — install requirements.txt for GIF/PNG output)")

    # --- email ---------------------------------------------------------
    method, detail = send_report(report, cfg)
    print(f"\nReport delivery: {method} — {detail}")
    print(f"Recipient: {cfg.get('report_recipient')}")

    print("\nReport JSON:\n" + json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
