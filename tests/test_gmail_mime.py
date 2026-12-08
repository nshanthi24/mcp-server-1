"""MIME encoding unit tests."""

from __future__ import annotations

import base64
from email import message_from_bytes
from unittest.mock import MagicMock

import pytest

from google_workspace_mcp.errors import ToolError
from google_workspace_mcp.services.gmail import build_raw_message, send_email


def _decode_mime(raw: str):
    data = base64.urlsafe_b64decode(raw.encode("utf-8"))
    return message_from_bytes(data)


def test_plain_text_headers() -> None:
    raw = build_raw_message(
        to="to@example.com",
        subject="MCP Test",
        body="Hello from MCP!",
        cc=["cc@example.com"],
        bcc=["bcc@example.com"],
    )
    msg = _decode_mime(raw)
    assert msg["To"] == "to@example.com"
    assert msg["Subject"] == "MCP Test"
    assert msg["Cc"] == "cc@example.com"
    assert msg["Bcc"] == "bcc@example.com"


def test_html_body_uses_multipart() -> None:
    raw = build_raw_message(
        to="to@example.com",
        subject="HTML",
        body="<p>Hello</p>",
    )
    msg = _decode_mime(raw)
    assert msg.get_content_type() == "multipart/alternative"


def test_send_email_calls_gmail_api() -> None:
    gmail = MagicMock()
    gmail.users.return_value.messages.return_value.send.return_value.execute.return_value = {
        "id": "msg-123",
        "threadId": "thr-1",
    }

    result = send_email(
        gmail,
        to="test@example.com",
        subject="MCP Test",
        body="Hello from MCP!",
    )

    assert result["status"] == "sent"
    assert result["message_id"] == "msg-123"
    gmail.users.return_value.messages.return_value.send.assert_called_once()
    kwargs = gmail.users.return_value.messages.return_value.send.call_args.kwargs
    assert kwargs["userId"] == "me"
    assert "raw" in kwargs["body"]


def test_send_email_rejects_bad_cc() -> None:
    gmail = MagicMock()
    with pytest.raises(ToolError, match="Invalid email"):
        send_email(
            gmail,
            to="ok@example.com",
            subject="x",
            body="y",
            cc="bad-cc",
        )
