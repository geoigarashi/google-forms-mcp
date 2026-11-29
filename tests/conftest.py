"""Shared test doubles and fixtures for Google Forms and Drive clients."""

import json
from typing import Any
from unittest.mock import MagicMock

import pytest
from googleapiclient.errors import HttpError

from google_forms_mcp.drive_client import GoogleDriveFormsClient
from google_forms_mcp.forms_client import GoogleFormsClient


class FakeHttpRequest:
    """Minimal stand-in for googleapiclient ``HttpRequest``."""

    def __init__(self, response: Any = None, error: Exception | None = None) -> None:
        self._response = response
        self._error = error

    def execute(self) -> Any:
        if self._error is not None:
            raise self._error
        if callable(self._response):
            return self._response()
        return self._response


def make_http_error(status: int, message: str, reason: str = "BAD_REQUEST") -> HttpError:
    """Construct a realistic ``googleapiclient.errors.HttpError`` instance."""
    resp = MagicMock()
    resp.status = status
    resp.reason = reason
    payload = json.dumps({"error": {"code": status, "message": message, "status": reason}})
    return HttpError(resp=resp, content=payload.encode("utf-8"))


class FakeFormsResponsesResource:
    """In-memory mock for ``service.forms().responses()``."""

    def __init__(self, parent: "FakeFormsService") -> None:
        self._parent = parent

    def list(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("responses.list", kwargs))
        if self._parent.next_error is not None:
            err = self._parent.next_error
            self._parent.next_error = None
            return FakeHttpRequest(error=err)
        if self._parent.response_pages:
            token = kwargs.get("pageToken")
            page = self._parent.response_pages.get(token, {"responses": []})
            return FakeHttpRequest(page)
        return FakeHttpRequest({"responses": list(self._parent.responses.values())})

    def get(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("responses.get", kwargs))
        if self._parent.next_error is not None:
            err = self._parent.next_error
            self._parent.next_error = None
            return FakeHttpRequest(error=err)
        resp_id = kwargs["responseId"]
        return FakeHttpRequest(self._parent.responses[resp_id])


class FakeFormsWatchesResource:
    """In-memory mock for ``service.forms().watches()``."""

    def __init__(self, parent: "FakeFormsService") -> None:
        self._parent = parent

    def create(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("watches.create", kwargs))
        body = kwargs["body"]
        watch_id = body.get("watchId", "auto-watch-id")
        watch_obj = {
            "id": watch_id,
            "target": body["watch"]["target"],
            "eventType": body["watch"]["eventType"],
            "state": "ACTIVE",
        }
        self._parent.watches[watch_id] = watch_obj
        return FakeHttpRequest(watch_obj)

    def list(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("watches.list", kwargs))
        return FakeHttpRequest({"watches": list(self._parent.watches.values())})

    def renew(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("watches.renew", kwargs))
        watch_id = kwargs["watchId"]
        watch_obj = {**self._parent.watches[watch_id], "expireTime": "2026-12-06T10:00:00Z"}
        self._parent.watches[watch_id] = watch_obj
        return FakeHttpRequest(watch_obj)

    def delete(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("watches.delete", kwargs))
        self._parent.watches.pop(kwargs["watchId"], None)
        return FakeHttpRequest({})


