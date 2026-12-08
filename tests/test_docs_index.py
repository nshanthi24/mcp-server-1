"""Google Docs insert-index and append unit tests."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from google_workspace_mcp.errors import ToolError
from google_workspace_mcp.services.docs import append_text_to_doc, compute_insert_index


def test_compute_insert_index_end_minus_one() -> None:
    document = {
        "body": {
            "content": [
                {"endIndex": 1},
                {"endIndex": 42},
            ]
        }
    }
    assert compute_insert_index(document) == 41


def test_compute_insert_index_empty_body() -> None:
    with pytest.raises(ToolError, match="empty"):
        compute_insert_index({"body": {"content": []}})


def test_append_text_to_doc_batch_update() -> None:
    docs = MagicMock()
    docs.documents.return_value.get.return_value.execute.return_value = {
        "title": "Notes",
        "body": {"content": [{"endIndex": 10}]},
    }
    docs.documents.return_value.batchUpdate.return_value.execute.return_value = {}

    result = append_text_to_doc(
        docs,
        document_id="DOC123",
        text="Meeting notes: Approved Q4 budget.",
        add_newline=True,
    )

    assert result["status"] == "appended"
    assert result["document_id"] == "DOC123"
    assert result["chars_appended"] == len("\nMeeting notes: Approved Q4 budget.")
    assert result["title"] == "Notes"

    batch_kwargs = docs.documents.return_value.batchUpdate.call_args.kwargs
    assert batch_kwargs["documentId"] == "DOC123"
    request = batch_kwargs["body"]["requests"][0]["insertText"]
    assert request["location"]["index"] == 9
    assert request["text"].startswith("\n")


def test_append_without_newline() -> None:
    docs = MagicMock()
    docs.documents.return_value.get.return_value.execute.return_value = {
        "title": "Notes",
        "body": {"content": [{"endIndex": 2}]},
    }
    docs.documents.return_value.batchUpdate.return_value.execute.return_value = {}

    result = append_text_to_doc(
        docs,
        document_id="DOC123",
        text="tail",
        add_newline=False,
    )
    assert result["chars_appended"] == 4
    request = docs.documents.return_value.batchUpdate.call_args.kwargs["body"]["requests"][0][
        "insertText"
    ]
    assert request["text"] == "tail"
