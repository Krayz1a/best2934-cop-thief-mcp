# Dual AI-Agent Pursuit over MCP — Cops & Thieves (HW6)

A multi-agent system in which **two autonomous AI agents** — a *cop* and a
*thief* — play a pursuit game on a configurable grid, **communicating only in
natural language** through **separate MCP servers**, under **partial
observation**. The game engine acts as the **MCP client / orchestrator**: it
relays each agent's partial view and the opponent's last natural-language
message, and applies the action the agent returns. Neither the orchestrator nor
a human ever decides a move (assignment §3).

> Per the assignment, the graded artifact is the **orchestration and
> communication pipeline**, not who wins or the cleverness of the strategy
> (§3, §14). This repository delivers the full end-to-end pipeline: two
> independent agent servers, a client orchestrator, partial observation,
> natural-language (and deceptive) messaging, scoring, a structured JSON
> report, automated e-mail delivery, and visualization.

---

## 1. Quick start (zero dependencies)

This project uses **`uv`** as its only package manager (course requirement —
no `pip`/`venv`/`python -m`). The local demo needs no dependencies at all (it
runs on the Python 3.10+ standard library); `uv` just provides the runner and
the dev tools (pytest, ruff). Set it up once:

```bash
uv sync                  # create the env + install dev tools (writes uv.lock)
```

Run the demo — it launches the two MCP servers on separate ports and drives a
full 6-game series through the orchestrator:

```bash
uv run python run_local.py              # two MCP servers + orchestrator (default)
uv run python run_local.py --live       # also stream the board + dialogue each turn
uv run python run_local.py --mode inprocess   # agents in one process (quick runs)
uv run pytest --cov                     # tests + coverage
uv run ruff check .                     # lint (0 violations required)
```

Outputs land in `reports/`:

