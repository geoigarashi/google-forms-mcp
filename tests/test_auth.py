"""Tests for OAuth 2.0 credential loading and non-interactive stdio safety."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from google.auth.exceptions import RefreshError

from google_forms_mcp.auth import GoogleAuthManager
from google_forms_mcp.config import DEFAULT_SCOPES, Settings
from google_forms_mcp.exceptions import AuthenticationError


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        credentials_path=tmp_path / "secrets/credentials.json",
        token_path=tmp_path / "secrets/token.json",
        scopes=DEFAULT_SCOPES,
        oauth_port=0,
        log_level="INFO",
    )


def test_non_interactive_raises_when_token_missing(tmp_path: Path) -> None:
    manager = GoogleAuthManager(_make_settings(tmp_path))
    with pytest.raises(AuthenticationError, match="--auth"):
        manager.load_credentials(allow_interactive=False)


def test_corrupted_token_raises_authentication_error(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    settings.token_path.parent.mkdir(parents=True, exist_ok=True)
    settings.token_path.write_text("{invalid-json", encoding="utf-8")

    manager = GoogleAuthManager(settings)
    with pytest.raises(AuthenticationError, match="unreadable or corrupted"):
        manager.load_credentials(allow_interactive=False)


def test_expired_token_refreshes_and_saves_atomically(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = _make_settings(tmp_path)
    settings.token_path.parent.mkdir(parents=True, exist_ok=True)
    settings.token_path.write_text("{}", encoding="utf-8")

    fake_creds = MagicMock()
    fake_creds.valid = False
    fake_creds.expired = True
    fake_creds.refresh_token = "fake-refresh-token"
    fake_creds.to_json.return_value = '{"token":"refreshed"}'

    monkeypatch.setattr(
        "google_forms_mcp.auth.Credentials.from_authorized_user_file",
        lambda *_args, **_kwargs: fake_creds,
    )

    manager = GoogleAuthManager(settings)
    creds = manager.load_credentials(allow_interactive=False)
    assert creds is fake_creds
    fake_creds.refresh.assert_called_once()
    assert settings.token_path.read_text(encoding="utf-8") == '{"token":"refreshed"}'


def test_refresh_failure_in_non_interactive_mode_raises(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings = _make_settings(tmp_path)
    settings.token_path.parent.mkdir(parents=True, exist_ok=True)
    settings.token_path.write_text("{}", encoding="utf-8")

    fake_creds = MagicMock()
    fake_creds.valid = False
    fake_creds.expired = True
    fake_creds.refresh_token = "fake-refresh-token"
    fake_creds.refresh.side_effect = RefreshError("revoked")

    monkeypatch.setattr(
        "google_forms_mcp.auth.Credentials.from_authorized_user_file",
        lambda *_args, **_kwargs: fake_creds,
    )

    manager = GoogleAuthManager(settings)
    with pytest.raises(AuthenticationError, match="Failed to refresh"):
        manager.load_credentials(allow_interactive=False)
