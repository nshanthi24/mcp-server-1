"""Pydantic request models → MCP JSON Schemas (architecture §6.3)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class SendEmailInput(BaseModel):
    """Inputs for the send_email tool."""

    to: str = Field(
        ...,
        min_length=3,
        description="Recipient email address (e.g. colleague@example.com).",
    )
    subject: str = Field(..., min_length=1, description="Email subject line.")
    body: str = Field(
        ...,
        min_length=1,
        max_length=100_000,
        description="Plain text or HTML email body.",
    )
    cc: str | None = Field(
        default=None,
        description="Optional comma-separated CC email addresses.",
    )
    bcc: str | None = Field(
        default=None,
        description="Optional comma-separated BCC email addresses.",
    )


class AppendToGoogleDocInput(BaseModel):
    """Inputs for the append_to_google_doc tool."""

    document_id: str = Field(
        ...,
        min_length=1,
        description=(
            "Google Doc ID from the URL "
            "https://docs.google.com/document/d/<DOCUMENT_ID>/edit"
        ),
    )
    text: str = Field(
        ...,
        min_length=1,
        max_length=100_000,
        description="Text content to append to the end of the document.",
    )
    add_newline: bool = Field(
        default=True,
        description="If true, prepend a newline so the text starts on a new paragraph.",
    )
