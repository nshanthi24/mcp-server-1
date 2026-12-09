"""Environment and CLI configuration."""

from __future__ import annotations

import os
from enum import Enum
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator, model_validator


class Transport(str, Enum):
    STDIO = "stdio"
    HTTP = "http"
    SSE = "sse"  # legacy MCP HTTP transport fallback


class Settings(BaseModel):
    """Runtime settings loaded from environment (and optionally CLI overrides)."""

    google_credentials_path: Path = Field(
        default=Path("credentials.json"),
        description="Path to Google OAuth client secrets JSON",
    )
    google_token_path: Path = Field(
        default=Path("token.json"),
        description="Path to persisted OAuth user token JSON",
    )
    transport: Transport = Transport.STDIO
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    mcp_api_key: str | None = None
    log_level: str = "INFO"

    @field_validator("google_credentials_path", "google_token_path", mode="before")
    @classmethod
    def _expand_path(cls, value: object) -> Path:
        return Path(str(value)).expanduser().resolve()

    @field_validator("transport", mode="before")
    @classmethod
    def _normalize_transport(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def _normalize_log_level(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @model_validator(mode="after")
    def _require_api_key_for_remote(self) -> Settings:
        if self.transport in {Transport.HTTP, Transport.SSE} and not self.mcp_api_key:
            raise ValueError(
                "MCP_API_KEY is required when transport is http or sse. "
                "Set MCP_API_KEY in the environment or .env file."
            )
        return self

    def ensure_credentials_file(self) -> None:
        if not self.google_credentials_path.is_file():
            raise FileNotFoundError(
                f"Google OAuth credentials not found at {self.google_credentials_path}. "
                "Download credentials.json from Google Cloud Console "
                "(APIs: Gmail + Docs enabled) and set GOOGLE_CREDENTIALS_PATH."
            )


def load_settings(
    *,
    transport: str | None = None,
    host: str | None = None,
    port: int | None = None,
    env_file: str | Path | None = ".env",
) -> Settings:
    """Load settings from `.env` + process env, then apply CLI overrides."""
    if env_file:
        load_dotenv(env_file, override=False)

    data: dict[str, object] = {
        "google_credentials_path": os.getenv(
            "GOOGLE_CREDENTIALS_PATH", "credentials.json"
        ),
        "google_token_path": os.getenv("GOOGLE_TOKEN_PATH", "token.json"),
        "transport": os.getenv("MCP_TRANSPORT", Transport.STDIO.value),
        "host": os.getenv("MCP_HOST", "127.0.0.1"),
        # Cloud hosts inject PORT; prefer MCP_PORT when set, else PORT, else 8000.
        "port": int(os.getenv("MCP_PORT") or os.getenv("PORT") or "8000"),
        "mcp_api_key": os.getenv("MCP_API_KEY") or None,
        "log_level": os.getenv("LOG_LEVEL", "INFO"),
    }

    if transport is not None:
        data["transport"] = transport
    if host is not None:
        data["host"] = host
    if port is not None:
        data["port"] = port

    return Settings.model_validate(data)
