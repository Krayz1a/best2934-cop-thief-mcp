"""LLM client abstraction with three interchangeable providers.

* ``anthropic`` — Claude via the Messages REST API (assignment §7.1, the
  recommended cloud path). Called over raw HTTPS with ``urllib`` because the
  official ``anthropic`` SDK cannot be installed in every grading environment;
  raw HTTP is the documented fallback when no SDK is available. Model defaults
  to ``claude-opus-4-8``. No sampling parameters are sent — modern Claude
  models reject ``temperature``/``top_p``.
* ``ollama`` — a local model served by Ollama (assignment §7.2/§7.3).
* ``agent_sdk`` — drives the installed Claude Code CLI in headless mode
  (``claude -p``). This uses the Claude Code / Agent SDK subscription auth, so it
  needs no API key and never touches the credential store directly.
* ``heuristic`` — no network at all; the caller falls back to its rule-based
  policy. Lets the whole pipeline run end-to-end with zero credentials.

All providers share ``complete(system, user) -> str``.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request
from typing import Any


class LLMError(RuntimeError):
    pass


class LLMClient:
    def __init__(self, cfg: dict[str, Any], gatekeeper=None):
        self.cfg = cfg
        self.provider = cfg.get("provider", "heuristic")
        self.model = cfg.get("model", "claude-opus-4-8")
        self.max_tokens = cfg.get("max_tokens", 1024)
        self.timeout = cfg.get("request_timeout", 60)
        self.gatekeeper = gatekeeper or self._build_gatekeeper()

    def _build_gatekeeper(self):
        """All external API calls route through a central gatekeeper (§5)."""
        from ..config import load_rate_limits
        from ..shared.gatekeeper import ApiGatekeeper
        try:
            limits = load_rate_limits()
        except (OSError, ValueError):
            limits = {"services": {}}
        return ApiGatekeeper.from_config(limits, service=self.provider)

    # -- public ---------------------------------------------------------
    @property
    def usable(self) -> bool:
        """True if this client can actually reach a model."""
        if self.provider == "anthropic":
            return bool(os.environ.get("ANTHROPIC_API_KEY")
                        or os.environ.get("ANTHROPIC_AUTH_TOKEN"))
        if self.provider == "agent_sdk":
            return shutil.which("claude") is not None
        # ollama is always reachable; heuristic has no backend (caller falls back).
        return self.provider == "ollama"

    def complete(self, system: str, user: str) -> str:
        if self.provider == "anthropic":
            return self._anthropic(system, user)
        if self.provider == "ollama":
            return self._ollama(system, user)
        if self.provider == "agent_sdk":
            return self.gatekeeper.execute(self._agent_sdk, system, user)
        raise LLMError("heuristic provider has no LLM backend")

    # -- providers ------------------------------------------------------
    def _anthropic(self, system: str, user: str) -> str:
        headers = {"content-type": "application/json", "anthropic-version": "2023-06-01"}
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        oauth = os.environ.get("ANTHROPIC_AUTH_TOKEN")
        if api_key:
            headers["x-api-key"] = api_key
        elif oauth:  # subscription/OAuth token (e.g. `claude setup-token`)
            headers["authorization"] = f"Bearer {oauth}"
            headers["anthropic-beta"] = "oauth-2025-04-20"
        else:
            raise LLMError("set ANTHROPIC_API_KEY or ANTHROPIC_AUTH_TOKEN")
        base = self.cfg.get("anthropic_base_url", "https://api.anthropic.com")
        body = json.dumps({
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }).encode("utf-8")
        req = urllib.request.Request(f"{base}/v1/messages", data=body,
                                     headers=headers, method="POST")
        data = self._post(req)
        # content is a list of blocks; concatenate the text blocks.
        parts = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
        return "".join(parts).strip()

    def _ollama(self, system: str, user: str) -> str:
        base = self.cfg.get("ollama_base_url", "http://127.0.0.1:11434")
        body = json.dumps({
            "model": self.model,
            "system": system,
            "prompt": user,
            "stream": False,
        }).encode("utf-8")
        headers = {"content-type": "application/json"}
        # Optional bearer for tunnel-protected Ollama (ngrok/Nginx, §7.2).
        token = os.environ.get("OLLAMA_AUTH_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(f"{base}/api/generate", data=body, headers=headers, method="POST")
        data = self._post(req)
        return (data.get("response") or "").strip()

    def _agent_sdk(self, system: str, user: str) -> str:
        """Headless Claude Code CLI (`claude -p`) — uses subscription auth."""
        cmd = ["claude", "-p", user, "--append-system-prompt", system,
               "--output-format", "text"]
        if self.cfg.get("agent_sdk_model"):
            cmd += ["--model", self.cfg["agent_sdk_model"]]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout)
        except subprocess.TimeoutExpired as exc:
            raise LLMError(f"claude CLI timeout after {self.timeout}s") from exc
        if proc.returncode != 0:
            raise LLMError(f"claude CLI error: {proc.stderr.strip()[:200]}")
        return proc.stdout.strip()

    def _post(self, req: urllib.request.Request) -> dict[str, Any]:
        # Route through the gatekeeper: rate limiting, queueing, retries, logging.
        return self.gatekeeper.execute(self._raw_post, req)

    def _raw_post(self, req: urllib.request.Request) -> dict[str, Any]:
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:  # surface API errors clearly
            detail = exc.read().decode("utf-8", "replace")
            raise LLMError(f"HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise LLMError(f"connection error: {exc}") from exc
