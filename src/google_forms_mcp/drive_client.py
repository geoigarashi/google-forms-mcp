"""Google Drive API v3 client for discovering, organizing, and sharing Google Forms."""

from collections.abc import Callable
from typing import Any

from googleapiclient.errors import HttpError

from google_forms_mcp.exceptions import DriveAPIError, FormValidationError
from google_forms_mcp.forms_client import extract_http_error
from google_forms_mcp.schemas import ShareRole, ShareType

GOOGLE_FORM_MIME_TYPE = "application/vnd.google-apps.form"
_DEFAULT_LIST_FIELDS = (
    "nextPageToken, files(id, name, mimeType, createdTime, modifiedTime, "
    "webViewLink, parents, trashed)"
)


def _require_non_empty(value: str, field_name: str) -> str:
    """Validate that an identifier string is non-empty after stripping."""
    cleaned = value.strip()
    if not cleaned:
        raise FormValidationError(f"'{field_name}' must be a non-empty string.")
    return cleaned


def _escape_drive_query(text: str) -> str:
    """Escape backslashes and single quotes for Google Drive ``q`` string literals."""
    return text.replace("\\", "\\\\").replace("'", "\\'")


class GoogleDriveFormsClient:
    """Complementary Google Drive v3 operations scoped to Google Forms files."""

    def __init__(self, service_factory: Callable[[], Any]) -> None:
        """Initialize the Drive client with a lazy discovery-service factory.

        Args:
            service_factory: Zero-argument callable returning an authenticated
                Google Drive v3 discovery resource.
        """
        self._service_factory = service_factory
        self._service: Any | None = None

    def _get_service(self) -> Any:
        """Lazily construct and cache the Drive v3 service resource."""
        if self._service is None:
            self._service = self._service_factory()
        return self._service

    def _execute(self, request: Any, operation: str) -> dict[str, Any]:
        """Execute a Drive API request and wrap ``HttpError`` into ``DriveAPIError``."""
        try:
            result = request.execute()
        except HttpError as exc:
            status_code, reason, details = extract_http_error(exc)
            raise DriveAPIError(
                f"Google Drive API error during {operation} (status={status_code}): "
                f"{details or reason or str(exc)}",
                status_code=status_code,
                reason=reason,
                details=details,
            ) from exc
        return result if isinstance(result, dict) else {}

    def list_forms(
        self,
        *,
        query: str | None = None,
        page_size: int = 25,
        page_token: str | None = None,
        include_trashed: bool = False,
    ) -> dict[str, Any]:
        """Search Google Forms files accessible in Google Drive."""
        if page_size < 1 or page_size > 100:
            raise FormValidationError("page_size must be between 1 and 100.")

        clauses = [f"mimeType = '{GOOGLE_FORM_MIME_TYPE}'"]
        if not include_trashed:
            clauses.append("trashed = false")
        if query is not None and query.strip():
            escaped = _escape_drive_query(query.strip())
            clauses.append(f"name contains '{escaped}'")

        kwargs: dict[str, Any] = {
            "q": " and ".join(clauses),
            "pageSize": page_size,
            "fields": _DEFAULT_LIST_FIELDS,
            "orderBy": "modifiedTime desc",
        }
        if page_token is not None and page_token.strip():
            kwargs["pageToken"] = page_token.strip()

        service = self._get_service()
        return self._execute(service.files().list(**kwargs), "drive.files.list")

    def copy_form(
        self,
        form_id: str,
        *,
        new_name: str,
        folder_id: str | None = None,
    ) -> dict[str, Any]:
        """Duplicate an existing Google Form (useful for form templates)."""
        clean_id = _require_non_empty(form_id, "form_id")
        clean_name = _require_non_empty(new_name, "new_name")

        body: dict[str, Any] = {"name": clean_name}
        if folder_id is not None and folder_id.strip():
            body["parents"] = [folder_id.strip()]

        service = self._get_service()
        return self._execute(
            service.files().copy(
                fileId=clean_id,
                body=body,
                fields="id, name, mimeType, parents, webViewLink",
            ),
            "drive.files.copy",
        )

    def rename_form_document(self, form_id: str, *, document_title: str) -> dict[str, Any]:
        """Update the Google Drive filename (``documentTitle``) of a form."""
        clean_id = _require_non_empty(form_id, "form_id")
        clean_title = _require_non_empty(document_title, "document_title")

        service = self._get_service()
        return self._execute(
            service.files().update(
                fileId=clean_id,
                body={"name": clean_title},
                fields="id, name, webViewLink",
            ),
            "drive.files.update(rename)",
        )

    def move_form_to_folder(self, form_id: str, *, folder_id: str) -> dict[str, Any]:
        """Move a form into a destination Google Drive folder."""
        clean_id = _require_non_empty(form_id, "form_id")
        clean_folder_id = _require_non_empty(folder_id, "folder_id")

        service = self._get_service()
        current = self._execute(
            service.files().get(fileId=clean_id, fields="id, parents"),
            "drive.files.get(parents)",
        )
        previous_parents = ",".join(current.get("parents", []))

        kwargs: dict[str, Any] = {
            "fileId": clean_id,
            "addParents": clean_folder_id,
            "fields": "id, name, parents, webViewLink",
        }
        if previous_parents:
            kwargs["removeParents"] = previous_parents

        return self._execute(
            service.files().update(**kwargs),
            "drive.files.update(move)",
        )

    def share_form(
        self,
        form_id: str,
        *,
        role: ShareRole,
        share_type: ShareType,
        email_address: str | None = None,
        domain: str | None = None,
        send_notification_email: bool = False,
    ) -> dict[str, Any]:
        """Grant sharing permissions on a Google Form file in Drive."""
        clean_id = _require_non_empty(form_id, "form_id")
        permission_body: dict[str, Any] = {"type": share_type, "role": role}

        if share_type in ("user", "group"):
            if email_address is None or not email_address.strip():
                raise FormValidationError(
                    f"'email_address' is required when share_type={share_type!r}."
                )
            permission_body["emailAddress"] = email_address.strip()
        elif share_type == "domain":
            if domain is None or not domain.strip():
                raise FormValidationError("'domain' is required when share_type='domain'.")
            permission_body["domain"] = domain.strip()

        kwargs: dict[str, Any] = {
            "fileId": clean_id,
            "body": permission_body,
            "fields": "id, type, role, emailAddress, domain",
        }
        if share_type in ("user", "group"):
            kwargs["sendNotificationEmail"] = send_notification_email

        service = self._get_service()
        return self._execute(
            service.permissions().create(**kwargs),
            "drive.permissions.create",
        )

    def delete_form(self, form_id: str, *, permanent: bool = False) -> dict[str, Any]:
        """Move a form to Google Drive trash or permanently delete it."""
        clean_id = _require_non_empty(form_id, "form_id")
        service = self._get_service()

        if permanent:
            self._execute(service.files().delete(fileId=clean_id), "drive.files.delete")
            return {"formId": clean_id, "trashed": True, "permanentlyDeleted": True}

        updated = self._execute(
            service.files().update(
                fileId=clean_id,
                body={"trashed": True},
                fields="id, name, trashed",
            ),
            "drive.files.update(trash)",
        )
        return {**updated, "permanentlyDeleted": False}
