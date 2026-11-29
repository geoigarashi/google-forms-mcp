"""Tests for ``GoogleDriveFormsClient`` operations and validation."""

import pytest

from google_forms_mcp.drive_client import GoogleDriveFormsClient
from google_forms_mcp.exceptions import DriveAPIError, FormValidationError
from tests.conftest import FakeDriveService, make_http_error


def test_list_forms_escapes_query_quotes(
    drive_client: GoogleDriveFormsClient,
    fake_drive_service: FakeDriveService,
) -> None:
    result = drive_client.list_forms(query="Client's Form", page_size=10)
    assert len(result["files"]) == 1
    _, kwargs = fake_drive_service.calls[-1]
    assert "name contains 'Client\\'s Form'" in kwargs["q"]
    assert "trashed = false" in kwargs["q"]


def test_copy_rename_move_share_and_delete_form(
    drive_client: GoogleDriveFormsClient,
    fake_drive_service: FakeDriveService,
) -> None:
    copied = drive_client.copy_form("form-123", new_name="Cloned Form", folder_id="folder-9")
    assert copied["id"] == "copy-form-123"
    assert copied["parents"] == ["folder-9"]

    renamed = drive_client.rename_form_document("form-123", document_title="Renamed Doc")
    assert renamed["name"] == "Renamed Doc"

    moved = drive_client.move_form_to_folder("form-123", folder_id="folder-target")
    assert moved["parents"] == ["folder-target"]
    _, move_kwargs = fake_drive_service.calls[-1]
    assert move_kwargs["removeParents"] == "root-folder"

    perm = drive_client.share_form(
        "form-123",
        role="writer",
        share_type="user",
        email_address="editor@example.com",
    )
    assert perm["emailAddress"] == "editor@example.com"

    trashed = drive_client.delete_form("form-123", permanent=False)
    assert trashed["trashed"] is True
    assert trashed["permanentlyDeleted"] is False

    deleted = drive_client.delete_form("copy-form-123", permanent=True)
    assert deleted["permanentlyDeleted"] is True


def test_drive_validation_and_http_error(
    drive_client: GoogleDriveFormsClient,
    fake_drive_service: FakeDriveService,
) -> None:
    with pytest.raises(FormValidationError, match="email_address"):
        drive_client.share_form("form-123", role="reader", share_type="user")

    with pytest.raises(FormValidationError, match="domain"):
        drive_client.share_form("form-123", role="reader", share_type="domain")

    fake_drive_service.next_error = make_http_error(403, "Insufficient permissions", "FORBIDDEN")
    with pytest.raises(DriveAPIError) as exc_info:
        drive_client.list_forms()
    assert exc_info.value.status_code == 403
