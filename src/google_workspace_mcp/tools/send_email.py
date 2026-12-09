"""MCP tool: send_email."""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING

from mcp.types import ToolAnnotations
from pydantic import ValidationError

from google_workspace_mcp.errors import ToolError, result_json
from google_workspace_mcp.schemas import SendEmailInput
from google_workspace_mcp.services.gmail import send_email as gmail_send_email

if TYPE_CHECKING:
    from fastmcp import FastMCP

    from google_workspace_mcp.services.container import GoogleServices

logger = logging.getLogger(__name__)


def register_send_email(mcp: FastMCP, services: GoogleServices) -> None:
    @mcp.tool(
        name="send_email",
        title="Send Email",
        description=(
            "Send an email through the authenticated user's Gmail account. "
            "Provide recipient (to), subject, and body. Optional cc/bcc are "
            "comma-separated email addresses. Body may be plain text or HTML."
        ),
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=True,
            idempotentHint=False,
            openWorldHint=True,
        ),
    )
    def send_email(
        to: str,
        subject: str,
        body: str,
        cc: str | None = None,
        bcc: str | None = None,
    ) -> str:
        """
        Send an email via Gmail.

        Args:
            to: Recipient email address (required).
            subject: Email subject line (required).
            body: Plain text or HTML body (required).
            cc: Optional comma-separated CC addresses.
            bcc: Optional comma-separated BCC addresses.
        """
        started = time.perf_counter()
        try:
            params = SendEmailInput(to=to, subject=subject, body=body, cc=cc, bcc=bcc)
            result = gmail_send_email(
                services.gmail,
                to=params.to,
                subject=params.subject,
                body=params.body,
                cc=params.cc,
                bcc=params.bcc,
            )
            logger.info(
                "tool=send_email status=ok message_id=%s latency_ms=%.1f",
                result.get("message_id"),
                (time.perf_counter() - started) * 1000,
            )
            return result_json(result)
        except ValidationError as exc:
            return result_json(
                {"status": "error", "error": f"Invalid send_email arguments: {exc}"}
            )
        except ToolError as exc:
            logger.warning(
                "tool=send_email status=error error=%s latency_ms=%.1f",
                exc.message,
                (time.perf_counter() - started) * 1000,
            )
            return result_json(exc.to_payload())
        except Exception:
            logger.exception(
                "tool=send_email status=unexpected_error latency_ms=%.1f",
                (time.perf_counter() - started) * 1000,
            )
            return result_json(
                {
                    "status": "error",
                    "error": "Unexpected server error while sending email. Check server logs.",
                }
            )
