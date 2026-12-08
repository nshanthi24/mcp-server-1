"""Schema / validation tests for tool inputs."""

from __future__ import annotations

import pytest

from google_workspace_mcp.errors import ToolError
from google_workspace_mcp.services.gmail import (
    build_raw_message,
    validate_email,
    validate_email_list,
)


def test_validate_email_accepts_valid() -> None:
    assert validate_email("colleague@example.com", field="to") == "colleague@example.com"


def test_validate_email_rejects_invalid() -> None:
    with pytest.raises(ToolError, match="Invalid email"):
        validate_email("not-an-email", field="to")


def test_validate_email_list_parses_csv() -> None:
    assert validate_email_list("a@x.com, b@y.com", field="cc") == ["a@x.com", "b@y.com"]


def test_validate_email_list_empty() -> None:
    assert validate_email_list(None, field="cc") == []
    assert validate_email_list("  ", field="bcc") == []


def test_build_raw_message_requires_subject() -> None:
    with pytest.raises(ToolError, match="subject"):
        build_raw_message(to="a@b.com", subject="  ", body="hi")


def test_build_raw_message_produces_base64url() -> None:
    raw = build_raw_message(to="a@b.com", subject="Hello", body="World")
    assert isinstance(raw, str)
    assert "+" not in raw
    assert "/" not in raw
    assert raw  # non-empty
