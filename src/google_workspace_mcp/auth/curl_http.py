"""curl.exe HTTPS helpers for Windows hosts where Python OpenSSL is broken."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Mapping
from urllib.parse import urlencode

logger = logging.getLogger(__name__)


def curl_available() -> bool:
    return shutil.which("curl.exe") is not None or shutil.which("curl") is not None


def _curl_bin() -> str:
    return shutil.which("curl.exe") or shutil.which("curl") or "curl"


def python_https_works() -> bool:
    """
    Probe Python HTTPS in a subprocess.

    On some Windows setups OpenSSL aborts the process (OPENSSL_Applink),
    which cannot be caught in-process.
    """
    probe = (
        "import urllib.request; "
        "urllib.request.urlopen('https://www.google.com', timeout=10).read(1)"
    )
    try:
        completed = subprocess.run(
            [sys.executable, "-c", probe],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except Exception:
        return False
    return completed.returncode == 0


def curl_request(
    url: str,
    *,
    method: str = "GET",
    headers: Mapping[str, str] | None = None,
    data: dict[str, str] | bytes | str | None = None,
    json_body: dict[str, Any] | None = None,
    timeout: int = 60,
) -> tuple[int, dict[str, str], bytes]:
    """
    Perform an HTTPS request via curl (Schannel on Windows).

    Returns (status_code, response_headers, body_bytes).
    """
    curl = _curl_bin()
    with tempfile.TemporaryDirectory() as tmp:
        header_file = Path(tmp) / "headers.txt"
        body_file = Path(tmp) / "body.bin"
        cmd: list[str] = [
            curl,
            "-sS",
            "-X",
            method.upper(),
            "--max-time",
            str(timeout),
            "-D",
            str(header_file),
            "-o",
            str(body_file),
            "-w",
            "%{http_code}",
        ]

        for key, value in (headers or {}).items():
            cmd.extend(["-H", f"{key}: {value}"])

        if json_body is not None:
            payload = json.dumps(json_body)
            cmd.extend(["-H", "Content-Type: application/json"])
            cmd.extend(["--data-binary", payload])
        elif isinstance(data, dict):
            cmd.extend(["--data", urlencode(data)])
        elif isinstance(data, bytes):
            bin_path = Path(tmp) / "req.bin"
            bin_path.write_bytes(data)
            cmd.extend(["--data-binary", f"@{bin_path}"])
        elif isinstance(data, str):
            cmd.extend(["--data-binary", data])

        cmd.append(url)
        logger.debug("curl %s %s", method.upper(), url)
        completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if completed.returncode != 0:
            err = completed.stderr.strip() or completed.stdout.strip()
            raise RuntimeError(f"curl failed ({completed.returncode}): {err}")

        status = int(completed.stdout.strip() or "0")
        raw_headers = header_file.read_text(encoding="utf-8", errors="replace")
        body = body_file.read_bytes()

    parsed_headers: dict[str, str] = {}
    for line in raw_headers.splitlines():
        if ":" in line and not line.lower().startswith("http/"):
            name, value = line.split(":", 1)
            parsed_headers[name.strip().lower()] = value.strip()

    return status, parsed_headers, body


class CurlAuthResponse:
    """google.auth.transport.Response-compatible object."""

    def __init__(self, status: int, headers: Mapping[str, str], data: bytes) -> None:
        self.status = status
        self.headers = dict(headers)
        self.data = data


class CurlAuthRequest:
    """google.auth.transport.Request-compatible callable using curl.exe."""

    def __call__(
        self,
        url: str,
        method: str = "GET",
        body: bytes | None = None,
        headers: Mapping[str, str] | None = None,
        timeout: int | None = None,
        **_kwargs: Any,
    ) -> CurlAuthResponse:
        status, resp_headers, data = curl_request(
            url,
            method=method,
            headers=dict(headers or {}),
            data=body,
            timeout=int(timeout or 60),
        )
        return CurlAuthResponse(status, resp_headers, data)


class CurlHttplib2Response(dict):
    """Minimal httplib2.Response-like mapping."""

    def __init__(self, status: int, headers: Mapping[str, str]) -> None:
        super().__init__({k.lower(): v for k, v in headers.items()})
        self.status = int(status)
        self.reason = "OK" if 200 <= self.status < 300 else "Error"


class CurlHttplib2:
    """Minimal httplib2.Http-compatible client backed by curl.exe."""

    def request(
        self,
        uri: str,
        method: str = "GET",
        body: bytes | str | None = None,
        headers: Mapping[str, str] | None = None,
        redirections: int = 5,  # noqa: ARG002
        connection_type: Any = None,  # noqa: ARG002
    ) -> tuple[CurlHttplib2Response, bytes]:
        data: bytes | str | None = body
        if isinstance(body, str):
            data = body.encode("utf-8")
        status, resp_headers, content = curl_request(
            uri,
            method=method,
            headers=dict(headers or {}),
            data=data if data is not None else None,
        )
        return CurlHttplib2Response(status, resp_headers), content

    def close(self) -> None:
        return None
