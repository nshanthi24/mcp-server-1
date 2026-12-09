"""Pydantic tool schema model tests."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from google_workspace_mcp.schemas import AppendToGoogleDocInput, SendEmailInput


def test_send_email_model_ok() -> None:
    model = SendEmailInput(to="a@b.com", subject="Hi", body="Hello")
    assert model.to == "a@b.com"


def test_send_email_model_rejects_empty_subject() -> None:
    with pytest.raises(ValidationError):
        SendEmailInput(to="a@b.com", subject="", body="Hello")


def test_append_model_defaults_newline() -> None:
    model = AppendToGoogleDocInput(document_id="DOC", text="note")
    assert model.add_newline is True
