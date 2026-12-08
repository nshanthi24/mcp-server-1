"""
Vercel Python entrypoint.

Exports a top-level ASGI `app` (lazy-initialized) so the build can succeed
before secrets are present; secrets are required on first request.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

# Ensure src/ layout imports work when Vercel installs deps without editable install.
_ROOT = Path(__file__).resolve().parent
_SRC = _ROOT / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))


class _LazyMCPApp:
    """Defer FastMCP/Google init until the first ASGI call (request or lifespan)."""

    def __init__(self) -> None:
        self._app: Any | None = None

    def _ensure(self) -> Any:
        if self._app is None:
            from google_workspace_mcp.asgi import create_asgi_app

            self._app = create_asgi_app()
        return self._app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        app = self._ensure()
        await app(scope, receive, send)


app = _LazyMCPApp()