class FakeFormsResource:
    """In-memory mock for ``service.forms()``."""

    def __init__(self, parent: "FakeFormsService") -> None:
        self._parent = parent
        self._responses = FakeFormsResponsesResource(parent)
        self._watches = FakeFormsWatchesResource(parent)

    def responses(self) -> FakeFormsResponsesResource:
        return self._responses

    def watches(self) -> FakeFormsWatchesResource:
        return self._watches

    def create(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("forms.create", kwargs))
        if self._parent.next_error is not None:
            err = self._parent.next_error
            self._parent.next_error = None
            return FakeHttpRequest(error=err)

        body = kwargs["body"]
        form_id = "form-123"
        form_obj: dict[str, Any] = {
            "formId": form_id,
            "info": dict(body["info"]),
            "responderUri": f"https://docs.google.com/forms/d/e/{form_id}/viewform",
            "revisionId": "rev-1",
            "items": [],
        }
        if kwargs.get("unpublished"):
            form_obj["publishSettings"] = {
                "publishState": {"isPublished": False, "isAcceptingResponses": False}
            }
        self._parent.forms_store[form_id] = form_obj
        return FakeHttpRequest(form_obj)

    def get(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("forms.get", kwargs))
        if self._parent.next_error is not None:
            err = self._parent.next_error
            self._parent.next_error = None
            return FakeHttpRequest(error=err)
        form_id = kwargs["formId"]
        return FakeHttpRequest(self._parent.forms_store[form_id])

    def batchUpdate(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("forms.batchUpdate", kwargs))
        if self._parent.next_error is not None:
            err = self._parent.next_error
            self._parent.next_error = None
            return FakeHttpRequest(error=err)

        form_id = kwargs["formId"]
        body = kwargs["body"]
        form_obj = self._parent.forms_store[form_id]
        items = list(form_obj.get("items", []))
        replies: list[dict[str, Any]] = []

        for req in body["requests"]:
            if "updateFormInfo" in req:
                form_obj["info"].update(req["updateFormInfo"]["info"])
                replies.append({})
            elif "updateSettings" in req:
                form_obj.setdefault("settings", {}).update(req["updateSettings"]["settings"])
                replies.append({})
            elif "createItem" in req:
                spec = req["createItem"]
                idx = spec["location"]["index"]
                item_copy = dict(spec["item"])
                item_copy.setdefault("itemId", f"item-{len(items) + 1}")
                items.insert(idx, item_copy)
                replies.append({"createItem": {"itemId": item_copy["itemId"]}})
            elif "updateItem" in req:
                spec = req["updateItem"]
                idx = spec["location"]["index"]
                items[idx] = {**items[idx], **spec["item"]}
                replies.append({})
            elif "moveItem" in req:
                spec = req["moveItem"]
                orig_idx = spec["originalLocation"]["index"]
                new_idx = spec["newLocation"]["index"]
                moved = items.pop(orig_idx)
                items.insert(new_idx, moved)
                replies.append({})
            elif "deleteItem" in req:
                idx = req["deleteItem"]["location"]["index"]
                items.pop(idx)
                replies.append({})

        form_obj["items"] = items
        form_obj["revisionId"] = f"rev-{len(self._parent.calls)}"
        result: dict[str, Any] = {"replies": replies}
        if body.get("includeFormInResponse"):
            result["form"] = form_obj
        return FakeHttpRequest(result)

    def setPublishSettings(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("forms.setPublishSettings", kwargs))
        form_id = kwargs["formId"]
        publish_settings = kwargs["body"]["publishSettings"]
        self._parent.forms_store[form_id]["publishSettings"] = publish_settings
        return FakeHttpRequest({"formId": form_id, "publishSettings": publish_settings})


class FakeFormsService:
    """Root fake Google Forms discovery service."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.forms_store: dict[str, dict[str, Any]] = {}
        self.responses: dict[str, dict[str, Any]] = {}
        self.response_pages: dict[str | None, dict[str, Any]] = {}
        self.watches: dict[str, dict[str, Any]] = {}
        self.next_error: Exception | None = None
        self._resource = FakeFormsResource(self)

    def forms(self) -> FakeFormsResource:
        return self._resource


class FakeDriveFilesResource:
    """In-memory mock for ``service.files()``."""

    def __init__(self, parent: "FakeDriveService") -> None:
        self._parent = parent

    def list(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("files.list", kwargs))
        if self._parent.next_error is not None:
            err = self._parent.next_error
            self._parent.next_error = None
            return FakeHttpRequest(error=err)
        return FakeHttpRequest({"files": list(self._parent.files_store.values())})

    def get(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("files.get", kwargs))
        return FakeHttpRequest(self._parent.files_store[kwargs["fileId"]])

    def copy(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("files.copy", kwargs))
        new_id = f"copy-{kwargs['fileId']}"
        copied = {
            "id": new_id,
            "name": kwargs["body"]["name"],
            "mimeType": "application/vnd.google-apps.form",
            "parents": kwargs["body"].get("parents", []),
        }
        self._parent.files_store[new_id] = copied
        return FakeHttpRequest(copied)

    def update(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("files.update", kwargs))
        file_id = kwargs["fileId"]
        record = dict(self._parent.files_store[file_id])
        body = kwargs.get("body") or {}
        record.update(body)
        if "addParents" in kwargs:
            record["parents"] = [kwargs["addParents"]]
        self._parent.files_store[file_id] = record
        return FakeHttpRequest(record)

    def delete(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("files.delete", kwargs))
        self._parent.files_store.pop(kwargs["fileId"], None)
        return FakeHttpRequest({})


class FakeDrivePermissionsResource:
    """In-memory mock for ``service.permissions()``."""

    def __init__(self, parent: "FakeDriveService") -> None:
        self._parent = parent

    def create(self, **kwargs: Any) -> FakeHttpRequest:
        self._parent.calls.append(("permissions.create", kwargs))
        perm = {"id": "perm-1", **kwargs["body"]}
        return FakeHttpRequest(perm)


class FakeDriveService:
    """Root fake Google Drive discovery service."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.files_store: dict[str, dict[str, Any]] = {
            "form-123": {
                "id": "form-123",
                "name": "Sample Form",
                "mimeType": "application/vnd.google-apps.form",
                "parents": ["root-folder"],
                "trashed": False,
            }
        }
        self.next_error: Exception | None = None
        self._files = FakeDriveFilesResource(self)
        self._permissions = FakeDrivePermissionsResource(self)

    def files(self) -> FakeDriveFilesResource:
        return self._files

    def permissions(self) -> FakeDrivePermissionsResource:
        return self._permissions


