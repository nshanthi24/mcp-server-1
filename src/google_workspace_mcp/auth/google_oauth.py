"""Google OAuth 2.0 helpers (credentials.json → token.json)."""

from __future__ import annotations

import json
import logging
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from google_workspace_mcp.auth.curl_http import curl_available, curl_request, python_https_works

logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/documents",
]


def get_credentials(
    credentials_path: Path,
    token_path: Path,
    *,
    allow_interactive: bool | None = None,
) -> Credentials:
    """
    Load or refresh user credentials; optionally run the browser OAuth flow.

    Interactive consent runs only when a TTY is available (or allow_interactive=True).
    Headless/cloud starts fail fast with instructions to bootstrap token.json offline.
    """
    if allow_interactive is None:
        allow_interactive = sys.stdin.isatty()

    creds: Credentials | None = None
    if token_path.is_file():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        logger.info("Refreshing Google OAuth access token")
        creds = _refresh_credentials(creds)
        _save_token(creds, token_path)
        return creds

    if not allow_interactive:
        raise RuntimeError(
            "Google OAuth token missing or invalid and no interactive TTY is available. "
            f"Run `uv run python scripts/generate_token.py` once to create {token_path}, "
            "or copy a valid token.json to GOOGLE_TOKEN_PATH before starting in HTTP/cloud mode."
        )

    if not credentials_path.is_file():
        raise FileNotFoundError(
            f"OAuth client secrets not found at {credentials_path}. "
            "Set GOOGLE_CREDENTIALS_PATH to your downloaded credentials.json."
        )

    logger.info("Starting interactive Google OAuth consent flow")
    creds = _run_stdlib_local_flow(credentials_path)
    _save_token(creds, token_path)
    return creds


def _client_config(credentials_path: Path) -> dict:
    data = json.loads(credentials_path.read_text(encoding="utf-8"))
    return data.get("installed") or data.get("web") or data


def _refresh_credentials(creds: Credentials) -> Credentials:
    if python_https_works():
        creds.refresh(Request())
        return creds

    if not curl_available():
        raise RuntimeError(
            "Python HTTPS is broken on this machine (OPENSSL_Applink) and curl is unavailable. "
            "Remove conflicting OpenSSL DLLs (e.g. MySQL on PATH / System32\\libcrypto.dll) "
            "or install curl.exe."
        )

    from google_workspace_mcp.auth.curl_http import CurlAuthRequest

    logger.warning("Refreshing Google token via curl.exe (Python HTTPS unavailable)")
    creds.refresh(CurlAuthRequest())
    return creds


def _exchange_code_with_curl(
    *,
    credentials_path: Path,
    code: str,
    code_verifier: str | None,
    redirect_uri: str,
) -> Credentials:
    cfg = _client_config(credentials_path)
    form: dict[str, str] = {
        "code": code,
        "client_id": cfg["client_id"],
        "client_secret": cfg["client_secret"],
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
    }
    if code_verifier:
        form["code_verifier"] = code_verifier

    status, _headers, body = curl_request(
        cfg.get("token_uri", "https://oauth2.googleapis.com/token"),
        method="POST",
        data=form,
    )
    payload = json.loads(body.decode("utf-8"))
    if status >= 400:
        raise RuntimeError(f"Token exchange failed ({status}): {payload}")

    return Credentials(
        token=payload["access_token"],
        refresh_token=payload.get("refresh_token"),
        token_uri=cfg.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=cfg["client_id"],
        client_secret=cfg["client_secret"],
        scopes=SCOPES,
    )


def _run_stdlib_local_flow(credentials_path: Path, port: int = 8080) -> Credentials:
    """OAuth callback via stdlib HTTPServer; token exchange via Python HTTPS or curl."""
    flow = InstalledAppFlow.from_client_secrets_file(str(credentials_path), SCOPES)
    redirect_uri = f"http://localhost:{port}/"
    flow.redirect_uri = redirect_uri

    auth_url, _state = flow.authorization_url(
        access_type="offline",
        prompt="consent",
        include_granted_scopes="true",
    )

    result: dict[str, str | None] = {"code": None, "error": None}
    done = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            query = parse_qs(urlparse(self.path).query)
            if "error" in query:
                result["error"] = query["error"][0]
            if "code" in query:
                result["code"] = query["code"][0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            body = (
                "<html><body><h2>Authorization complete.</h2>"
                "<p>You can close this tab and return to the terminal.</p>"
                "</body></html>"
            )
            self.wfile.write(body.encode("utf-8"))
            done.set()

        def log_message(self, format: str, *args: object) -> None:  # noqa: A003
            logger.debug("oauth-callback: " + format, *args)

    server = HTTPServer(("localhost", port), Handler)

    def _serve() -> None:
        while not done.is_set():
            server.handle_request()

    thread = threading.Thread(target=_serve, daemon=True)
    thread.start()

    print(f"\nOpen this URL in your browser to authorize:\n\n{auth_url}\n", flush=True)
    print(f"Waiting for Google redirect to {redirect_uri} ...", flush=True)
    try:
        webbrowser.open(auth_url)
    except Exception:
        pass

    if not done.wait(timeout=300):
        server.server_close()
        raise RuntimeError(
            "OAuth timed out waiting for the browser callback. "
            f"Ensure {redirect_uri} is allowed for this OAuth client, then retry."
        )

    server.server_close()
    thread.join(timeout=5)

    if result["error"]:
        raise RuntimeError(f"Google OAuth error: {result['error']}")
    if not result["code"]:
        raise RuntimeError("OAuth callback did not include an authorization code.")

    print("Authorization code received; exchanging for tokens...", flush=True)

    code_verifier = getattr(flow, "code_verifier", None)
    if python_https_works():
        flow.fetch_token(code=result["code"])
        return flow.credentials

    if not curl_available():
        raise RuntimeError(
            "Python HTTPS is broken (OPENSSL_Applink) and curl was not found. "
            "Install curl or fix OpenSSL DLL conflicts, then retry."
        )

    print("Python HTTPS unavailable; exchanging token via curl.exe ...", flush=True)
    return _exchange_code_with_curl(
        credentials_path=credentials_path,
        code=result["code"],
        code_verifier=code_verifier,
        redirect_uri=redirect_uri,
    )


def _save_token(creds: Credentials, token_path: Path) -> None:
    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(creds.to_json(), encoding="utf-8")
    logger.info("Wrote Google OAuth token to %s", token_path)
