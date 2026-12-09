"""Gmail send helpers."""

from __future__ import annotations

import base64
import re
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

from googleapiclient.discovery import Resource

from google_workspace_mcp.errors import ToolError
from google_workspace_mcp.services.retries import with_google_retries

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_BODY_CHARS = 100_000


def validate_email(address: str, *, field: str) -> str:
    cleaned = address.strip()
    if not cleaned:
        raise ToolError(f"{field} must not be empty")
    if not EMAIL_RE.match(cleaned):
        raise ToolError(f"Invalid email address in {field}: {cleaned!r}")
    return cleaned


def validate_email_list(value: str | None, *, field: str) -> list[str]:
    if value is None or not str(value).strip():
        return []
    parts = [p.strip() for p in str(value).split(",")]
    return [validate_email(part, field=field) for part in parts if part]


def _looks_like_html(body: str) -> bool:
    lowered = body.lower()
    return "<html" in lowered or "</p>" in lowered or "<br" in lowered or "<div" in lowered


def build_raw_message(
    *,
    to: str,
    subject: str,
    body: str,
    cc: list[str] | None = None,
    bcc: list[str] | None = None,
) -> str:
    """Build a base64url-encoded MIME message for Gmail API users.messages.send."""
    to_addr = validate_email(to, field="to")
    subject_clean = subject.strip()
    if not subject_clean:
        raise ToolError("subject must not be empty")
    if not body:
        raise ToolError("body must not be empty")
    if len(body) > MAX_BODY_CHARS:
        raise ToolError(f"body exceeds maximum length of {MAX_BODY_CHARS} characters")

    cc_list = cc or []
    bcc_list = bcc or []

    if _looks_like_html(body):
        message: MIMEMultipart | MIMEText = MIMEMultipart("alternative")
        message["To"] = to_addr
        message["Subject"] = subject_clean
        if cc_list:
            message["Cc"] = ", ".join(cc_list)
        if bcc_list:
            message["Bcc"] = ", ".join(bcc_list)
        message.attach(MIMEText(re.sub(r"<[^>]+>", "", body), "plain", "utf-8"))
        message.attach(MIMEText(body, "html", "utf-8"))
    else:
        message = MIMEText(body, "plain", "utf-8")
        message["To"] = to_addr
        message["Subject"] = subject_clean
        if cc_list:
            message["Cc"] = ", ".join(cc_list)
        if bcc_list:
            message["Bcc"] = ", ".join(bcc_list)

    raw_bytes = base64.urlsafe_b64encode(message.as_bytes())
    return raw_bytes.decode("utf-8")


def send_email(
    gmail: Resource,
    *,
    to: str,
    subject: str,
    body: str,
    cc: str | None = None,
    bcc: str | None = None,
) -> dict[str, Any]:
    """Validate, encode, and send an email via Gmail API."""
    cc_list = validate_email_list(cc, field="cc")
    bcc_list = validate_email_list(bcc, field="bcc")
    raw = build_raw_message(
        to=to,
        subject=subject,
        body=body,
        cc=cc_list,
        bcc=bcc_list,
    )

    def _send() -> dict[str, Any]:
        return (
            gmail.users()
            .messages()
            .send(userId="me", body={"raw": raw})
            .execute()
        )

    sent = with_google_retries(_send, resource="Gmail message")

    return {
        "status": "sent",
        "message_id": sent.get("id"),
        "thread_id": sent.get("threadId"),
        "to": validate_email(to, field="to"),
        "subject": subject.strip(),
        "cc": cc_list or None,
        "bcc": bcc_list or None,
    }