@pytest.fixture
def fake_forms_service() -> FakeFormsService:
    """Return a fresh ``FakeFormsService`` populated with a sample form and responses."""
    svc = FakeFormsService()
    svc.forms_store["form-123"] = {
        "formId": "form-123",
        "info": {"title": "Customer Survey", "documentTitle": "Customer Survey"},
        "responderUri": "https://docs.google.com/forms/d/e/form-123/viewform",
        "revisionId": "rev-1",
        "items": [
            {
                "itemId": "item-1",
                "title": "Your Name",
                "questionItem": {
                    "question": {
                        "questionId": "q-name",
                        "required": True,
                        "textQuestion": {"paragraph": False},
                    }
                },
            },
            {
                "itemId": "item-2",
                "title": "Satisfaction",
                "questionItem": {
                    "question": {
                        "questionId": "q-sat",
                        "required": True,
                        "choiceQuestion": {
                            "type": "RADIO",
                            "options": [{"value": "Good"}, {"value": "Great"}],
                        },
                    }
                },
            },
        ],
    }
    svc.responses["resp-1"] = {
        "responseId": "resp-1",
        "createTime": "2026-11-28T10:00:00Z",
        "lastSubmittedTime": "2026-11-28T10:01:00Z",
        "totalScore": 10.0,
        "answers": {
            "q-name": {"questionId": "q-name", "textAnswers": {"answers": [{"value": "Alice"}]}},
            "q-sat": {"questionId": "q-sat", "textAnswers": {"answers": [{"value": "Great"}]}},
        },
    }
    svc.responses["resp-2"] = {
        "responseId": "resp-2",
        "createTime": "2026-11-28T11:00:00Z",
        "lastSubmittedTime": "2026-11-28T11:02:00Z",
        "totalScore": 8.0,
        "answers": {
            "q-name": {"questionId": "q-name", "textAnswers": {"answers": [{"value": "Bob"}]}},
            "q-sat": {"questionId": "q-sat", "textAnswers": {"answers": [{"value": "Good"}]}},
        },
    }
    return svc


@pytest.fixture
def forms_client(fake_forms_service: FakeFormsService) -> GoogleFormsClient:
    """Return a ``GoogleFormsClient`` wired to ``fake_forms_service``."""
    return GoogleFormsClient(lambda: fake_forms_service)


@pytest.fixture
def fake_drive_service() -> FakeDriveService:
    """Return a fresh ``FakeDriveService``."""
    return FakeDriveService()


@pytest.fixture
def drive_client(fake_drive_service: FakeDriveService) -> GoogleDriveFormsClient:
    """Return a ``GoogleDriveFormsClient`` wired to ``fake_drive_service``."""
    return GoogleDriveFormsClient(lambda: fake_drive_service)
