#!/usr/bin/env python3
"""Token & cost report for an LLM-played series (assignment §11).

Estimates token usage and cost for running a full 6-game series with both agents
on an LLM, using representative prompt sizes and call counts, and writes a
breakdown table to ``assets/cost_report.md``. Heuristic/`agent_sdk` runs incur no
API token cost; this models the metered ``anthropic`` provider.

Run:  uv run python -m scripts.cost_report
"""
from __future__ import annotations

import os

from src.shared.cost import CostTracker

# Representative per-call sizes (measured from the agent prompts) and volume.
SYSTEM_TOKENS = 300        # system prompt
USER_TOKENS = 450          # observation + dialogue payload
OUTPUT_TOKENS = 80         # short JSON reply
CALLS_PER_SERIES = 100     # ~ avg moves * 2 plies * 6 games (early captures)


def build_tracker(model: str = "claude-opus-4-8") -> CostTracker:
    t = CostTracker()
    for _ in range(CALLS_PER_SERIES):
        t.record(model, input_tokens=SYSTEM_TOKENS + USER_TOKENS, output_tokens=OUTPUT_TOKENS)
    return t


def main():
    lines = ["# Token & Cost Report (§11)", "",
             f"Model assumption: per call ~{SYSTEM_TOKENS + USER_TOKENS} input + "
             f"{OUTPUT_TOKENS} output tokens; ~{CALLS_PER_SERIES} calls per 6-game series.", "",
             "| Model | Calls | Input tokens | Output tokens | Cost (USD) |",
             "|---|---|---|---|---|"]
    for model in ("claude-opus-4-8", "claude-sonnet-4-6", "claude-haiku-4-5"):
        row = build_tracker(model).breakdown()[0]
        lines.append(f"| {row['model']} | {row['calls']} | {row['input_tokens']} | "
                     f"{row['output_tokens']} | ${row['cost_usd']} |")
    lines += ["", "Optimisation levers (§11): prefer a cheaper model for the thief, "
              "cap `max_moves`, cache the static system prompt, and use the free "
              "`heuristic`/`agent_sdk` providers for development."]
    os.makedirs("assets", exist_ok=True)
    with open("assets/cost_report.md", "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print("\nsaved assets/cost_report.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
