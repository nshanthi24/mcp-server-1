"""Bounded retries for transient Google API failures (architecture §4.4)."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import TypeVar

from googleapiclient.errors import HttpError

from google_workspace_mcp.errors import map_http_error

logger = logging.getLogger(__name__)

T = TypeVar("T")

_RETRYABLE = {429, 500, 502, 503, 504}


def with_google_retries(
    operation: Callable[[], T],
    *,
    resource: str,
    attempts: int = 3,
    base_delay_sec: float = 0.6,
) -> T:
    """
    Run a Google API call with bounded exponential backoff on 429/5xx.

    Non-retryable HttpErrors are mapped to ToolError immediately.
    """
    last_exc: HttpError | None = None
    for attempt in range(1, attempts + 1):
        try:
            return operation()
        except HttpError as exc:
            last_exc = exc
            status = getattr(exc.resp, "status", None) if exc.resp is not None else None
            if status in _RETRYABLE and attempt < attempts:
                delay = base_delay_sec * (2 ** (attempt - 1))
                logger.warning(
                    "Google API transient error status=%s resource=%s attempt=%s/%s; "
                    "retrying in %.1fs",
                    status,
                    resource,
                    attempt,
                    attempts,
                    delay,
                )
                time.sleep(delay)
                continue
            raise map_http_error(exc, resource=resource) from exc

    assert last_exc is not None
    raise map_http_error(last_exc, resource=resource)
