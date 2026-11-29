"""Fixtures for the Flagsmith-account authentication suite (tests/auth/).

Unit tests use `fake_fs` (see authfakes.py); live tests (test_auth_live_*.py) provision
real throwaway users on the local Flagsmith instead.
"""
from __future__ import annotations

import pytest

from flagpromote.config import Settings

from authfakes import API, SRC_ID, SRC_KEY, TGT_ID, TGT_KEY, fake_flagsmith


@pytest.fixture
def fake_fs():
    with fake_flagsmith() as fs:
        yield fs


@pytest.fixture
def creds_file(tmp_path, monkeypatch):
    """Isolate token storage: a per-test credentials file and no FP_USER_TOKEN."""
    path = tmp_path / "cfg" / "flagpromote" / "credentials.json"
    monkeypatch.setenv("FP_CREDENTIALS_FILE", str(path))
    monkeypatch.delenv("FP_USER_TOKEN", raising=False)
    return path


@pytest.fixture
def fake_env(tmp_path, monkeypatch, fake_fs, creds_file):
    """Point the real CLI/MCP entry points (Settings.from_env + open_runtime) at the fake
    Flagsmith with a per-test store; no FP_USER_TOKEN, no stored login."""
    for k, v in {"FLAGSMITH_API_URL": API, "FLAGSMITH_API_TOKEN": "", "FLAGSMITH_PROJECT_ID": "1",
                 "SOURCE_ENV_KEY": SRC_KEY, "SOURCE_ENV_ID": str(SRC_ID),
                 "TARGET_ENV_KEY": TGT_KEY, "TARGET_ENV_ID": str(TGT_ID),
                 "FLAGPROMOTE_DB_PATH": str(tmp_path / "cli.db")}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("FP_APPLY_REQUIRES_APPROVER", raising=False)
    return fake_fs


@pytest.fixture
def unit_settings(tmp_path) -> Settings:
    return Settings.from_env({
        "FLAGSMITH_API_URL": API,
        "FLAGSMITH_API_TOKEN": "",
        "FLAGSMITH_PROJECT_ID": "1",
        "SOURCE_ENV_KEY": SRC_KEY, "SOURCE_ENV_ID": str(SRC_ID),
        "TARGET_ENV_KEY": TGT_KEY, "TARGET_ENV_ID": str(TGT_ID),
        "FLAGPROMOTE_DB_PATH": str(tmp_path / "unit.db"),
    })
