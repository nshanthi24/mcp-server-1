"""MCP HTTP Bearer authentication via FastMCP StaticTokenVerifier."""

from __future__ import annotations

from fastmcp.server.auth.providers.jwt import StaticTokenVerifier


def build_http_auth(api_key: str) -> StaticTokenVerifier:
    """
    Build a static Bearer-token verifier for Streamable HTTP transport.

    Clients must send: Authorization: Bearer <MCP_API_KEY>
    """
    if not api_key or not api_key.strip():
        raise ValueError("MCP_API_KEY must be a non-empty string for HTTP auth")

    return StaticTokenVerifier(
        tokens={
            api_key: {
                "client_id": "mcp-client",
                "sub": "mcp-api-key",
                "scopes": ["mcp:tools"],
            }
        },
        required_scopes=["mcp:tools"],
    )
