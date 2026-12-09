"""
Vercel Python / FastAPI entrypoint.

Vercel requires a top-level FastAPI instance named `app`.
MCP Streamable HTTP is mounted from FastMCP (stateless).
"""

from __future__ import annotations

import sys
from contextlib import asynccontextmanager, nullcontext
from pathlib import Path
from typing import Any, AsyncIterator

# Ensure src/ layout imports work when Vercel installs only requirements.txt
_ROOT = Path(__file__).resolve().parent
_SRC = _ROOT / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from fastapi import FastAPI
from fastapi.responses import JSONResponse


def _build_mcp_asgi() -> Any:
    from google_workspace_mcp.asgi import create_asgi_app

    return create_asgi_app()


def create_app() -> FastAPI:
    """
    Build the FastAPI app Vercel detects.

    If Google/MCP secrets are missing at import/build time, still export a
    valid FastAPI `app` so the deploy succeeds; /health and /mcp then return
    a clear 503 until env vars are configured.
    """
    init_error: str | None = None
    mcp_asgi: Any | None = None

    try:
        mcp_asgi = _build_mcp_asgi()
    except Exception as exc:  # noqa: BLE001
        init_error = str(exc)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if mcp_asgi is not None and hasattr(mcp_asgi, "lifespan"):
            ctx = mcp_asgi.lifespan(app)
        else:
            ctx = nullcontext()
        async with ctx:
            yield

    app = FastAPI(
        title="google-workspace-mcp",
        version="0.1.0",
        lifespan=lifespan,
    )

    @app.get("/")
    async def root() -> dict[str, str]:
        return {
            "service": "google-workspace-mcp",
            "health": "/health",
            "mcp": "/mcp",
        }

    @app.get("/health")
    async def health() -> JSONResponse:
        if init_error:
            return JSONResponse(
                {
                    "ok": False,
                    "service": "google-workspace-mcp",
                    "error": init_error,
                    "hint": (
                        "Set MCP_API_KEY, GOOGLE_CREDENTIALS_B64, and GOOGLE_TOKEN_B64 "
                        "in Vercel → Settings → Environment Variables, then redeploy."
                    ),
                },
                status_code=503,
            )
        return JSONResponse({"ok": True, "service": "google-workspace-mcp"})

    if mcp_asgi is not None:
        # FastMCP serves /mcp (and its own /health). Mount at "/" so /mcp is unchanged.
        app.mount("/", mcp_asgi)
    else:

        @app.api_route("/mcp", methods=["GET", "POST", "DELETE", "OPTIONS"])
        @app.api_route("/mcp/{full_path:path}", methods=["GET", "POST", "DELETE", "OPTIONS"])
        async def mcp_unavailable(full_path: str = "") -> JSONResponse:
            return JSONResponse(
                {
                    "error": init_error or "MCP app failed to initialize",
                    "hint": (
                        "Set MCP_API_KEY, GOOGLE_CREDENTIALS_B64, and GOOGLE_TOKEN_B64 "
                        "then redeploy."
                    ),
                },
                status_code=503,
            )

    return app


# Vercel / FastAPI preset looks for: app = FastAPI()  (or a FastAPI instance)
app = create_app()
