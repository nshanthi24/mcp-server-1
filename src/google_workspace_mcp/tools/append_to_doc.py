"""MCP tool: append_to_google_doc."""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING

from mcp.types import ToolAnnotations
from pydantic import ValidationError

from google_workspace_mcp.errors import ToolError, result_json
from google_workspace_mcp.schemas import AppendToGoogleDocInput
from google_workspace_mcp.services.docs import append_text_to_doc

if TYPE_CHECKING:
    from fastmcp import FastMCP

    from google_workspace_mcp.services.container import GoogleServices

logger = logging.getLogger(__name__)


def register_append_to_doc(mcp: FastMCP, services: GoogleServices) -> None:
    @mcp.tool(
        name="append_to_google_doc",
        title="Append to Google Doc",
        description=(
            "Append text to the end of an existing Google Doc. "
            "document_id is the ID from the Doc URL "
            "(https://docs.google.com/document/d/<DOCUMENT_ID>/edit). "
            "When add_newline is true (default), a newline is prepended so the "
            "text starts on a new paragraph."
        ),
        annotations=ToolAnnotations(
            readOnlyHint=False,
            destructiveHint=False,
            idempotentHint=False,
            openWorldHint=True,
        ),
    )
    def append_to_google_doc(
        document_id: str,
        text: str,
        add_newline: bool = True,
    ) -> str:
        """
        Append text to a Google Doc.

        Args:
            document_id: Google Doc ID from the document URL (required).
            text: Content to append (required).
            add_newline: Prepend a newline before inserting (default true).
        """
        started = time.perf_counter()
        try:
            params = AppendToGoogleDocInput(
                document_id=document_id,
                text=text,
                add_newline=add_newline,
            )
            result = append_text_to_doc(
                services.docs,
                document_id=params.document_id,
                text=params.text,
                add_newline=params.add_newline,
            )
            logger.info(
                "tool=append_to_google_doc status=ok document_id=%s chars=%s latency_ms=%.1f",
                result.get("document_id"),
                result.get("chars_appended"),
                (time.perf_counter() - started) * 1000,
            )
            return result_json(result)
        except ValidationError as exc:
            return result_json(
                {
                    "status": "error",
                    "error": f"Invalid append_to_google_doc arguments: {exc}",
                }
            )
        except ToolError as exc:
            logger.warning(
                "tool=append_to_google_doc status=error error=%s latency_ms=%.1f",
                exc.message,
                (time.perf_counter() - started) * 1000,
            )
            return result_json(exc.to_payload())
        except Exception:
            logger.exception(
                "tool=append_to_google_doc status=unexpected_error latency_ms=%.1f",
                (time.perf_counter() - started) * 1000,
            )
            return result_json(
                {
                    "status": "error",
                    "error": "Unexpected server error while appending to document. Check server logs.",
                }
            )
