"""Error mapping tests."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

from google_workspace_mcp.errors import map_http_error, result_json


def _http_error(status: int, message: str = "boom"):
    exc = MagicMock()
    exc.resp = SimpleNamespace(status=status)
    exc.content = (
        '{"error":{"message":"%s","errors":[{"message":"%s"}]}}' % (message, message)
    ).encode("utf-8")
    # map_http_error expects googleapiclient.errors.HttpError duck typing
    return exc


def test_map_404() -> None:
    err = map_http_error(_http_error(404, "notFound"), resource="Google Doc")
    assert "404" in err.message
    assert err.details["http_status"] == 404


def test_map_403() -> None:
    err = map_http_error(_http_error(403), resource="Google Doc")
    assert "403" in err.message


def test_map_401() -> None:
    err = map_http_error(_http_error(401), resource="Gmail message")
    assert "401" in err.message


def test_result_json_roundtrip() -> None:
    payload = {"status": "sent", "message_id": "abc"}
    text = result_json(payload)
    assert '"status": "sent"' in text
