"""Shared secret bootstrap for Railway/Docker and Vercel serverless."""

from __future__ import annotations

import base64
import logging
import os
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)


def _decode_b64(value: str, label: str) -> bytes:
    try:
        return base64.b64decode(value, validate=False)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Invalid base64 in {label}: {exc}") from exc


def _ensure_writable_dir(preferred: Path) -> Path:
    candidates = [
        preferred,
        Path(tempfile.gettempdir()) / "google-secrets",
        Path("/tmp/google-secrets"),
    ]
    seen: set[str] = set()
    for path in candidates:
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        try:
            path.mkdir(parents=True, exist_ok=True)
            probe = path / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            return path
        except OSError:
            continue
    raise RuntimeError(
        f"No writable secrets directory (tried {', '.join(str(p) for p in candidates)})."
    )


def _write_secret(path: Path, data: bytes, label: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    logger.info("Wrote %s -> %s", label, path)


def bootstrap_secrets(
    *,
    default_dir: str | None = None,
) -> tuple[Path, Path]:
    """
    Materialize credentials/token files and update env paths.

    Priority:
    1. GOOGLE_*_B64 env vars
    2. Existing files at GOOGLE_*_PATH

    Returns (credentials_path, token_path).
    """
    fallback_dir = default_dir or str(Path(tempfile.gettempdir()) / "google-secrets")
    creds_path = Path(
        os.environ.get("GOOGLE_CREDENTIALS_PATH", str(Path(fallback_dir) / "credentials.json"))
    )
    token_path = Path(
        os.environ.get("GOOGLE_TOKEN_PATH", str(Path(fallback_dir) / "token.json"))
    )

    secrets_dir = _ensure_writable_dir(creds_path.parent)
    if secrets_dir != creds_path.parent:
        logger.warning(
            "Secrets dir %s not writable; using %s", creds_path.parent, secrets_dir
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
        raise RuntimeError(
            f"Google credentials missing at {creds_path}. "
            "Set GOOGLE_CREDENTIALS_B64 in Vercel/Railway env vars."
        )
    if not token_path.is_file():
        raise RuntimeError(
            f"Google token missing at {token_path}. "
            "Set GOOGLE_TOKEN_B64 (from local token.json) in env vars."
        )

    os.environ["GOOGLE_CREDENTIALS_PATH"] = str(creds_path.resolve())
    os.environ["GOOGLE_TOKEN_PATH"] = str(token_path.resolve())
    return creds_path.resolve(), token_path.resolve()
