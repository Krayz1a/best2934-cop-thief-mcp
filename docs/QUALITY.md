# Quality — ISO/IEC 25010 mapping (§13)

How the project addresses the eight ISO/IEC 25010 product-quality characteristics.

| Characteristic | How it is addressed here |
|---|---|
| **Functional suitability** | Implements the full spec: 5×5 grid, 8-dir+STAY, barriers (§4.3), thief-first turns, capture/evasion, scoring, 6-game series, JSON report. 68 tests assert correctness. |
| **Performance efficiency** | Pure-stdlib core; a full 6-game series runs in well under a second (heuristic). The pursuit solver caches per board; the API Gatekeeper bounds concurrency and rate. |
| **Compatibility** | Transport-agnostic engine; agents swap freely (heuristic / Claude via Agent SDK / Anthropic API / Ollama). MCP over JSON-RPC HTTP interoperates with the FastMCP variant. |
| **Usability** | One-command runs (`uv run python run_local.py`), `--live` board+dialogue view, GIF/PNG output, full README user manual + per-mechanism docs. |
| **Reliability** | Graceful degradation: agent exceptions, unreachable LLMs, and illegal actions are contained (coerced to STAY / heuristic fallback) so a series never crashes. Deterministic from `seed`. |
| **Security** | Bearer-token MCP auth (revocable); no hard-coded secrets; `.env-example` + `.gitignore` cover `.env`/keys/`credentials.json`/`token.json`; OAuth (token-based) Gmail delivery; subscription auth via the Agent SDK (no credential scraping). |
| **Maintainability** | Modular (SDK layer + single-responsibility modules), every file ≤150 lines, Ruff-clean, ≥85% test coverage, DRY (shared `constants.py`), versioned config. |
| **Portability** | Local Localhost run with zero installs; cloud path via FastMCP (`docs/DEPLOYMENT.md`); config-driven (no hard-coding), `pyproject.toml` + `uv.lock` for reproducible environments. |

References: ISO/IEC 25010:2011; MIT SQA; Google Engineering Practices; Microsoft
REST API Guidelines; Nielsen's usability heuristics (see the guidelines PDF §18).
