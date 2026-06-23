# TODO — Task tracking

Status: `[x]` done · `[~]` in progress · `[ ]` not started. Version 1.00.

## Phase 1 — Game rules & partial observation
- [x] Grid / king-moves / barriers / win checks (`game/board.py`) — DoD: unit tests green
- [x] Partial-observation model with vision radius (`game/observation.py`) — DoD: visibility tests
- [x] Sub-game + series + scoring (`game/subgame.py`, `series.py`) — DoD: totals test

## Phase 2 — MCP transport
- [x] stdlib JSON-RPC MCP server, role-parameterized, token auth (`mcp/server.py`)
- [x] MCP client (`mcp/client.py`) — DoD: ping + decide_turn integration test
- [x] FastMCP server for cloud (`mcp/fastmcp_server.py`)

## Phase 3 — Agents (NL + deception)
- [x] Belief tracking + NL parsing (`agents/belief.py`)
- [x] Heuristic cop/thief policy with search patrol + deception (`agents/heuristic.py`)
- [x] LLM-backed policy with heuristic fallback (`agents/llm_agent.py`, `llm.py`)

## Phase 4 — Orchestration & reporting
- [x] Orchestrator: inprocess + over-MCP (`orchestrator/client.py`)
- [x] JSON report builder (`reporting/report.py`) — DoD: schema fields present
- [x] Gmail API / SMTP / file delivery (`reporting/gmail_sender.py`)
- [x] Visualizer: ASCII always, GIF/PNG with matplotlib (`gui/visualizer.py`)

## Phase 5 — Course architecture compliance
- [x] `uv` adoption (`pyproject.toml`, `uv.lock`), Ruff config
- [x] config/ split + versioning (`shared/version.py`, `constants.py`)
- [x] SDK layer (`sdk/sdk.py`); CLI delegates to it
- [x] API Gatekeeper (`shared/gatekeeper.py`); LLM calls routed through it
- [x] Files ≤150 lines (split engine + agent_logic)
- [x] docs/ (PRD, PLAN, TODO, per-mechanism PRDs)
- [x] Test coverage ≥85% — DoD: `uv run pytest --cov` passes the gate
- [x] Ruff 0 violations
- [x] Git repository with meaningful history

## Phase 6 — Rubric "excellence" items
- [x] Prompt-engineering log (`docs/PROMPTS.md`)
- [x] Q-learning training run + learning-curve plots (`scripts/train_qlearning.py`,
      `assets/qlearning_curve.png`) — capture rate → ~100%
- [x] Sensitivity analysis + graphs (`scripts/sensitivity.py`, `assets/sensitivity.png`)
- [x] Results analysis notebook (`notebooks/analysis.ipynb`)
- [x] Cost & token accounting (`src/shared/cost.py`, `scripts/cost_report.py`)
- [x] ISO/IEC 25010 quality mapping (`docs/QUALITY.md`)
- [x] Cloud-deployment scaffolding: `Dockerfile`, `docker-compose.yml`, `docs/DEPLOYMENT.md`

## Phase 7 — Needs your input / accounts (cannot be done in-repo)
- [x] Gmail OAuth working — real e-mail sent (to the test address)
- [ ] Fill real metadata in `config/setup.json`: `group_name`, `students`,
      `github_repo` (currently placeholders)
- [ ] Push to a GitHub remote (`gh` is installed; needs your GitHub login)
- [ ] Actually deploy the two FastMCP servers to a public host + set the URLs
      (image/compose/guide ready; needs your hosting account)
- [ ] Send the report to the instructor's address (intentionally left to you)

## Out of scope (deliberately)
- [ ] Inter-group bonus game (§12) and the `bonus_game` report schema
