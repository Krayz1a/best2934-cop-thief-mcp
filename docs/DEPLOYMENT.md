# Deployment Guide (assignment §6, §7)

The two agent MCP servers run locally for development and can be deployed to the
cloud for the graded "Phase 2" / inter-group play. The client orchestrator is
unchanged — it just points at the deployed URLs.

## Phase 1 — Local (Localhost)
```bash
uv run python run_local.py            # spawns both servers on 127.0.0.1:8801/8802
```

## Phase 2 — Containers (local or any host)
Each agent runs in its own container (the cloud analogue of the two local
processes):
```bash
MCP_AUTH_TOKEN=$(openssl rand -hex 16) docker compose up --build
```
This starts `cop` on `:8801` and `thief` on `:8802` with bearer-token auth.

## Phase 2 — Public cloud
Deploy the same image to any HTTPS host (Prefect Cloud, Fly.io, Render, a VM
behind Caddy/Nginx, etc.), one service per role. Then set the **public** URLs and
run the orchestrator against them without spawning local servers:

1. In `config/setup.json` set:
   ```json
   "mcp": {
     "cop_url":   "https://cop-mcp-<group>.example.run",
     "thief_url": "https://thief-mcp-<group>.example.run",
     "auth_token": "<shared secret>"
   }
   ```
2. Run the orchestrator against the deployed servers:
   ```python
   from src.config import load_config
   from src.orchestrator.client import run_over_mcp
   run_over_mcp(load_config(), launch_servers=False)
   ```

### Tunnel option (no public host)
Expose a locally-running Ollama or MCP server through `ngrok`/`localtonet` with an
auth policy (§7.2), so only the tunnelled HTTPS endpoint is public:
```bash
ngrok http 8801   # repeat for 8802; put the https URLs in config
```

## Security (§5.2, §7)
- **Token auth** on every request (`Authorization: Bearer <MCP_AUTH_TOKEN>`).
  Rotate `MCP_AUTH_TOKEN` to revoke (verified: a wrong token returns `401`).
- **Outbound-only LLM**: with the hybrid `ollama`/`agent_sdk` path the model
  never needs an inbound port — only the MCP servers are public.
- **Firewall**: expose only ports 8801/8802 over HTTPS; keep the LLM backend and
  any credentials private. Don't run public servers from inside a restrictive
  corporate network — use a tunnel with an auth policy.
- **No secrets in the image**: `MCP_AUTH_TOKEN` and any keys are injected as env
  vars at deploy time; `.env`, `credentials.json`, `token.json` are git-ignored.

## What still needs your action
Actual cloud deployment requires **your** hosting account (Prefect Cloud / Fly /
etc.) and a domain — those credentials aren't in this repo. The image, compose
file, token auth, and orchestrator `launch_servers=False` path are all ready;
deploy the image, set the two URLs, and play.
