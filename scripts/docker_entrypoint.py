#!/usr/bin/env python3
"""Container/Railway entrypoint: bootstrap Google secrets, then start MCP HTTP server."""

from __future__ import annotations

import base64
import os
import sys
from pathlib import Path
from shutil import which


def _decode_b64(value: str, label: str) -> bytes:
    try:
        return base64.b64decode(value, validate=False)
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"Invalid base64 in {label}: {exc}") from exc


def _ensure_writable_dir(preferred: Path) -> Path:
    candidates = [preferred, Path("/tmp/google-secrets")]
    for path in candidates:
        try:
            path.mkdir(parents=True, exist_ok=True)
            probe = path / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            return path
        except OSError:
            continue
    raise SystemExit(
        f"No writable secrets directory (tried {', '.join(str(p) for p in candidates)})."
    )


def _write_secret(path: Path, data: bytes, label: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        print(f"Wrote {label} -> {path}", file=sys.stderr)
    except OSError as exc:
        raise SystemExit(
            f"Cannot write {label} to {path}: {exc}. "
            "Mount a writable volume at /secrets or use GOOGLE_*_B64."
        ) from exc


def bootstrap_secrets() -> None:
    """
    Materialize credentials/token files.

    Priority:
    1. GOOGLE_*_B64 env vars (decode into configured paths)
    2. Existing files at GOOGLE_*_PATH (volume / bind mount)
    """
    creds_path = Path(
        os.environ.get("GOOGLE_CREDENTIALS_PATH", "/secrets/credentials.json")
    )
    token_path = Path(os.environ.get("GOOGLE_TOKEN_PATH", "/secrets/token.json"))

    secrets_dir = _ensure_writable_dir(creds_path.parent)
    if secrets_dir != creds_path.parent:
        print(
            f"Secrets dir {creds_path.parent} not writable; using {secrets_dir}",
            file=sys.stderr,
        )
        creds_path = secrets_dir / "credentials.json"
        token_path = secrets_dir / "token.json"

    creds_b64 = (os.environ.get("GOOGLE_CREDENTIALS_B64") or "").strip()
    token_b64 = (os.environ.get("GOOGLE_TOKEN_B64") or "").strip()

    if creds_b64:
        _write_secret(
            creds_path, _decode_b64(creds_b64, "GOOGLE_CREDENTIALS_B64"), "credentials"
        )
    if token_b64:
        _write_secret(token_path, _decode_b64(token_b64, "GOOGLE_TOKEN_B64"), "token")

    if not creds_path.is_file():
        raise SystemExit(
            f"Google credentials missing at {creds_path}. "
            "Set GOOGLE_CREDENTIALS_B64 or mount credentials.json on a volume."
        )
    if not token_path.is_file():
        raise SystemExit(
            f"Google token missing at {token_path}. "
            "Generate token.json locally, then set GOOGLE_TOKEN_B64 or mount it on a volume."
        )

    os.environ["GOOGLE_CREDENTIALS_PATH"] = str(creds_path.resolve())
    os.environ["GOOGLE_TOKEN_PATH"] = str(token_path.resolve())


def main() -> None:
    os.environ.setdefault("MCP_TRANSPORT", "http")
    os.environ.setdefault("MCP_HOST", "0.0.0.0")
    if not os.environ.get("MCP_PORT"):
        os.environ["MCP_PORT"] = os.environ.get("PORT") or "8000"

    if not (os.environ.get("MCP_API_KEY") or "").strip():
        raise SystemExit(
            "MCP_API_KEY is required for HTTP transport. "
            "Set it in Railway Variables before deploying."
        )

    bootstrap_secrets()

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
            "server.py",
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
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    src = root / "src"
    if src.is_dir() and str(src) not in sys.path:
        sys.path.insert(0, str(src))
    main()
