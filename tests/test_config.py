"""Tests for runtime configuration loading and validation."""

from pathlib import Path

import pytest

from google_forms_mcp.config import DEFAULT_SCOPES, load_settings
from google_forms_mcp.exceptions import ConfigurationError


def test_load_settings_defaults(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "GOOGLE_MCP_CREDENTIALS_PATH",
        "GOOGLE_MCP_TOKEN_PATH",
        "GOOGLE_MCP_SCOPES",
        "GOOGLE_MCP_OAUTH_PORT",
        "GOOGLE_MCP_LOG_LEVEL",
    ):
        monkeypatch.delenv(var, raising=False)

    settings = load_settings(base_dir=tmp_path)
    assert settings.credentials_path == (tmp_path / "secrets/credentials.json").resolve()
    assert settings.token_path == (tmp_path / "secrets/token.json").resolve()
    assert settings.scopes == DEFAULT_SCOPES
    assert settings.oauth_port == 0
    assert settings.log_level == "INFO"


def test_load_settings_from_env_and_dotenv(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for var in (
        "GOOGLE_MCP_CREDENTIALS_PATH",
        "GOOGLE_MCP_TOKEN_PATH",
        "GOOGLE_MCP_SCOPES",
        "GOOGLE_MCP_OAUTH_PORT",
        "GOOGLE_MCP_LOG_LEVEL",
    ):
        monkeypatch.delenv(var, raising=False)

    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "GOOGLE_MCP_CREDENTIALS_PATH=custom/creds.json",
                "GOOGLE_MCP_TOKEN_PATH=custom/tok.json",
                "GOOGLE_MCP_SCOPES=https://www.googleapis.com/auth/forms.body, https://www.googleapis.com/auth/drive.file",
                "GOOGLE_MCP_OAUTH_PORT=8085",
                "GOOGLE_MCP_LOG_LEVEL=debug",
            ]
        ),
        encoding="utf-8",
    )

    settings = load_settings(env_file=env_file, base_dir=tmp_path)
    assert settings.credentials_path == (tmp_path / "custom/creds.json").resolve()
    assert settings.token_path == (tmp_path / "custom/tok.json").resolve()
    assert settings.scopes == (
        "https://www.googleapis.com/auth/forms.body",
        "https://www.googleapis.com/auth/drive.file",
    )
    assert settings.oauth_port == 8085
    assert settings.log_level == "DEBUG"


def test_load_settings_invalid_port(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_MCP_OAUTH_PORT", "not-a-port")
    with pytest.raises(ConfigurationError, match="GOOGLE_MCP_OAUTH_PORT"):
        load_settings(base_dir=tmp_path)


def test_load_settings_empty_scopes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_MCP_SCOPES", " , ")
    with pytest.raises(ConfigurationError, match="GOOGLE_MCP_SCOPES"):
        load_settings(base_dir=tmp_path)


def test_load_settings_invalid_log_level(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GOOGLE_MCP_LOG_LEVEL", "VERBOSE")
    with pytest.raises(ConfigurationError, match="GOOGLE_MCP_LOG_LEVEL"):
        load_settings(base_dir=tmp_path)
