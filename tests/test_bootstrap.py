"""Secret bootstrap unit tests."""

from __future__ import annotations

import base64
import os
import shutil
from pathlib import Path

import pytest

from google_workspace_mcp.bootstrap import bootstrap_secrets

ROOT = Path(__file__).resolve().parents[1]
TEST_DIR = ROOT / ".railway" / "pytest-bootstrap"


@pytest.fixture()
def secret_dir() -> Path:
    if TEST_DIR.exists():
        shutil.rmtree(TEST_DIR, ignore_errors=True)
    TEST_DIR.mkdir(parents=True, exist_ok=True)
    yield TEST_DIR
    shutil.rmtree(TEST_DIR, ignore_errors=True)


def test_bootstrap_from_b64(secret_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    creds = b'{"installed":{"client_id":"x"}}'
    token = b'{"token":"t","refresh_token":"r"}'
    monkeypatch.setenv("GOOGLE_CREDENTIALS_B64", base64.b64encode(creds).decode())
    monkeypatch.setenv("GOOGLE_TOKEN_B64", base64.b64encode(token).decode())
    monkeypatch.setenv("GOOGLE_CREDENTIALS_PATH", str(secret_dir / "credentials.json"))
    monkeypatch.setenv("GOOGLE_TOKEN_PATH", str(secret_dir / "token.json"))

    c_path, t_path = bootstrap_secrets(default_dir=str(secret_dir))
    assert c_path.is_file()
    assert t_path.is_file()
    assert c_path.read_bytes() == creds
    assert t_path.read_bytes() == token
    assert os.environ["GOOGLE_CREDENTIALS_PATH"] == str(c_path)
    assert os.environ["GOOGLE_TOKEN_PATH"] == str(t_path)


def test_bootstrap_missing_files(secret_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GOOGLE_CREDENTIALS_B64", raising=False)
    monkeypatch.delenv("GOOGLE_TOKEN_B64", raising=False)
    monkeypatch.delenv("GOOGLE_CREDENTIALS_JSON", raising=False)
    monkeypatch.delenv("GOOGLE_TOKEN_JSON", raising=False)
    monkeypatch.setenv("GOOGLE_CREDENTIALS_PATH", str(secret_dir / "missing-creds.json"))
    monkeypatch.setenv("GOOGLE_TOKEN_PATH", str(secret_dir / "missing-token.json"))

    with pytest.raises(RuntimeError, match="credentials missing"):
        bootstrap_secrets(default_dir=str(secret_dir))


def test_bootstrap_accepts_raw_json(secret_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    creds = '{"installed":{"client_id":"x"}}'
    token = '{"token":"t","refresh_token":"r"}'
    monkeypatch.delenv("GOOGLE_CREDENTIALS_B64", raising=False)
    monkeypatch.delenv("GOOGLE_TOKEN_B64", raising=False)
    monkeypatch.setenv("GOOGLE_CREDENTIALS_JSON", creds)
    monkeypatch.setenv("GOOGLE_TOKEN_JSON", token)
    monkeypatch.setenv("GOOGLE_CREDENTIALS_PATH", str(secret_dir / "credentials.json"))
    monkeypatch.setenv("GOOGLE_TOKEN_PATH", str(secret_dir / "token.json"))

    c_path, t_path = bootstrap_secrets(default_dir=str(secret_dir))
    assert c_path.read_text(encoding="utf-8") == creds
    assert t_path.read_text(encoding="utf-8") == token
