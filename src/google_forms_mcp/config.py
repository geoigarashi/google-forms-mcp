"""Runtime configuration loader for the Google Forms MCP server."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from google_forms_mcp.exceptions import ConfigurationError

DEFAULT_SCOPES: tuple[str, ...] = (
    "https://www.googleapis.com/auth/forms.body",
    "https://www.googleapis.com/auth/forms.responses.readonly",
    "https://www.googleapis.com/auth/drive.file",
)

VALID_LOG_LEVELS: frozenset[str] = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})

DEFAULT_CREDENTIALS_PATH = Path("secrets/credentials.json")
DEFAULT_TOKEN_PATH = Path("secrets/token.json")


@dataclass(frozen=True, slots=True)
class Settings:
    """Immutable configuration settings for the Google Forms MCP server.

    Attributes:
        credentials_path: Path to the OAuth 2.0 client secrets JSON file.
        token_path: Path to the stored OAuth 2.0 user token JSON file.
        scopes: OAuth 2.0 scopes requested during authorization.
        oauth_port: Local TCP port for the interactive OAuth callback server (0 = ephemeral).
        log_level: Standard Python logging level name.
    """

    credentials_path: Path
    token_path: Path
    scopes: tuple[str, ...]
    oauth_port: int
    log_level: str


def _resolve_path(raw_value: str | None, default: Path, base_dir: Path) -> Path:
    """Resolve a configured path relative to ``base_dir`` when not absolute.

    Args:
        raw_value: Raw string from environment or ``None`` to use ``default``.
        default: Fallback relative path.
        base_dir: Base directory used to anchor relative paths.

    Returns:
        Resolved ``Path`` object.
    """
    candidate = Path(raw_value.strip()) if raw_value and raw_value.strip() else default
    if candidate.is_absolute():
        return candidate
    return (base_dir / candidate).resolve()


def _parse_scopes(raw_scopes: str | None) -> tuple[str, ...]:
    """Parse a comma-separated OAuth scope string.

    Args:
        raw_scopes: Comma-separated scope URIs or ``None``.

    Returns:
        Non-empty tuple of OAuth scope URIs.

    Raises:
        ConfigurationError: If an explicit value contains no valid scopes.
    """
    if raw_scopes is None:
        return DEFAULT_SCOPES
    scopes = tuple(part.strip() for part in raw_scopes.split(",") if part.strip())
    if not scopes:
        raise ConfigurationError("GOOGLE_MCP_SCOPES must contain at least one valid OAuth scope.")
    return scopes


def _parse_port(raw_port: str | None) -> int:
    """Parse and validate the local OAuth callback port.

    Args:
        raw_port: String representation of the TCP port or ``None``.

    Returns:
        Validated port integer (0 for automatic ephemeral port, or 1..65535).

    Raises:
        ConfigurationError: If the port is not an integer in 0..65535.
    """
    if raw_port is None or not raw_port.strip():
        return 0
    try:
        port = int(raw_port.strip())
    except ValueError as exc:
        raise ConfigurationError(f"Invalid GOOGLE_MCP_OAUTH_PORT value: {raw_port!r}") from exc
    if port < 0 or port > 65535:
        raise ConfigurationError(f"GOOGLE_MCP_OAUTH_PORT must be between 0 and 65535, got {port}.")
    return port


def load_settings(env_file: Path | None = None, base_dir: Path | None = None) -> Settings:
    """Load configuration from ``.env`` and environment variables.

    Args:
        env_file: Optional explicit path to a ``.env`` file. When ``None``, looks for
            ``.env`` inside ``base_dir`` (or current working directory).
        base_dir: Optional base directory used to resolve relative paths. Defaults to
            the current working directory.

    Returns:
        Validated ``Settings`` instance.

    Raises:
        ConfigurationError: If any configuration setting is invalid.
    """
    anchor = (base_dir or Path.cwd()).resolve()
    dotenv_target = env_file if env_file is not None else anchor / ".env"
    if dotenv_target.is_file():
        load_dotenv(dotenv_target, override=False)

    credentials_path = _resolve_path(
        os.environ.get("GOOGLE_MCP_CREDENTIALS_PATH"),
        DEFAULT_CREDENTIALS_PATH,
        anchor,
    )
    token_path = _resolve_path(
        os.environ.get("GOOGLE_MCP_TOKEN_PATH"),
        DEFAULT_TOKEN_PATH,
        anchor,
    )
    scopes = _parse_scopes(os.environ.get("GOOGLE_MCP_SCOPES"))
    oauth_port = _parse_port(os.environ.get("GOOGLE_MCP_OAUTH_PORT"))

    raw_log_level = (os.environ.get("GOOGLE_MCP_LOG_LEVEL") or "INFO").strip().upper()
    if raw_log_level not in VALID_LOG_LEVELS:
        raise ConfigurationError(
            f"Invalid GOOGLE_MCP_LOG_LEVEL {raw_log_level!r}. "
            f"Expected one of: {', '.join(sorted(VALID_LOG_LEVELS))}."
        )

    return Settings(
        credentials_path=credentials_path,
        token_path=token_path,
        scopes=scopes,
        oauth_port=oauth_port,
        log_level=raw_log_level,
    )