| File | Contents |
|---|---|
| `report.json` | the structured JSON game report (§9.1) |
| `transcripts.json` | every turn: action, NL message, reasoning, positions, barriers |
| `pursuit_ascii.txt` | ASCII render of each turn (+ the agents' messages) |
| `pursuit.gif`, `pursuit_final.png` | rendered pursuit (only with the `viz`/`cloud` extra) |

To enable the production paths (FastMCP, Claude API, GIF/PNG, Gmail):
`uv sync --extra cloud`.

---

## 2. Architecture

```
        ┌──────────────────────── Orchestrator (MCP client) ────────────────────────┐
        │  game engine: turn order, win checks, scoring, JSON report, e-mail, GUI    │
        └───────────────┬───────────────────────────────────┬───────────────────────┘
                        │ tool call: decide_turn(obs, msg)   │ tool call: decide_turn(obs, msg)
                        ▼ (JSON-RPC / MCP over HTTP)          ▼
        ┌────────────────────────────┐        ┌────────────────────────────┐
        │   COP MCP server (:8801)    │        │  THIEF MCP server (:8802)   │
        │   own agent + LLM/heuristic │        │   own agent + LLM/heuristic │
        └────────────────────────────┘        └────────────────────────────┘
```

* Each agent is an **independent server** with its **own** decision logic and
  LLM. They are *not* coupled — the only thing crossing the wire is a partial
  observation in and an `{action, message}` out. The agents address each other
  purely through **free natural-language messages** (§5.1), never a rigid
  numeric protocol.
* Two server implementations are provided:
  * `src/mcp/server.py` — **dependency-free** JSON-RPC-over-HTTP server. This is
    what the local demo runs, so the full client/server architecture can be
    graded with zero installs.
  * `src/mcp/fastmcp_server.py` — **protocol-compliant FastMCP** server for the
    production/cloud path (§5, §6).
* Both enforce **bearer-token auth** (§5.2). Set `MCP_AUTH_TOKEN` on the server
  to a value the client does not have to simulate a **revoked** token — the
  server then returns `401`.

---

## 3. Formal model — Dec-POMDP (§11)

The pursuit is a **Decentralized Partially Observable Markov Decision Process**

```
        ⟨ n, S, {Aᵢ}, P, R, {Ωᵢ}, O, γ ⟩
```

| Symbol | Meaning in this game |
|---|---|
| **n** | Number of agents = **2** (cop, thief). |
| **S** | State space: `(cop_cell, thief_cell, barrier_set)` over an `R×C` grid. With `k` placed barriers, `|S| ≤ (RC)² · 2^{RC}`. |
| **Aᵢ** | Action sets. Thief: 8 king-moves + `STAY` (9). Cop: the same 9 **plus** `BARRIER` (place a barrier on its own cell, §4.3) = 10. |
| **P** | Transition `P(s'│s, a_cop, a_thief)`: deterministic move/barrier resolution with illegal actions coerced to `STAY` (`src/game/board.py`). |
| **R** | Reward = the scoring table below (capture / evasion outcomes). |
| **Ωᵢ** | Observation space: own cell (exact) + opponent cell **iff** within `vision_radius` (Chebyshev) + locally visible barriers + the opponent's last NL message. |
| **O** | Observation function `O(o│s)`: reveals the opponent only inside the vision radius; otherwise the opponent component is `None` and the agent must infer it (`src/game/observation.py`). |
| **γ** | Discount factor (used only by the optional Q-learning component, §8). |

**Partial observability is the crux.** With `vision_radius` smaller than the
board, agents start out *blind* to each other and must reconstruct a *belief*
about the opponent's location from (a) direct sightings and (b) the opponent's
free-text messages — which **may be deceptive**. See §6.

---

## 4. Game rules & scoring (§4)

* **Board:** `R×C` grid (default `5×5`), fully driven by config — no hard-coded
  size. Movement is 8-directional (diagonals allowed) plus `STAY`.
* **Sub-game:** up to `max_moves` (25) rounds; the **thief moves first**, then
  the cop. Capture is checked after every ply.
* **Full series:** `num_games` (6) sub-games. Per §4.4 the series is scored by
  role — the group counts as the **cop** in the first half and the **thief** in
  the second — so the group total is `cop-role points + thief-role points`.
* **Cop win:** the cop lands on the thief's exact cell (capture).
* **Thief win:** the thief survives all 25 moves uncaught.
* **Barriers (§4.3):** instead of moving, the cop may place a barrier on the
  cell **it currently stands on**; that cell becomes impassable to **both**
  agents thereafter (like a wall — it can no longer be *entered*, though the cop
  may step off it on a later turn). Max 5/sub-game; the thief cannot place barriers.

| Outcome | Cop | Thief |
|---|---|---|
| Cop wins (capture) | **20** | 5 |
| Thief wins (evades) | 5 | **10** |

Max for a group across a 6-game series = `90` (3×20 as cop + 3×10 as thief);
min = `30` (3×5 + 3×5). `totals.cop` sums only the cop-role games (≤60) and
`totals.thief` only the thief-role games (≤30); `group_total = cop + thief ≤ 90`.

---

## 5. Natural-language communication & deception (§5.1)

Every turn each agent emits a one-line **natural-language message** that the
opponent receives the next turn. When an agent cannot *see* its opponent, that
message is its only source of information about the opponent's position — and it
is allowed to lie. In this implementation:

* The **cop** broadcasts its position and intent, and — crucially — **does not
  trust the thief's messages for navigation**. It separates *trusted knowledge*
  (cells where it actually **saw** the thief) from *untrusted chatter* (the
  thief's words). When it has no live sighting it runs an active **search
  patrol** instead of chasing rumors. This is exactly the defense against the
  "lure the cop into a corner" deception we want the pipeline to surface.
* The **thief**, when unseen, sometimes sends a **deceptive** message (claiming
  to flee the opposite way). A naive opponent that parsed those compass words
  literally (the parser in `belief.py` *can* — `parse_compass`)
  would be misled; the disciplined cop is not.

Example transcript line (from `reports/pursuit_ascii.txt`):

```
sub-move 0 • thief MOVE_E
. . . . T
. . . . .
. . . . .
. . . . .
C . . . .
  msg: Quiet over here. I'm drifting east, far from you.   ← deceptive
```

---

## 6. LLM providers (§7)

The agent decision can be backed by any of three interchangeable providers,
selected by `llm.provider` in `config/setup.json`:

| Provider | How | Notes |
|---|---|---|
| `heuristic` | rule-based policy, no network | **default**; lets the whole pipeline run with zero credentials |
| `agent_sdk` | **Claude via the Agent SDK / Claude Code CLI** (`claude -p`) | uses your **Claude subscription** auth — no API key, no credential handling on our side. Requires the `claude` CLI on PATH (`claude` logged in). Optional `agent_sdk_model` in config. |
| `anthropic` | Claude Messages API | cloud path (§7.1) via raw HTTPS (`urllib`). Set `ANTHROPIC_API_KEY` (billed) **or** `ANTHROPIC_AUTH_TOKEN` (OAuth, e.g. `claude setup-token`). No sampling params sent. |
| `ollama` | local model via Ollama | §7.2/§7.3; optional bearer token (`OLLAMA_AUTH_TOKEN`) for a tunnel-protected endpoint |

To run the agents on your Claude subscription: set `"provider": "agent_sdk"` under
`llm` in `config/setup.json` (the `claude` CLI must be installed and logged in),
then `uv run python run_local.py --live`. Each agent's MCP server invokes
`claude -p` for its decisions — verified end-to-end (the agents deceive and
detect deception in natural language).

Each `LLMAgent` falls back to the heuristic automatically if the model is
unreachable or returns unparseable output, so a series never stalls.

The agent prompt instructs the model to return strict JSON
`{message, action, reasoning}` and to choose only from the legal actions it is
given; illegal model output is coerced to `STAY`.

---

## 7. Deployment & security (§6, §7)

**Phase 1 — local (Localhost).** `uv run python run_local.py` (the default) starts both
MCP servers on `127.0.0.1:8801` / `:8802` and runs the orchestrator against
them.

**Phase 2 — cloud.** Deploy `src/mcp/fastmcp_server.py` for each role behind a
public HTTPS URL (e.g. Prefect Cloud / any container host), set the two URLs in
`config.mcp.cop_url` / `thief_url`, and run the orchestrator with
`launch_servers=False` (it then talks to the deployed servers instead of
spawning local ones).

**Security model (§5.2, §7):**
* **Token auth** on every MCP request (`Authorization: Bearer …`), revocable by
  rotating `MCP_AUTH_TOKEN` — verified in the demo (mismatched token → `401`).
* **Outbound-only** for the hybrid LLM path: with `provider=ollama` and a tunnel
  (ngrok/Localtonet/Nginx reverse-proxy), the model never needs an inbound port
  opened; only the MCP servers are public.
* Don't expose servers from inside a restrictive corporate network; use a tunnel
  with an auth policy as the spec recommends.

---

## 8. Optional: tabular Q-learning (§8)

`src/rl/q_table.py` implements the Bellman temporal-difference update from the
spec (pure stdlib, no numpy):

```
Q(s,a) ← Q(s,a) + α · [ r + γ · maxₐ' Q(s',a') − Q(s,a) ]
```

It is **not** wired into the default series (the heuristic/LLM policy drives the
game). Train it with:

```bash
uv run python -m scripts.train_qlearning   # -> assets/qlearning_curve.png
```

The cop learns over the joint `(cop, thief)` state; the **capture rate climbs to
~100%** and steps-to-capture fall — see `assets/qlearning_curve.png`.

![Q-learning learning curve](assets/qlearning_curve.png)

---

## 9. Automated JSON report by e-mail (§9)

At the end of the series the report is built (`src/reporting/report.py`) and,
when `reporting.send_email` is true, delivered (`src/reporting/gmail_sender.py`)
with the **body containing only the JSON** (§9). Delivery strategy:

1. **Gmail API** with token-based OAuth (`credentials.json` → `token.json`) —
   the recommended path (§9): a revoked OAuth token is worthless to an attacker,
   unlike a password committed to a repo.
2. **SMTP fallback** (stdlib `smtplib`) using a Gmail *App Password* from
   `$SMTP_USERNAME` / `$SMTP_PASSWORD` — also independently revocable.
3. **File fallback** — always writes `reports/report.json` so the pipeline
   completes even with no mail credentials.

Recipient is `config.report_recipient` (currently `eyalkol3@gmail.com`; the
assignment's grading address `rmisegal+uoh26b@gmail.com` is a one-line config
change). Force a send with `uv run python run_local.py --send-email`.

### Connecting the Gmail API (one-time setup)

The recommended path uses OAuth — no password is ever stored. Do this once:

1. In the [Google Cloud Console](https://console.cloud.google.com/) create a
   project and **enable the Gmail API** (APIs & Services → Library → Gmail API).
2. **OAuth consent screen** → User type **External**; add your Google account
   under **Test users**. Scope needed: `gmail.send`.
3. **Credentials → Create credentials → OAuth client ID → Desktop app**, then
   **Download JSON** and save it as `credentials.json` in the project root
   (it's git-ignored).
4. Install the cloud extra: `uv sync --extra cloud`
5. Authorize + send a test e-mail:

   ```bash
   uv run python -m scripts.connect_gmail
   ```

   A browser opens for consent (on a headless host it prints a URL to visit);
   on success it writes `token.json` (the revocable token) and sends a
   connectivity test. From then on, `uv run python run_local.py --send-email`
   delivers real reports.

`credentials.json` and `token.json` are in `.gitignore` and must never be
committed (§7.4). To revoke access later, delete the token in your Google
Account → Security → Third-party access, or just delete `token.json`.

Report schema (`report_type: "internal_game"`) includes `group_name`,
`students`, `github_repo`, `cop_mcp_url`, `thief_mcp_url`, `timezone`,
per-`sub_games` results (each with its `scored_role` and `group_points`),
`totals`, `group_total`, and `max_possible_score` (90).

---

## 10. Results (reproducible, `seed=14`)

A full run on the default config (`5×5`, `vision_radius=2`, heuristic agents).
The group is scored as the **cop** in games 0–2 and as the **thief** in games
3–5 (§4.4):

```
game 0: cop by capture in  6 moves  (cop 20 / thief 5)  [as cop:   +20]
game 1: cop by capture in  4 moves  (cop 20 / thief 5)  [as cop:   +20]
game 2: cop by capture in 10 moves  (cop 20 / thief 5)  [as cop:   +20]
game 3: cop by capture in 10 moves  (cop 20 / thief 5)  [as thief:  +5]
game 4: cop by capture in 16 moves  (cop 20 / thief 5)  [as thief:  +5]
game 5: cop by capture in  5 moves  (cop 20 / thief 5)  [as thief:  +5]
Totals: cop 60 | thief 15 | group 75 / 90
```

On the default board the cop sweeps — the corrected §4.3 barriers plus
`vision_radius=2` make a `5×5` effectively cop-win (see §"Can the cop always
win?" and the sensitivity study). So the group earns the **full 60** in its
cop-role games but only `3×5` in its thief-role games (its own strong cop
catches its thief every time), for `75/90`. Larger boards or `vision_radius=1`
yield mixed cop/thief outcomes. The result is reproducible because all RNGs are
seeded from `config.seed` (Python salts string hashing per process, so agent
seeds are derived from the config seed, never from `hash(role)`).

---

## 11. Orchestration challenges (analysis, §11)

* **No fixed protocol, free language.** Agents exchange prose, not coordinates.
  The pipeline must therefore (a) let each agent *generate* a message, (b)
  deliver it across the MCP boundary, and (c) let the receiver *interpret* it
  with its own LLM/parser. This is brittle by nature — the receiver may
  misparse, and the sender may lie. We handle it by treating messages as
  *advisory* and grounding decisions in trusted observations, with the message
  parser (`parse_coords`, `parse_compass`) as a best-effort channel.
* **Partial observation → belief tracking.** Each agent keeps a belief updated
  from sightings and (optionally) messages; the cop deliberately distinguishes
  the two so deception cannot drive its navigation.
* **Client/Server separation.** The LLM/decision lives entirely inside each MCP
  server; the orchestrator is a thin relay. This is what makes the agents
  swappable and independently deployable to the cloud.
* **Robustness.** Agent exceptions, unreachable LLMs, and illegal actions are
  all contained (coerced to `STAY` / heuristic fallback) so a 6-game series
  never crashes — essential for an autonomous, unattended run.
* **Equal-speed pursuit is hard.** Two equal-speed agents on an open board mean
  the cop cannot close on a perfectly-evading thief; capture requires either a
  thief misstep or the cop's **barriers** to shrink the escape space. This is
  the partial-observability / pursuit-evasion reality, reflected in the results.

### Can the cop always win? (optional optimal cop)

Yes — under the right conditions, and the repo proves it. `src/agents/pursuit_solver.py`
runs a minimax (retrograde) analysis of the pursuit game and shows the **5×5
king-grid is a "cop-win" graph**: from every state the cop can force capture, in
**≤ 7 plies** (~4 moves) — far under the 25-move budget. `OptimalCopAgent`
(`cop_policy: "optimal"`) plays that solved strategy and wins **100%** of games.

Two findings worth noting:
- **Diagonals are necessary.** The solver shows the *orthogonal-only* grid is
  **not** cop-win (it has induced 4-cycles) — with equal speed the thief evades
  forever even with full information. King moves (which the spec allows) are what
  make capture forcible.
- **Radius 2 on a 5×5 is nearly full information** — the centre cell sees the
  whole board (max Chebyshev distance from centre is 2), so partial observability
  barely bites here. Use `vision_radius: 1` and/or a larger board to make the
  game genuinely partial.

Enable it in `config/setup.json`: set `"cop_policy": "optimal"` (and optionally
`"full_observability": true`). The default keeps the heuristic policy so the
game stays a contest.

---

## 11.5 Research & analysis (§9)

Reproduce the studies:

```bash
uv run python -m scripts.train_qlearning   # learning curves
uv run python -m scripts.sensitivity       # parameter sweeps
```

**Sensitivity (one-at-a-time):**
- *Vision radius (5×5):* `1 → 94%`, `2/3/4 → 100%` cop win rate — radius 2 already
  makes the centre omniscient on a 5×5.
- *Board size (vision 2):* `5×5 → 100%`, `7×7 → 65%`, `9×9 → 56%` — a larger board
  restores genuine partial observability and the thief evades far more often.

![Sensitivity analysis](assets/sensitivity.png)

Full write-up: `notebooks/analysis.ipynb`.

## 11.6 Cost & token accounting (§11)

`src/shared/cost.py` tracks input/output tokens per model and computes a cost
breakdown. Generate the report:

```bash
uv run python -m scripts.cost_report       # -> assets/cost_report.md
```

Indicative cost of one LLM-played 6-game series (~100 calls): **Opus ≈ $0.58**,
Sonnet ≈ $0.35, Haiku ≈ $0.12. The `heuristic` and `agent_sdk` (subscription)
providers incur no metered API cost.

See also `docs/QUALITY.md` (ISO/IEC 25010), `docs/PROMPTS.md` (prompt-engineering
log), and `docs/DEPLOYMENT.md` (cloud deployment).

---

## 12. Repository layout

```
run_local.py                CLI consumer (thin; calls the SDK)
pyproject.toml  uv.lock      uv build/deps + ruff + coverage config (committed)
.env-example  .gitignore  Dockerfile  docker-compose.yml
config/         setup.json rate_limits.json logging_config.json   (versioned, no hard-coding)
docs/           PRD.md PLAN.md TODO.md PRD_<mechanism>.md          (mandatory docs)
                PROMPTS.md QUALITY.md DEPLOYMENT.md game_explained.txt
scripts/        connect_gmail.py train_qlearning.py sensitivity.py cost_report.py
notebooks/      analysis.ipynb                       results analysis (§9)
assets/         qlearning_curve.png sensitivity.png cost_report.md   graphs/artifacts
src/
  constants.py                immutable constants (paths, action vocab, version)
  config.py                   config + rate-limit loaders, version check
  sdk/         sdk.py          SDK layer — single entry point for ALL logic (§4.1)
  shared/      gatekeeper.py version.py cost.py   API Gatekeeper + version + cost (§11)
  game/        board.py observation.py subgame.py series.py engine.py   rules/turns/partial-obs
  agents/      belief.py heuristic.py llm_agent.py llm.py optimal_cop.py pursuit_solver.py agent_logic.py
  mcp/         server.py client.py fastmcp_server.py    MCP servers + client
  orchestrator/client.py                                the MCP client / driver
  reporting/   report.py gmail_sender.py                JSON report + delivery
  gui/         visualizer.py                            GIF / PNG / ASCII render
  rl/          q_table.py                               tabular Q-learning (§8)
tests/         unit/  integration/  conftest.py         74 tests, 91% coverage
```

Every code file is ≤150 lines; `uv run ruff check .` is clean; `uv run pytest
--cov` reports ~91% (gate 85%). See `docs/` for the PRD/PLAN/TODO and
per-mechanism PRDs, and the **`software-submission-guidelines`** skill for the
grading rubric these satisfy.

## 13. Not implemented (deliberately out of scope for now)

The **inter-group bonus game** (§12, the `bonus_game` report schema and the
two-group play/role-swap) is left for a later pass, as requested. Everything in
the core assignment is implemented and runnable.
