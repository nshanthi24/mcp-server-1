"""Authorized Google API client container."""

from __future__ import annotations

import logging

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import Resource, build

from google_workspace_mcp.auth.curl_http import (
    CurlAuthRequest,
    CurlHttplib2,
    curl_available,
    python_https_works,
)

logger = logging.getLogger(__name__)


class GoogleServices:
    """Holds Gmail and Docs API clients for a single OAuth identity."""

    def __init__(self, credentials: Credentials) -> None:
        self.credentials = credentials
        if python_https_works():
            logger.info("Using Python HTTPS for Google API clients")
            self.gmail: Resource = build(
                "gmail", "v1", credentials=credentials, cache_discovery=False
            )
            self.docs: Resource = build(
                "docs", "v1", credentials=credentials, cache_discovery=False
            )
            return

        if not curl_available():
            raise RuntimeError(
                "Python HTTPS is broken on this machine (OPENSSL_Applink) and curl.exe "
                "was not found. Fix OpenSSL DLL conflicts or install curl, then retry."
            )

        logger.warning(
            "Python HTTPS is broken (OPENSSL_Applink); using curl.exe transport for Google APIs"
        )
        # Ensure credential refresh also uses curl, not Python ssl.
        if credentials.expired and credentials.refresh_token:
            credentials.refresh(CurlAuthRequest())

        from google_auth_httplib2 import AuthorizedHttp

        authed = AuthorizedHttp(credentials, http=CurlHttplib2(), refresh_status_codes=(401,))
        # Monkeypatch refresh transport used by google-auth when possible
        self.gmail = build("gmail", "v1", http=authed, cache_discovery=False)
        self.docs = build("docs", "v1", http=authed, cache_discovery=False)
