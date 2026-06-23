# PLAN — Architecture & Technical Design

Version 1.00.

## C4 — Context

```
[ Instructor ] --reads--> JSON report e-mail
       ^
       | delivers report
[ Cop & Thief Pursuit System ] --calls--> [ LLM provider: Claude API / Ollama ]
       |
   produces: report.json, transcripts.json, pursuit.gif/ascii
```

## C4 — Container

```
+-------------------- run_local.py (CLI consumer) --------------------+
|                         calls only the SDK                          |
+--------------------------------+-----------------------------------+
                                 v
                         [ GameSDK ]  (src/sdk)
                                 |
            +--------------------+---------------------+
            v                    v                     v
   [ Orchestrator ]      [ Reporting ]          [ Visualizer ]
   (MCP client)          report + gmail          (gui, presentation)
            |
   JSON-RPC / MCP over HTTP (bearer token)
            |
   +--------+---------+                 +------------------+
   v                  v                 v
[ Cop MCP server ] [ Thief MCP server ]  each: agent + LLMClient --> [ API Gatekeeper ] --> LLM provider
```

## C4 — Component (per agent server)

```
decide_turn(observation, opponent_message, history)
        |
        v
  Agent (HeuristicAgent | LLMAgent)
        |  belief tracking (sight vs untrusted NL chatter)
        v
  action + natural-language message
```

## Layering (SDK architecture, §4.1)

```
Consumers (CLI run_local / future GUI / REST / tests)
        v
SDK  (src/sdk/sdk.py)  — single entry point for ALL business logic
        v
Domain services  (game engine, orchestrator, reporting, agents)
        v
Infrastructure   (MCP HTTP servers/clients, LLM HTTP, file I/O, e-mail)
```

## Key modules

| Module | Responsibility |
|---|---|
| `src/game/board.py` | grid, movement, barriers, win check |
| `src/game/observation.py` | partial-observation model (vision radius) |
| `src/game/subgame.py` / `series.py` | one pursuit / full series + scoring |
| `src/agents/belief.py` | belief tracking + NL parsing |
| `src/agents/heuristic.py` / `llm_agent.py` | the two policies |
| `src/agents/llm.py` | provider client (Claude/Ollama) via Gatekeeper |
| `src/mcp/server.py` / `client.py` | stdlib JSON-RPC MCP server/client |
| `src/mcp/fastmcp_server.py` | protocol-compliant FastMCP server (cloud) |
| `src/orchestrator/client.py` | the MCP client / series driver |
| `src/shared/gatekeeper.py` | central API Gatekeeper (rate limit/queue) |
| `src/shared/version.py` | version tracking + startup check |
| `src/reporting/*` | JSON report + Gmail/SMTP/file delivery |

## Formal model (Dec-POMDP)

`⟨ n, S, {Aᵢ}, P, R, {Ωᵢ}, O, γ ⟩` — see README §3 for the full mapping. The
README is the scientific report; this file is the engineering plan.

## Architecture Decision Records (ADRs)

- **ADR-1: stdlib JSON-RPC MCP server alongside FastMCP.** *Decision:* ship a
  dependency-free HTTP/JSON-RPC server as the runnable path and FastMCP for
  cloud. *Rationale:* grading environments may lack `pip`; the demo must run on
  stdlib alone. *Trade-off:* two server implementations to maintain; mitigated
  by sharing the same agent logic behind both.
- **ADR-2: Claude via raw HTTPS (`urllib`) instead of the SDK.** *Rationale:*
  the `anthropic` SDK can't always be installed; raw HTTP is the documented
  fallback. *Trade-off:* manual request shaping; isolated in `llm.py`.
- **ADR-3: cop ignores opponent NL for navigation.** *Decision:* navigate only
  on trusted sightings; treat messages as advisory. *Rationale:* defeats the
  thief's deception (the "lure into a corner" attack). *Trade-off:* the cop
  forgoes possibly-true hints — acceptable, and the pedagogical point.
- **ADR-4: barrier placed on the cop's OWN cell, impassable to both (§4.3).**
  *Decision (revised):* follow the literal spec — the barrier lands on the cell
  the cop stands on and blocks both agents. The apparent self-block is resolved
  by "impassable = cannot be *entered*"; the cop may step off the cell later.
  *Rationale:* matches §4.3 verbatim and the other group's reading, so
  inter-group result emails stay consistent (§12). (Superseded the earlier
  adjacent-cell/thief-only choice.)

## API / tool contracts

MCP tools (both servers): `ping() -> {role, ok}` and
`decide_turn(observation, opponent_message, history) -> {action, message, reasoning}`.
JSON report schema: see `docs/PRD.md` and README §9.

## Deployment

1. **Local:** `uv run python run_local.py` (spawns both servers on localhost).
2. **Cloud:** deploy `src/mcp/fastmcp_server.py` per role behind HTTPS, set the
   two URLs in `config/setup.json`, run the orchestrator with
   `launch_servers=False`. Protect with `MCP_AUTH_TOKEN`.
