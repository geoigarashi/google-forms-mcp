"""CLI and stdio entrypoint for the Google Forms MCP server."""

import argparse
import logging
import sys

from google_forms_mcp.auth import GoogleAuthManager
from google_forms_mcp.config import Settings, load_settings
from google_forms_mcp.exceptions import GoogleFormsMCPError
from google_forms_mcp.server import create_server


def _configure_stderr_logging(level_name: str) -> None:
    """Direct all logging strictly to ``sys.stderr`` to preserve MCP stdio framing."""
    level = getattr(logging, level_name, logging.INFO)
    logging.basicConfig(
        level=level,
        stream=sys.stderr,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        force=True,
    )


def _run_check_config(settings: Settings) -> int:
    """Print configuration readiness diagnostics to ``stderr`` and return exit code."""
    creds_exists = settings.credentials_path.is_file()
    token_exists = settings.token_path.is_file()
    print(f"credentials_path: {settings.credentials_path} (exists={creds_exists})", file=sys.stderr)
    print(f"token_path: {settings.token_path} (exists={token_exists})", file=sys.stderr)
    print(f"scopes: {', '.join(settings.scopes)}", file=sys.stderr)
    print(f"oauth_port: {settings.oauth_port}", file=sys.stderr)
    print(f"log_level: {settings.log_level}", file=sys.stderr)
    if not creds_exists:
        print(
            "Warning: OAuth client secrets file is missing. Download Desktop App OAuth "
            "credentials from Google Cloud Console and save to credentials_path.",
            file=sys.stderr,
        )
    if not token_exists:
        print(
            "Note: OAuth user token does not exist yet. Run with --auth to authorize.",
            file=sys.stderr,
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    """Parse CLI arguments and run auth, diagnostics, or the stdio MCP server.

    Args:
        argv: Optional argument list (defaults to ``sys.argv[1:]``).

    Returns:
        Process exit status code (0 on success, non-zero on configuration/auth error).
    """
    parser = argparse.ArgumentParser(
        prog="google-forms-mcp",
        description="Google Forms API v1 & Drive v3 MCP Server.",
    )
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--auth",
        action="store_true",
        help="Run interactive browser OAuth 2.0 flow and save token.json.",
    )
    mode_group.add_argument(
        "--check-config",
        action="store_true",
        help="Validate configuration and report credential/token file readiness.",
    )
    args = parser.parse_args(argv)

    try:
        settings = load_settings()
    except GoogleFormsMCPError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    _configure_stderr_logging(settings.log_level)

    if args.check_config:
        return _run_check_config(settings)

    if args.auth:
        try:
            token_path = GoogleAuthManager(settings).authorize_interactive()
        except GoogleFormsMCPError as exc:
            print(f"Authentication failed: {exc}", file=sys.stderr)
            return 1
        print(f"OAuth token saved successfully to: {token_path}", file=sys.stderr)
        return 0

    server = create_server(settings=settings)
    server.run(transport="stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
