"""One-shot Google OAuth bootstrap to create token.json."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# Ensure src layout imports work when run via `uv run`
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from google_workspace_mcp.auth.google_oauth import get_credentials  # noqa: E402


def main() -> int:
    load_dotenv(ROOT / ".env")
    creds_path = Path(
        os.environ.get(
            "GOOGLE_CREDENTIALS_PATH",
            ROOT
            / "client_secret_392123849023-a062aj3aap9mkd59rbjkv158s0p840d2.apps.googleusercontent.com.json",
        )
    ).expanduser()
    if not creds_path.is_absolute():
        creds_path = (ROOT / creds_path).resolve()
    else:
        creds_path = creds_path.resolve()

    token_path = Path(os.environ.get("GOOGLE_TOKEN_PATH", ROOT / "token.json")).expanduser()
    if not token_path.is_absolute():
        token_path = (ROOT / token_path).resolve()
    else:
        token_path = token_path.resolve()

    print(f"Credentials: {creds_path}")
    print(f"Token path:  {token_path}")
    print("Starting Google OAuth (browser will open)...")

    creds = get_credentials(creds_path, token_path, allow_interactive=True)
    print("SUCCESS: token.json generated")
    print(f"Valid: {creds.valid}")
    print(f"Scopes: {list(creds.scopes or [])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
