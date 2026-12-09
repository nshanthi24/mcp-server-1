"""Google API retry helper tests."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from google_workspace_mcp.errors import ToolError
from google_workspace_mcp.services.retries import with_google_retries


def _http_error(status: int):
    exc = MagicMock()
    exc.resp = SimpleNamespace(status=status)
    exc.content = b'{"error":{"message":"transient","errors":[{"message":"transient"}]}}'
    # Raise as googleapiclient.errors.HttpError duck-type via side_effect object
    return exc


def test_retries_then_succeeds(monkeypatch: pytest.MonkeyPatch) -> None:
    from googleapiclient.errors import HttpError

    calls = {"n": 0}

    def op():
        calls["n"] += 1
        if calls["n"] < 3:
            err = HttpError(resp=SimpleNamespace(status=503, reason="x"), content=b'{"error":{"message":"x"}}')
            raise err
        return {"ok": True}

    monkeypatch.setattr(
        "google_workspace_mcp.services.retries.time.sleep",
        lambda *_a, **_k: None,
    )
    assert with_google_retries(op, resource="Gmail message", attempts=3) == {"ok": True}
    assert calls["n"] == 3


def test_non_retryable_maps_immediately() -> None:
    from googleapiclient.errors import HttpError

    def op():
        raise HttpError(
            resp=SimpleNamespace(status=404, reason="missing"),
            content=b'{"error":{"message":"not found"}}',
        )

    with pytest.raises(ToolError, match="404"):
        with_google_retries(op, resource="Google Doc", attempts=3)
