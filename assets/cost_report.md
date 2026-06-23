# Token & Cost Report (§11)

Model assumption: per call ~750 input + 80 output tokens; ~100 calls per 6-game series.

| Model | Calls | Input tokens | Output tokens | Cost (USD) |
|---|---|---|---|---|
| claude-opus-4-8 | 100 | 75000 | 8000 | $0.575 |
| claude-sonnet-4-6 | 100 | 75000 | 8000 | $0.345 |
| claude-haiku-4-5 | 100 | 75000 | 8000 | $0.115 |

Optimisation levers (§11): prefer a cheaper model for the thief, cap `max_moves`, cache the static system prompt, and use the free `heuristic`/`agent_sdk` providers for development.
