# Universal Google Workspace MCP Server — Railway / container image
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_CACHE_DIR=/tmp/uv-cache \
    MCP_TRANSPORT=http \
    MCP_HOST=0.0.0.0 \
    MCP_PORT=8000 \
    GOOGLE_CREDENTIALS_PATH=/secrets/credentials.json \
    GOOGLE_TOKEN_PATH=/secrets/token.json

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:0.11.13 /uv /usr/local/bin/uv

COPY pyproject.toml uv.lock README.md ./
COPY src ./src
COPY run_server.py ./
COPY app.py ./
COPY scripts/docker_entrypoint.py ./scripts/docker_entrypoint.py

RUN uv sync --frozen --no-dev \
    && useradd --create-home --uid 10001 appuser \
    && mkdir -p /secrets /tmp/uv-cache /tmp/google-secrets \
    && chown -R appuser:appuser /app /secrets /tmp/uv-cache /tmp/google-secrets

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=25s --retries=3 \
  CMD uv run python -c "import os,urllib.request; p=os.environ.get('PORT') or os.environ.get('MCP_PORT') or '8000'; urllib.request.urlopen(f'http://127.0.0.1:{p}/health', timeout=3)"

# Entrypoint bootstraps GOOGLE_*_B64 (or validates volume mounts), then starts HTTP MCP
ENTRYPOINT ["uv", "run", "python", "scripts/docker_entrypoint.py"]
