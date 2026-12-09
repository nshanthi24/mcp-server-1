"""Shared secret bootstrap for Railway/Docker and Vercel serverless."""

from __future__ import annotations

import base64
import logging
import os
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)


def _materialize_secret_value(raw: str, label: str) -> bytes:
    """
    Accept either:
    - base64 of the JSON file (preferred: GOOGLE_*_B64), or
    - raw JSON text (if the value starts with '{' — common Vercel paste mistake)
    """
    value = raw.strip().strip('"').strip("'")
    if not value:
        raise RuntimeError(f"{label} is empty")

    if value.startswith("{"):
        logger.warning("%s looks like raw JSON; writing as-is (not base64)", label)
        return value.encode("utf-8")

    try:
        decoded = base64.b64decode(value, validate=False)
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Invalid base64 in {label}: {exc}") from exc

    # If decode didn't produce JSON, try treating original as raw JSON fallback
    if not decoded.lstrip().startswith(b"{") and value.startswith("eyJ"):
        # typical base64 JSON prefix is eyJ...
        return decoded
    if decoded.lstrip().startswith(b"{") or decoded.lstrip().startswith(b"["):
        return decoded

    # Last resort: maybe user pasted base64 with whitespace/newlines
    try:
        decoded2 = base64.b64decode("".join(value.split()), validate=False)
        if decoded2.lstrip().startswith(b"{"):
            return decoded2
    except Exception:
        pass

    raise RuntimeError(
        f"{label} is not valid base64 of a JSON file and does not look like raw JSON. "
        "Use the GOOGLE_*_B64 values from .railway/variables.env."
    )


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
    logger.info("Wrote %s -> %s (%s bytes)", label, path, len(data))


def bootstrap_secrets(
    *,
    default_dir: str | None = None,
) -> tuple[Path, Path]:
    """
    Materialize credentials/token files and update env paths.

    Priority:
    1. GOOGLE_*_B64 (or raw JSON) env vars
    2. GOOGLE_*_JSON env vars (raw JSON text)
    3. Existing files at GOOGLE_*_PATH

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

    creds_raw = (
        (os.environ.get("GOOGLE_CREDENTIALS_B64") or "").strip()
        or (os.environ.get("GOOGLE_CREDENTIALS_JSON") or "").strip()
    )
    token_raw = (
        (os.environ.get("GOOGLE_TOKEN_B64") or "").strip()
        or (os.environ.get("GOOGLE_TOKEN_JSON") or "").strip()
    )

    if creds_raw:
        _write_secret(
            creds_path,
            _materialize_secret_value(creds_raw, "GOOGLE_CREDENTIALS_B64/JSON"),
            "credentials",
        )
    if token_raw:
        _write_secret(
            token_path,
            _materialize_secret_value(token_raw, "GOOGLE_TOKEN_B64/JSON"),
            "token",
        )

    if not creds_path.is_file():
        raise RuntimeError(
            f"Google credentials missing at {creds_path}. "
            "Set GOOGLE_CREDENTIALS_B64 in Vercel env vars "
            "(use the value from .railway/variables.env)."
        )
    if not token_path.is_file():
        raise RuntimeError(
            f"Google token missing at {token_path}. "
            "Set GOOGLE_TOKEN_B64 in Vercel env vars "
            "(use the value from .railway/variables.env)."
        )

    os.environ["GOOGLE_CREDENTIALS_PATH"] = str(creds_path.resolve())
    os.environ["GOOGLE_TOKEN_PATH"] = str(token_path.resolve())
    return creds_path.resolve(), token_path.resolve()
