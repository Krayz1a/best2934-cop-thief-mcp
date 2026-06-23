# PRD — MCP Orchestration (client/server multi-agent loop)

Version 1.00. The central mechanism of the assignment (§3, §5).

## Theory / background
Model Context Protocol (MCP) exposes tools to an LLM/host over a client/server
boundary. Here each AI agent is a **server** (its decision logic + LLM live
behind it) and the game engine is the **client/orchestrator** that issues tool
calls. The agents are independent and address each other only through free
natural-language messages — a `Dec-POMDP` with communication.

## Requirements
- Two independent servers (cop, thief), one per role, on separate ports/URLs.
- Tools: `ping() -> {role, ok}`, `decide_turn(observation, opponent_message,
  history) -> {action, message, reasoning}`.
- Bearer-token auth on every request; revocable (`MCP_AUTH_TOKEN`).
- Orchestrator relays partial observation + opponent's last NL message, applies
  the returned action, never decides a move itself.
- Two transports: stdlib JSON-RPC-over-HTTP (`mcp/server.py`, runnable with no
  deps) and FastMCP (`mcp/fastmcp_server.py`, for cloud).

## Input / output / performance
- **Input (per call):** observation dict, opponent message (str), history (list).
- **Output:** `{action, message, reasoning}`; illegal actions coerced to STAY.
- **Performance:** a 6-game series of 25-move sub-games completes in well under a
  second with the heuristic provider over localhost HTTP.

## Constraints, alternatives, choice
- **Constraint:** grading env may lack `pip` → a dependency-free server is
  required, hence the stdlib JSON-RPC implementation as the runnable path.
- **Alternative considered:** MCP over stdio. *Rejected:* the assignment requires
  two servers on separate ports + cloud URLs, which HTTP models directly.
- **Choice:** HTTP/JSON-RPC for the demo; FastMCP for protocol-compliant cloud.

## Success criteria & test scenarios
- `ping` returns the correct role for each server.
- `decide_turn` returns a legal action for a given observation.
- A wrong/absent token yields HTTP 401 (revocation works).
- A full series driven over the two servers produces identical results to the
  in-process mode (reproducibility).
