"""FastMCP application entry: dual transport (stdio + Streamable HTTP / SSE)."""

from __future__ import annotations

import argparse
import logging
import sys

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from google_workspace_mcp.auth import build_http_auth, get_credentials
from google_workspace_mcp.config import Settings, Transport, load_settings
from google_workspace_mcp.services.container import GoogleServices
from google_workspace_mcp.tools import register_append_to_doc, register_send_email

logger = logging.getLogger(__name__)


def configure_logging(level: str) -> None:
    """Log to stderr only so stdio MCP framing is never corrupted."""
    root = logging.getLogger()
    root.handlers.clear()
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
    )
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))


def create_mcp(settings: Settings, services: GoogleServices) -> FastMCP:
    """Build a configured FastMCP server with Workspace tools registered."""
    auth = None
    if settings.transport in {Transport.HTTP, Transport.SSE}:
        assert settings.mcp_api_key is not None
        auth = build_http_auth(settings.mcp_api_key)

    mcp = FastMCP(
        name="google-workspace-mcp",
        instructions=(
            "Universal Google Workspace MCP server. "
            "Use send_email to send mail via Gmail and "
            "append_to_google_doc to append text to a Google Doc."
        ),
        auth=auth,
    )

    @mcp.custom_route("/health", methods=["GET"])
    async def health_check(_request: Request) -> JSONResponse:
        return JSONResponse({"ok": True, "service": "google-workspace-mcp"})

    register_send_email(mcp, services)
    register_append_to_doc(mcp, services)
    return mcp


def build_services(settings: Settings) -> GoogleServices:
    settings.ensure_credentials_file()
    # Interactive browser consent is local/stdio only. Cloud/HTTP must use token.json.
    allow_interactive = (
        settings.transport == Transport.STDIO and sys.stdin.isatty()
    )
    credentials = get_credentials(
        settings.google_credentials_path,
        settings.google_token_path,
        allow_interactive=allow_interactive,
    )
    return GoogleServices(credentials)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Universal Google Workspace MCP Server (Gmail + Docs)",
    )
    parser.add_argument(
        "--transport",
        choices=[t.value for t in Transport],
        default=None,
        help="Transport mode: stdio | http | sse (default: MCP_TRANSPORT or stdio)",
    )
    parser.add_argument(
        "--host",
        default=None,
        help="HTTP/SSE bind host (default: MCP_HOST or 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="HTTP/SSE bind port (default: MCP_PORT or 8000)",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    try:
        settings = load_settings(
            transport=args.transport,
            host=args.host,
            port=args.port,
        )
    except Exception as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc

    configure_logging(settings.log_level)
    logger.info(
        "Starting google-workspace-mcp transport=%s host=%s port=%s",
        settings.transport.value,
        settings.host,
        settings.port,
    )

    try:
        services = build_services(settings)
    except Exception as exc:
        logger.error("Failed to initialize Google auth/services: %s", exc)
        raise SystemExit(1) from exc

    mcp = create_mcp(settings, services)

    if settings.transport == Transport.STDIO:
        mcp.run(transport="stdio")
        return

    logger.info(
        "MCP endpoint: http://%s:%s/mcp (Bearer MCP_API_KEY required)",
        settings.host,
        settings.port,
    )
    logger.info("Health check: http://%s:%s/health", settings.host, settings.port)

    if settings.transport == Transport.SSE:
        # Legacy SSE fallback for older MCP HTTP clients
        mcp.run(transport="sse", host=settings.host, port=settings.port)
    else:
        # Streamable HTTP (default remote transport)
        mcp.run(transport="http", host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
