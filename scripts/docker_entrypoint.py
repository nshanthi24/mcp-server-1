#!/usr/bin/env python3
"""Container/Railway entrypoint: bootstrap Google secrets, then start MCP HTTP server."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from shutil import which

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
SRC = ROOT / "src"
if SRC.is_dir() and str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from google_workspace_mcp.bootstrap import bootstrap_secrets  # noqa: E402


def main() -> None:
    os.environ.setdefault("MCP_TRANSPORT", "http")
    os.environ.setdefault("MCP_HOST", "0.0.0.0")
    if not os.environ.get("MCP_PORT"):
        os.environ["MCP_PORT"] = os.environ.get("PORT") or "8000"

    if not (os.environ.get("MCP_API_KEY") or "").strip():
        raise SystemExit(
            "MCP_API_KEY is required for HTTP transport. "
            "Set it in Railway/Vercel Variables before deploying."
        )

    bootstrap_secrets(default_dir="/secrets")

    port = os.environ.get("PORT") or os.environ.get("MCP_PORT") or "8000"
    host = os.environ.get("MCP_HOST", "0.0.0.0")

    print(
        f"Starting google-workspace-mcp on http://{host}:{port}/mcp",
        file=sys.stderr,
    )

    uv = which("uv")
    if uv:
        args = [
            uv,
            "run",
            "run_server.py",
            "--transport",
            "http",
            "--host",
            host,
            "--port",
            str(port),
        ]
    else:
        args = [
            sys.executable,
            "-m",
            "google_workspace_mcp",
            "--transport",
            "http",
            "--host",
            host,
            "--port",
            str(port),
        ]

    os.execvp(args[0], args)


if __name__ == "__main__":
    main()
