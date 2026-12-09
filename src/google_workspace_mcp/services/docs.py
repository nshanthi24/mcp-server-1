"""Google Docs append helpers."""

from __future__ import annotations

from typing import Any

from googleapiclient.discovery import Resource

from google_workspace_mcp.errors import ToolError
from google_workspace_mcp.services.retries import with_google_retries

MAX_TEXT_CHARS = 100_000


def compute_insert_index(document: dict[str, Any]) -> int:
    """
    Return the Docs API insert index for appending at the end of the body.

    Uses endIndex - 1 so the insertion stays inside the final body section.
    """
    body = document.get("body") or {}
    content = body.get("content") or []
    if not content:
        raise ToolError("Document body is empty or missing content structure")

    end_index = content[-1].get("endIndex")
    if not isinstance(end_index, int) or end_index < 1:
        raise ToolError("Could not determine document end index from documents.get response")

    return end_index - 1


def append_text_to_doc(
    docs: Resource,
    *,
    document_id: str,
    text: str,
    add_newline: bool = True,
) -> dict[str, Any]:
    """Append text to the end of a Google Doc via get + batchUpdate InsertText."""
    doc_id = document_id.strip()
    if not doc_id:
        raise ToolError("document_id must not be empty")
    if text is None or text == "":
        raise ToolError("text must not be empty")
    if len(text) > MAX_TEXT_CHARS:
        raise ToolError(f"text exceeds maximum length of {MAX_TEXT_CHARS} characters")

    content = ("\n" if add_newline else "") + text

    def _append() -> dict[str, Any]:
        document = docs.documents().get(documentId=doc_id).execute()
        insert_at = compute_insert_index(document)
        docs.documents().batchUpdate(
            documentId=doc_id,
            body={
                "requests": [
                    {
                        "insertText": {
                            "location": {"index": insert_at},
                            "text": content,
                        }
                    }
                ]
            },
        ).execute()
        return document

    document = with_google_retries(_append, resource="Google Doc")

    return {
        "status": "appended",
        "document_id": doc_id,
        "chars_appended": len(content),
        "add_newline": add_newline,
        "title": document.get("title"),
    }
