# Prompt-Engineering Log

Per the guidelines (§8.3), this records the significant prompts used while
building and running the project with AI assistance, plus what worked and what
was discarded. Two categories: (a) the **runtime agent prompt** that drives the
cop/thief LLMs, and (b) the **development prompts** used to build the system.

---

## A. Runtime agent prompt (in the product)

The cop and thief agents are driven by this system prompt
(`src/agents/llm_agent.py`, `SYSTEM_PROMPT`), formatted per role:

```
You are an autonomous agent playing a pursuit game on an {rows}x{cols} grid as the {role}.
Rules:
- The COP tries to land on the THIEF's exact cell (capture). The THIEF tries to
  survive {max_moves} moves without being caught.
- You move one step per turn in any of 8 directions (N,NE,E,SE,S,SW,W,NW) or STAY.
- The COP may instead place a barrier on its OWN current cell with BARRIER; that
  cell becomes impassable to both players (the COP can step off it next turn).
- Observation is PARTIAL: you only see the opponent within your vision radius.
  Otherwise you must infer their location from their messages, which MAY be
  deceptive. You communicate back in free natural language.

Respond with ONLY a JSON object, no other text:
{"message": "<one short natural-language line to your opponent>",
  "action": "<MOVE_DIR | STAY | BARRIER>",
  "reasoning": "<one short private line>"}
The action MUST be chosen from the legal actions provided.
```

The user turn is a JSON payload: the agent's partial observation, the opponent's
last message, recent dialogue (last 6), the legal-action list, and the agent's
own estimated-opponent cell.

**Prompt-design decisions (what worked):**
- **Strict-JSON output contract.** Asking for *only* a JSON object with a fixed
  schema made parsing reliable; a regex extracts the first `{...}` and illegal
  actions are coerced to `STAY`. Free-form replies were unparseable — rejected.
- **Explicit legal-action list every turn.** Passing the exact legal actions
  (e.g. `MOVE_NE`, `BARRIER`) cut illegal moves to near zero. An early version
  passed bare direction tokens (`NE`) while the prompt said `MOVE_NE`, so valid
  moves were silently coerced to `STAY` — fixed by aligning the vocabulary.
- **Naming deception explicitly.** Telling agents that opponent messages "MAY be
  deceptive" produced the emergent behaviour we wanted: the thief bluffs
  ("heading west" while going east) and the cop calls the bluff ("I can see you
  on the east side — not heading west").
- **Short messages + private reasoning split.** Separating the public `message`
  from a private `reasoning` line kept table chatter natural while preserving a
  rationale for the transcript.

**Discarded:** verbose multi-paragraph prompts (slower, no better decisions);
letting the model emit raw coordinates as the action (brittle vs. a fixed action
enum); trusting message content for navigation (the cop now ignores it — see the
deception design note in the README).

---

## B. Development prompts (building the system)

Representative prompts that shaped the build, with the lesson learned:

1. **"Explain the task in this hw / formalize it as a Dec-POMDP."** → produced the
   README's formal model `⟨n, S, {Aᵢ}, P, R, {Ωᵢ}, O, γ⟩`. *Lesson:* nail the
   formal model before coding the engine.
2. **"Build it; the local demo must run with zero installs."** → drove the
   stdlib-only core + a dependency-free MCP server alongside FastMCP. *Lesson:*
   state the hard environment constraint up front.
3. **"Use uv; add the submission guidelines as a skill."** → uv migration +
   Ruff/coverage gates + the rubric encoded as a reusable skill.
4. **"Refactor to the course architecture."** → SDK layer, API Gatekeeper, config
   split, ≤150-line files, docs/. *Lesson:* feed the rubric in as explicit
   acceptance criteria, then verify with `ruff` + `pytest --cov`.
5. **"Reconcile the barrier rule with the other team against §4.3."** → corrected
   the barrier mechanic (own cell, blocks both) — caught a real spec deviation.
   *Lesson:* re-read the primary spec text, don't trust a paraphrase.
6. **"Prove the cop can always win."** → the minimax pursuit solver + the finding
   that *diagonals are necessary* (orthogonal grid is not cop-win). *Lesson:* a
   provable claim deserves a solver + a test, not a hand-wave.
7. **"Use my Claude subscription for the LLM."** → the `agent_sdk` provider
   (`claude -p`). *Lesson:* the Agent SDK / CLI is the sanctioned subscription
   path; do **not** scrape the credential store (the harness correctly blocked
   that).

**Process lesson that recurred:** after every feature, run `uv run ruff check .`
and `uv run pytest --cov` and check file sizes before declaring done — several
regressions (illegal-action coercion, server-config passing, test hangs from a
real OAuth flow) were caught only because the tests were run each time.
