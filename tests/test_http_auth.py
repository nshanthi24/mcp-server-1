"""HTTP Bearer auth and settings tests."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from google_workspace_mcp.auth.http_bearer import build_http_auth
from google_workspace_mcp.config import Settings, Transport


def test_http_requires_api_key() -> None:
    with pytest.raises(ValidationError, match="MCP_API_KEY"):
        Settings(transport=Transport.HTTP, mcp_api_key=None)


def test_sse_requires_api_key() -> None:
    with pytest.raises(ValidationError, match="MCP_API_KEY"):
        Settings(transport=Transport.SSE, mcp_api_key=None)


def test_stdio_does_not_require_api_key() -> None:
    settings = Settings(transport=Transport.STDIO, mcp_api_key=None)
    assert settings.transport == Transport.STDIO


def test_build_http_auth_accepts_key() -> None:
    verifier = build_http_auth("secret-key-123")
    assert verifier is not None


def test_build_http_auth_rejects_empty() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        build_http_auth("   ")


@pytest.mark.asyncio
async def test_static_token_verifies() -> None:
    verifier = build_http_auth("my-api-key")
    token = await verifier.verify_token("my-api-key")
    assert token is not None
    assert token.client_id == "mcp-client"

    missing = await verifier.verify_token("wrong-key")
    assert missing is None
