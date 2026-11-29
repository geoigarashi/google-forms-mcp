"""OAuth 2.0 authentication and Google API service factory."""

import json
import logging
from pathlib import Path
from typing import Any

from google.auth.exceptions import GoogleAuthError, RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from google_forms_mcp.config import Settings
from google_forms_mcp.exceptions import AuthenticationError

logger = logging.getLogger(__name__)


class GoogleAuthManager:
    """Manages OAuth 2.0 credentials and Google REST API client creation.

    Interactive browser authorization is disabled by default so stdio MCP tool calls
    never block or pollute stdout. Run the CLI with ``--auth`` beforehand to generate
    the user token file.
    """

    def __init__(self, settings: Settings) -> None:
        """Initialize the auth manager with validated server settings.

        Args:
            settings: Server configuration containing credential and token paths.
        """
        self._settings = settings

    @property
    def settings(self) -> Settings:
        """Return the active server settings."""
        return self._settings

    def _save_token(self, credentials: Credentials) -> Path:
        """Persist OAuth 2.0 credentials atomically to ``token_path``.

        Args:
            credentials: Authorized Google OAuth 2.0 credentials.

        Returns:
            Path where the token JSON was written.

        Raises:
            AuthenticationError: If writing the token file fails.
        """
        token_path = self._settings.token_path
        try:
            token_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = token_path.with_suffix(f"{token_path.suffix}.tmp")
            tmp_path.write_text(credentials.to_json(), encoding="utf-8")
            tmp_path.replace(token_path)
        except OSError as exc:
            raise AuthenticationError(
                f"Failed to save OAuth token to '{token_path}': {exc}"
            ) from exc
        return token_path

    def _load_existing_token(self) -> Credentials | None:
        """Load stored user credentials from ``token_path`` if it exists."""
        token_path = self._settings.token_path
        if not token_path.is_file():
            return None
        try:
            return Credentials.from_authorized_user_file(
                str(token_path),
                list(self._settings.scopes),
            )
        except (OSError, ValueError, json.JSONDecodeError, GoogleAuthError) as exc:
            raise AuthenticationError(
                f"Stored OAuth token at '{token_path}' is unreadable or corrupted: {exc}. "
                "Delete it and re-run 'python -m google_forms_mcp --auth'."
            ) from exc

    def load_credentials(self, *, allow_interactive: bool = False) -> Credentials:
        """Load, refresh, or interactively acquire OAuth 2.0 credentials.

        Args:
            allow_interactive: When ``True``, launches a local browser OAuth flow if no
                valid or refreshable token exists. Must stay ``False`` during MCP
                stdio server execution.

        Returns:
            Valid Google OAuth 2.0 ``Credentials``.

        Raises:
            AuthenticationError: If credentials are missing, cannot be refreshed, or
                interactive login is disabled.
        """
        creds = self._load_existing_token()
        if creds and creds.valid:
            return creds

        if creds and creds.expired and creds.refresh_token:
            try:
                logger.info("Refreshing expired Google OAuth 2.0 access token.")
                creds.refresh(Request())
                self._save_token(creds)
                return creds
            except (RefreshError, GoogleAuthError, OSError) as exc:
                if not allow_interactive:
                    raise AuthenticationError(
                        f"Failed to refresh expired OAuth token: {exc}. "
                        "Re-authorize with 'python -m google_forms_mcp --auth'."
                    ) from exc
                logger.warning("Token refresh failed (%s); falling back to interactive auth.", exc)

        if not allow_interactive:
            raise AuthenticationError(
                f"No valid OAuth token found at '{self._settings.token_path}'. "
                "Run 'python -m google_forms_mcp --auth' in a terminal to authorize "
                "your Google account before starting the MCP server."
            )

        credentials_path = self._settings.credentials_path
        if not credentials_path.is_file():
            raise AuthenticationError(
                f"OAuth client secrets file not found at '{credentials_path}'. "
                "Download Desktop App OAuth credentials from Google Cloud Console and "
                "place them at that path."
            )

        try:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(credentials_path),
                list(self._settings.scopes),
            )
            creds = flow.run_local_server(port=self._settings.oauth_port)
        except (OSError, ValueError, GoogleAuthError) as exc:
            raise AuthenticationError(f"Interactive OAuth authorization failed: {exc}") from exc

        self._save_token(creds)
        return creds

    def authorize_interactive(self) -> Path:
        """Run the interactive OAuth 2.0 flow and persist the resulting token.

        Returns:
            Path to the saved token JSON file.

        Raises:
            AuthenticationError: If client secrets are missing or authorization fails.
        """
        self.load_credentials(allow_interactive=True)
        return self._settings.token_path

    def build_forms_service(self) -> Any:
        """Build an authenticated Google Forms API v1 discovery client.

        Returns:
            Google API client resource for ``forms`` v1.

        Raises:
            AuthenticationError: If valid OAuth credentials cannot be loaded.
        """
        creds = self.load_credentials(allow_interactive=False)
        return build("forms", "v1", credentials=creds, cache_discovery=False)

    def build_drive_service(self) -> Any:
        """Build an authenticated Google Drive API v3 discovery client.

        Returns:
            Google API client resource for ``drive`` v3.

        Raises:
            AuthenticationError: If valid OAuth credentials cannot be loaded.
        """
        creds = self.load_credentials(allow_interactive=False)
        return build("drive", "v3", credentials=creds, cache_discovery=False)
