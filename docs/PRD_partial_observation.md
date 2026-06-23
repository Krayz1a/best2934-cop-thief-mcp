# PRD — Partial Observation, Belief & Deception

Version 1.00. The "Partially Observable" core of the Dec-POMDP (§11) and the
natural-language deception mechanic (§5.1).

## Theory / background
Each agent observes its own cell exactly but sees the opponent only within a
`vision_radius` (Chebyshev distance). Outside that radius the opponent is hidden
and must be inferred from (a) past sightings and (b) the opponent's free-text
messages, which may be deceptive. This is the observation function `O` and
observation space `Ωᵢ` of the Dec-POMDP.

## Requirements
- `build_observation` returns own cell, locally-visible barriers, legal actions,
  and the opponent cell **iff** within `vision_radius` (else `None`).
- Each agent keeps a `belief` (best guess) and a separate `last_seen` (trusted,
  set only by direct sight).
- The cop navigates on `last_seen` / a search patrol — never on the thief's
  (untrusted) messages; this defeats the "lure into a corner" deception.
- The thief, when unseen, emits a deceptive message with ~50% probability.

## Input / output / performance
- **Input:** `GameState`, role, `vision_radius`, `allow_diagonal`, counters.
- **Output:** observation dict (JSON-serializable) consumed by the agent.
- **Edge cases:** opponent exactly at radius edge = visible; barriers outside the
  radius are not reported.

## Constraints, alternatives, choice
- **Constraint:** observation must be *genuinely partial* (not full board), or the
  game's inference/communication point disappears.
- **Alternative:** full observability. *Rejected:* violates the assignment's core.
- **Choice:** Chebyshev vision radius (config), belief = sightings + parsed NL,
  navigation = trusted knowledge only.

## Success criteria & test scenarios
- Opponent at distance > radius ⇒ `opponent_visible == False`, position `None`.
- Opponent adjacent ⇒ visible with exact position.
- Belief updates to an exact cell on sight; parses `(r,c)` and compass words
  from messages otherwise; defaults to board centre with no information.
- A deceptive thief message does not change the cop's navigation target.
