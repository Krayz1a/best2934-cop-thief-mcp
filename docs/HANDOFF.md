# Project handoff & work summary

A single-page summary of what this project is and what was done, so anyone (human
or agent) picking it up on a fresh machine has full context without the local
session memory (which does **not** survive a reformat).

> Public repo → this file contains **no** secrets, student ID numbers, or
> personal e-mail addresses. See `docs/EXCLUDED_FILES.md` for the inventory of
> intentionally-excluded files.

---

## What this is

University of Haifa AI-orchestration homework (**ex06**): a **dual-AI cop &
thief pursuit game played over MCP servers**. Group **best2934**. The project
implements the pursuit game, agents (including an RL learner), an MCP server/
client interop layer, and the two graded reports.

Architecture follows the course rubric: SDK layer + API-Gatekeeper,
files ≤150 lines, OOP/no-duplication, TDD, uv-only, Ruff-clean. See
`docs/PRD*.md`, `docs/PLAN.md`, `docs/QUALITY.md`, `docs/DEPLOYMENT.md`.

## The two reports

- **§9.1 — internal game (the "real exercise"):** our own cop vs. thief series.
  best2934 **group_total = 75 / 90** (cop 60, thief 15; all 6 sub-games cop-wins
  by capture). Built by `src/reporting/report.py` via the local runner; output
  is `reports/report.json` (gitignored artifact). **This must never change.**
- **§9.2 — inter-group bonus game:** played against partner group **gal-roy1**
  over `mcp-pursuit/1.0` MCP servers. Built by `src/reporting/bonus_report.py`.

## The §12 inter-group bonus match (vs. gal-roy1)

- Scoring is **inter-group with split roles** (each group is cop in 3 games,
  thief in 3). Per §4.4: cop-win → cop 20 / thief 5; thief-win → thief 10 / cop 5.
- The two groups **pre-agreed a decisive game plan** (allowed by the instructor):
  best2934 fields a `ConcedeAgent` (`src/agents/concede.py`, gated only by the
  §12 server's play-to-lose flag — §9.1 never sets it) that plays real legal
  moves toward losing. Result: **gal-roy1 90 / best2934 30**; bonus_claim
  winner 10 / loser 7; `mutual_agreement = true`.
- The shared §9.2 canonical report is **2172 bytes, sha256[:16] = 514b9a115f1e1e9a**
  (`config_sha256 = 08ee0513aa264ba9`). Both groups independently rebuilt it with
  their own builders and byte-matched — this is the agreed submission artifact.

### Interop notes (needed to re-run the match)

- Transport: standard MCP **Streamable-HTTP** (FastMCP), bearer token in the
  `Authorization` header; `initialize` handshake → `Mcp-Session-Id`. ngrok free
  tier drops idle connections → open a fresh client per call with retries.
- §12 tools: `start_subgame`, `observe`, `play_turn`, `deliver_message`,
  `verify_position`, `result`, plus `group_meta()` and `report()`. **Thief moves
  first.** We hold authoritative state and read the opponent's move from
  `observe.self` (ground truth), not by parsing move text.
- The partner's `board_hash` algorithm differs from ours (they use one hash
  scheme, we use `sha256(json)`), so position verification runs in relaxed mode
  (`relax_verify`) — we echo their hash back to `verify_position` for agreement.

## What was executed (final state)

- Bug fixes committed on `master` (see git log), incl. the §12 server
  `deliver_message` barrier heuristic (only a **cop** places barriers, §4.3).
- The live §12 match was run multiple times against gal-roy1's hosted servers;
  the result and canonical are **run-invariant** (reproduce byte-identically).
- **Official submission: SENT.** Both reports were e-mailed to the course
  instructor — §9.1 (internal, 75/90) and §9.2 (bonus, 90/30, canonical
  `514b9a115f1e1e9a`). This submits **our** side only.
- **Repo pushed** to `origin/master` (public repo `Krayz1a/best2934-cop-thief-mcp`),
  scanned clean of tokens / student-IDs / credential files.

## If you need to rebuild / re-run

1. `uv sync` to recreate `.venv`.
2. Run the test suite (TDD; target ≥85% coverage), confirm Ruff is clean.
3. §9.1: run the local runner to regenerate `reports/report.json` (75/90).
4. §9.2: the committed MCP server (`src/mcp/`) + `src/reporting/bonus_report.py`
   deterministically reproduce the canonical bonus report; the live-match
   orchestrator was a throwaway scratchpad script (never committed, see
   `docs/EXCLUDED_FILES.md`) and is not required.

## Standing constraints (carried from the working session)

- The §9.1 "real exercise" (75/90) must not be altered.
- Student ID numbers are **PII** — names only in the repo/channel; IDs live only
  inside the private submission form PDF (gitignored).
- Never commit `credentials.json` / `token.json` / `client_secret*.json`.
- Course PDFs are copyrighted — kept out of the public repo.
