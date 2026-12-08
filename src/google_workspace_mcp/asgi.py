"""ASGI application factory for serverless hosts (Vercel) and uvicorn."""

from __future__ import annotations

import logging
import os
import sys

from google_workspace_mcp.auth import get_credentials
from google_workspace_mcp.bootstrap import bootstrap_secrets
from google_workspace_mcp.config import Transport, load_settings
from google_workspace_mcp.server import configure_logging, create_mcp
from google_workspace_mcp.services.container import GoogleServices

logger = logging.getLogger(__name__)


def create_asgi_app():
    """
    Build a FastMCP Streamable HTTP ASGI app (stateless) for Vercel/serverless.

    Requires env:
      - MCP_API_KEY
      - GOOGLE_CREDENTIALS_B64 + GOOGLE_TOKEN_B64  (or files at GOOGLE_*_PATH)
    """
    os.environ.setdefault("MCP_TRANSPORT", "http")
    os.environ.setdefault("MCP_HOST", "0.0.0.0")

    # Serverless filesystem is ephemeral — prefer /tmp for secret materialization.
    if not os.environ.get("GOOGLE_CREDENTIALS_PATH"):
        os.environ["GOOGLE_CREDENTIALS_PATH"] = "/tmp/google-secrets/credentials.json"
    if not os.environ.get("GOOGLE_TOKEN_PATH"):
        os.environ["GOOGLE_TOKEN_PATH"] = "/tmp/google-secrets/token.json"

    if not (os.environ.get("MCP_API_KEY") or "").strip():
        raise RuntimeError(
            "MCP_API_KEY is required. Set it in Vercel Project → Settings → Environment Variables."
        )

    bootstrap_secrets(default_dir="/tmp/google-secrets")

    settings = load_settings(transport="http")
    if settings.transport != Transport.HTTP:
        settings = settings.model_copy(update={"transport": Transport.HTTP})

    configure_logging(settings.log_level)
    logger.info("Creating stateless MCP ASGI app for serverless host")

    settings.ensure_credentials_file()
    credentials = get_credentials(
        settings.google_credentials_path,
        settings.google_token_path,
        allow_interactive=False,
    )
    services = GoogleServices(credentials)
    mcp = create_mcp(settings, services)

    # Stateless mode is required on Vercel (no sticky in-memory sessions).
    return mcp.http_app(stateless_http=True)


def build_app_or_exit():
    """Create ASGI app; print clear errors for missing env configuration."""
    try:
        return create_asgi_app()
    except Exception as exc:
        print(f"Failed to create MCP ASGI app: {exc}", file=sys.stderr)
        raise
