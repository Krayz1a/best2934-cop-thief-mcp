"""Token & cost accounting (assignment §11).

Tracks input/output token usage per model and computes a cost breakdown from a
per-million-token price table. Token counts use a lightweight char/4 estimate
(the headless ``agent_sdk`` CLI returns no usage, and the offline demo has no
API access); when an exact count is available it can be passed in directly.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# USD per 1M tokens (input, output). Indicative current Claude pricing.
DEFAULT_PRICES: dict[str, tuple[float, float]] = {
    "claude-opus-4-8": (5.0, 25.0),
    "claude-sonnet-4-6": (3.0, 15.0),
    "claude-haiku-4-5": (1.0, 5.0),
}


def estimate_tokens(text: str) -> int:
    """Rough token estimate (~4 chars/token). Use exact counts when available."""
    return max(0, (len(text) + 3) // 4)


@dataclass
class _Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    calls: int = 0


@dataclass
class CostTracker:
    prices: dict[str, tuple[float, float]] = field(default_factory=lambda: dict(DEFAULT_PRICES))
    usage: dict[str, _Usage] = field(default_factory=dict)

    def record(self, model: str, input_text: str = "", output_text: str = "",
               *, input_tokens: int | None = None, output_tokens: int | None = None) -> None:
        u = self.usage.setdefault(model, _Usage())
        u.input_tokens += input_tokens if input_tokens is not None else estimate_tokens(input_text)
        u.output_tokens += output_tokens if output_tokens is not None else estimate_tokens(output_text)
        u.calls += 1

    def _cost(self, model: str, u: _Usage) -> float:
        in_price, out_price = self.prices.get(model, (0.0, 0.0))
        return u.input_tokens / 1e6 * in_price + u.output_tokens / 1e6 * out_price

    def breakdown(self) -> list[dict]:
        rows = []
        for model, u in sorted(self.usage.items()):
            rows.append({
                "model": model, "calls": u.calls,
                "input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
                "cost_usd": round(self._cost(model, u), 4),
            })
        return rows

    def total_cost(self) -> float:
        return round(sum(self._cost(m, u) for m, u in self.usage.items()), 4)
