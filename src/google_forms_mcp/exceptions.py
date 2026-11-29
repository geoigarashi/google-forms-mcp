"""Custom exception hierarchy for the Google Forms MCP server."""


class GoogleFormsMCPError(Exception):
    """Base exception for all Google Forms MCP errors."""


class ConfigurationError(GoogleFormsMCPError):
    """Raised when configuration values or environment variables are invalid."""


class AuthenticationError(GoogleFormsMCPError):
    """Raised when OAuth 2.0 credentials are missing, expired, or invalid."""


class FormValidationError(GoogleFormsMCPError):
    """Raised when form payloads or tool inputs fail domain validation."""


class _GoogleAPIError(GoogleFormsMCPError):
    """Base exception for Google REST API failures."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        reason: str = "",
        details: str = "",
    ) -> None:
        """Initialize a structured Google API error.

        Args:
            message: Human-readable error summary.
            status_code: Optional HTTP status code returned by the API.
            reason: Short API reason or error status string.
            details: Detailed error body or description.
        """
        super().__init__(message)
        self.status_code = status_code
        self.reason = reason
        self.details = details


class FormsAPIError(_GoogleAPIError):
    """Raised when the Google Forms API v1 returns an error."""


class DriveAPIError(_GoogleAPIError):
    """Raised when the Google Drive API v3 returns an error."""
