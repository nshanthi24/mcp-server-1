"""Map Google API and domain errors to agent-facing messages."""

from __future__ import annotations

import json
from typing import Any

from googleapiclient.errors import HttpError


class ToolError(Exception):
    """Handled tool failure that should be returned to the MCP client."""

    def __init__(self, message: str, *, status: str = "error", details: dict[str, Any] | None = None):
        super().__init__(message)
        self.message = message
        self.status = status
        self.details = details or {}

    def to_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"status": self.status, "error": self.message}
        payload.update(self.details)
        return payload


def map_http_error(exc: HttpError, *, resource: str = "resource") -> ToolError:
    """Convert a Google API HttpError into a clear ToolError."""
    status = getattr(exc.resp, "status", None) if exc.resp is not None else None
    reason = _extract_reason(exc)

    if status == 401:
        message = (
            "Google authentication failed or expired (401). "
            "Delete token.json and re-run OAuth consent, or check GOOGLE_TOKEN_PATH."
        )
    elif status == 403:
        message = (
            f"Permission denied for {resource} (403). "
            "Ensure the authenticated account has access and OAuth scopes include "
            "gmail.send / documents as required."
        )
        if reason:
            message = f"{message} Google reason: {reason}"
    elif status == 404:
        message = f"{resource.capitalize()} not found or inaccessible (404)."
        if reason:
            message = f"{message} Google reason: {reason}"
    elif status == 429:
        message = (
            "Google API rate limit exceeded (429). Wait briefly and retry the request."
        )
    elif status is not None and status >= 500:
        message = (
            f"Google API temporary failure ({status}). Retry the request shortly."
        )
        if reason:
            message = f"{message} Google reason: {reason}"
    else:
        message = f"Google API error ({status or 'unknown'}): {reason or str(exc)}"

    return ToolError(message, details={"http_status": status, "google_reason": reason})


def _extract_reason(exc: HttpError) -> str | None:
    try:
        content = exc.content.decode("utf-8") if isinstance(exc.content, bytes) else str(exc.content)
        data = json.loads(content)
        error = data.get("error") or {}
        if isinstance(error, dict):
            errors = error.get("errors") or []
            if errors and isinstance(errors[0], dict):
                return errors[0].get("message") or errors[0].get("reason")
            return error.get("message")
        return str(error)
    except Exception:
        return None


def result_json(payload: dict[str, Any]) -> str:
    """Serialize a tool result as JSON text for maximum MCP client compatibility."""
    return json.dumps(payload, indent=2, ensure_ascii=False)
