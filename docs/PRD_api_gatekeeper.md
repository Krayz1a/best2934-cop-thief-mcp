# PRD — API Gatekeeper

Version 1.00. Centralized external-API call manager (§5).

## Theory / background
All outbound external API calls (Claude, Ollama) must pass through one manager
that enforces rate limits, caps concurrency, queues on overflow, retries
transient failures, and logs every call. Limits are configuration, not code
(§5.2). This protects against provider rate-limit errors and gives one place for
observability and backpressure.

## Requirements
- A single `ApiGatekeeper.execute(api_call, *args)` entry point; no external call
  bypasses it (`llm.py` routes `_raw_post` through it).
- Rate limit enforced **before** each call (rolling 60s window, `requests_per_minute`).
- Concurrency capped at `concurrent_max` (bounded semaphore).
- Overflow → FIFO queueing (callers block until a slot frees); a bounded
  `queue_max_depth` triggers `QueueFullError` (backpressure) rather than
  unbounded growth.
- Transient failures retried up to `max_retries`, spaced by `retry_after_seconds`.
- All limits loaded from `config/rate_limits.json` (per-service: default,
  anthropic, ollama).

## Input / output / performance
- **Input:** a callable + its args; injectable `clock`/`sleep` for tests.
- **Output:** the callable's result, or the last exception after retries, or
  `QueueFullError` when saturated.
- **Performance:** O(1) per call amortized; the rolling window is a deque.

## Constraints, alternatives, choice
- **Constraint:** must be thread-safe (the orchestrator may call agents from
  multiple threads).
- **Alternative:** per-call ad-hoc `sleep`/retry scattered in `llm.py`.
  *Rejected:* duplicated logic, no central limit/observability.
- **Choice:** one lock-guarded rolling-window limiter + bounded semaphore +
  bounded wait-counter for backpressure.

## Success criteria & test scenarios
- With `rpm=2` and an injected clock, the 3rd call within the window waits.
- With `concurrent_max=1`, calls serialize.
- With `queue_max_depth` reached, `execute` raises `QueueFullError`.
- A call that fails twice then succeeds returns the success within `max_retries`.
- Limits come from config (changing the JSON changes behavior with no code edit).
