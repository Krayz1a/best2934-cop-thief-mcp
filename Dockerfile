# Container image for one agent's MCP server (cop or thief), for cloud
# deployment (assignment §6 phase 2, §7). Role and port are set via env.
FROM python:3.12-slim

# uv as the package manager (course requirement).
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY src ./src
COPY config ./config

# Install the protocol-compliant FastMCP server stack.
RUN uv sync --extra cloud --no-dev

ENV ROLE=cop \
    PORT=8801 \
    HOST=0.0.0.0 \
    MCP_AUTH_TOKEN=change-me-in-deploy

EXPOSE 8801 8802

# FastMCP server for the given role (token auth via MCP_AUTH_TOKEN).
CMD ["sh", "-c", "uv run python -m src.mcp.fastmcp_server --role $ROLE --host $HOST --port $PORT"]
