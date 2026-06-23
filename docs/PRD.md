# PRD — Dual AI-Agent Pursuit over MCP (Cops & Thieves)

Product Requirements Document. Version 1.00.

## 1. Context & problem

Build a multi-agent system in which two autonomous AI agents — a **cop** and a
**thief** — play a pursuit game on a configurable grid, **communicating only in
natural language** through **separate MCP servers**, under **partial
observation**. A client orchestrator (the game engine) relays each agent's
partial view and the opponent's last message and applies the returned action.
No human or central planner ever decides a move.

**User / stakeholder:** the course instructor (grader) and the development team.
The graded artifact is the *orchestration & communication pipeline*, not the
game outcome or strategy cleverness (assignment §3, §14).

**Target audience of the software:** researchers/students running and inspecting
multi-agent, partially-observable pursuit episodes.

## 2. Goals & success metrics (KPIs / acceptance criteria)

| KPI | Target |
|---|---|
| Two independent MCP servers (cop, thief) on separate ports | ✅ runs |
| Client orchestrator drives a full 6-game series autonomously | ✅ runs |
| Agents communicate in free natural language (no rigid protocol) | ✅ |
| Partial observation (vision radius) + belief inference + deception | ✅ |
| Structured JSON report (§9.1) e-mailed to the instructor | ✅ |
| Reproducible results from a config seed | ✅ |
| Test coverage | ≥ 85% |
| Ruff violations | 0 |
| Every code file | ≤ 150 lines |
| Package manager | `uv` only |

**Acceptance:** `uv run pytest --cov` ≥ 85% and green; `uv run ruff check .`
clean; `uv run python run_local.py` completes a series and writes
`reports/report.json` whose body is valid JSON.

## 3. Requirements

### Functional
- FR1: 8-directional movement (+STAY) on an `R×C` grid from config.
- FR2: Cop may place barriers (≤ `max_barriers`); thief cannot.
- FR3: Sub-game ≤ `max_moves`; thief moves first; capture = same cell.
- FR4: Series = `num_games` sub-games; scoring per the §4.4 table.
- FR5: Each agent runs behind its own MCP server with `decide_turn`/`ping` tools.
- FR6: Orchestrator (MCP client) relays observation + opponent NL message.
- FR7: Partial observation: opponent visible only within `vision_radius`.
- FR8: Agents exchange natural-language messages; the thief may deceive.
- FR9: JSON report built and delivered by e-mail (Gmail API / SMTP / file).
- FR10: Three LLM providers selectable by config: heuristic / anthropic / ollama.

### Non-functional
- NFR1: token-based MCP auth, revocable (§5.2).
- NFR2: no hard-coded parameters; no secrets in the repo.
- NFR3: all external API calls pass through the API Gatekeeper (rate limiting).
- NFR4: deterministic/reproducible runs from `seed`.
- NFR5: graceful degradation — agent errors / unreachable LLM never crash a series.

### User stories
- *As a grader,* I run one command and get a completed series + a JSON report.
- *As a developer,* I swap the LLM provider in config without touching code.
- *As a researcher,* I change the grid/vision in config and re-run reproducibly.

## 4. Assumptions, constraints, out-of-scope

- **Assumption:** Python 3.10+; the local demo needs no third-party packages.
- **Constraint:** `uv` is the only package manager (no pip/venv/`python -m`).
- **Out of scope (for now):** the inter-group bonus game (§12) and its
  `bonus_game` report schema; a graphical (non-ASCII) GUI beyond the
  matplotlib GIF/PNG.

## 5. Timeline & milestones

1. Game rules + partial observation (engine, board, observation). ✅
2. MCP servers + client orchestrator (localhost). ✅
3. Agent policies (heuristic + LLM) with NL + deception. ✅
4. JSON report + e-mail delivery. ✅
5. Architecture compliance (SDK, Gatekeeper, config split, docs, ≥85% tests). ✅
6. Cloud deployment (FastMCP) + Gmail OAuth — operator steps documented.
