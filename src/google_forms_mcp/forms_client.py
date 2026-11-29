"""Google Forms API v1 client covering forms, items, publish state, responses, and watches."""

import json
from collections.abc import Callable
from typing import Any

from googleapiclient.errors import HttpError

from google_forms_mcp.analytics import (
    enrich_response,
    extract_question_map,
    summarize_responses,
)
from google_forms_mcp.builders import (
    build_create_item_request,
    build_delete_item_request,
    build_move_item_request,
    build_publish_settings_body,
    build_update_form_info_request,
    build_update_item_request,
    build_update_settings_request,
    build_watch_body,
    build_write_control,
)
from google_forms_mcp.exceptions import FormsAPIError, FormValidationError
from google_forms_mcp.schemas import (
    EmailCollectionType,
    FormItemInput,
    PublishSettingsInput,
    WatchCreateInput,
    WriteControlInput,
)


def extract_http_error(exc: HttpError) -> tuple[int | None, str, str]:
    """Parse status code, reason, and detailed message from ``HttpError``."""
    status_code = getattr(exc, "status_code", None)
    if status_code is None and getattr(exc, "resp", None) is not None:
        status_code = getattr(exc.resp, "status", None)

    reason = str(getattr(exc, "reason", "") or "")
    details = ""
    raw_content = getattr(exc, "content", b"")
    if isinstance(raw_content, bytes):
        try:
            decoded = raw_content.decode("utf-8", errors="replace")
            parsed = json.loads(decoded)
            err_obj = parsed.get("error", {}) if isinstance(parsed, dict) else {}
            details = str(err_obj.get("message") or decoded)
            if not reason and isinstance(err_obj.get("status"), str):
                reason = err_obj["status"]
        except (ValueError, json.JSONDecodeError, AttributeError):
            details = raw_content.decode("utf-8", errors="replace")
    elif raw_content:
        details = str(raw_content)

    return status_code, reason, details


def _require_non_empty(value: str, field_name: str) -> str:
    """Validate that an identifier string is non-empty after stripping whitespace."""
    cleaned = value.strip()
    if not cleaned:
        raise FormValidationError(f"'{field_name}' must be a non-empty string.")
    return cleaned


def _with_edit_uri(form: dict[str, Any]) -> dict[str, Any]:
    """Attach the standard Google Forms editor URL alongside ``responderUri``."""
    form_id = form.get("formId")
    if form_id and "editUri" not in form:
        return {**form, "editUri": f"https://docs.google.com/forms/d/{form_id}/edit"}
    return form


class GoogleFormsClient:
    """High-level wrapper around the Google Forms REST API v1."""

    def __init__(self, service_factory: Callable[[], Any]) -> None:
        """Initialize the client with a lazy discovery-service factory.

        Args:
            service_factory: Zero-argument callable returning an authenticated
                Google Forms v1 discovery resource.
        """
        self._service_factory = service_factory
        self._service: Any | None = None

    def _get_service(self) -> Any:
        """Lazily construct and cache the discovery service resource."""
        if self._service is None:
            self._service = self._service_factory()
        return self._service

    def _execute(self, request: Any, operation: str) -> dict[str, Any]:
        """Execute a Google API request and translate ``HttpError`` into ``FormsAPIError``."""
        try:
            result = request.execute()
        except HttpError as exc:
            status_code, reason, details = extract_http_error(exc)
            raise FormsAPIError(
                f"Google Forms API error during {operation} (status={status_code}): "
                f"{details or reason or str(exc)}",
                status_code=status_code,
                reason=reason,
                details=details,
            ) from exc
        return result if isinstance(result, dict) else {}

    def create_form(
        self,
        *,
        title: str,
        document_title: str | None = None,
        description: str | None = None,
        unpublished: bool = False,
        is_quiz: bool | None = None,
        email_collection_type: EmailCollectionType | None = None,
        items: list[FormItemInput] | None = None,
    ) -> dict[str, Any]:
        """Create a new Google Form and optionally apply description, settings, and items.

        Because ``forms.create`` only accepts ``info.title``, ``info.documentTitle``, and
        ``unpublished``, any description, settings, or initial items are applied in a
        single atomic ``forms.batchUpdate`` call immediately after creation. Settings
        updates are ordered before item creation so quiz grading works on initial items.

        Args:
            title: Visible title displayed to respondents.
            document_title: File title displayed in Google Drive (defaults to ``title``).
            description: Optional form subtitle/instructions.
            unpublished: If ``True``, creates the form in an unpublished state.
            is_quiz: Optional flag enabling quiz grading mode.
            email_collection_type: Optional respondent email collection policy.
            items: Optional ordered list of items/questions to populate on creation.

        Returns:
            Created ``Form`` resource dictionary augmented with ``editUri``.
        """
        clean_title = _require_non_empty(title, "title")
        info: dict[str, Any] = {"title": clean_title}
        if document_title is not None and document_title.strip():
            info["documentTitle"] = document_title.strip()

        service = self._get_service()
        created = self._execute(
            service.forms().create(body={"info": info}, unpublished=unpublished),
            "forms.create",
        )
        form_id = created["formId"]

        follow_up_requests: list[dict[str, Any]] = []
        if description is not None:
            follow_up_requests.append(build_update_form_info_request(description=description))
        if is_quiz is not None or email_collection_type is not None:
            follow_up_requests.append(
                build_update_settings_request(
                    is_quiz=is_quiz,
                    email_collection_type=email_collection_type,
                )
            )
        if items:
            for index, item in enumerate(items):
                follow_up_requests.append(build_create_item_request(item, index=index))

        if follow_up_requests:
            batch_result = self.batch_update(
                form_id,
                follow_up_requests,
                include_form_in_response=True,
            )
            form_data = batch_result.get("form", created)
            return _with_edit_uri(form_data)

        return _with_edit_uri(created)

    def get_form(self, form_id: str) -> dict[str, Any]:
        """Fetch the complete schema, metadata, and items of a form.

        Args:
            form_id: Target Google Form ID.

        Returns:
            Google Forms ``Form`` dictionary augmented with ``editUri``.
        """
        clean_id = _require_non_empty(form_id, "form_id")
        service = self._get_service()
        form = self._execute(service.forms().get(formId=clean_id), "forms.get")
        return _with_edit_uri(form)

    def batch_update(
        self,
        form_id: str,
        requests: list[dict[str, Any]],
        *,
        include_form_in_response: bool = True,
        write_control: WriteControlInput | None = None,
    ) -> dict[str, Any]:
        """Execute an atomic ``forms.batchUpdate`` request.

        Args:
            form_id: Target Google Form ID.
            requests: Non-empty list of Forms API ``Request`` objects.
            include_form_in_response: Whether to return the updated ``Form`` snapshot.
            write_control: Optional optimistic revision constraint.

        Returns:
            ``BatchUpdateFormResponse`` dictionary.

        Raises:
            FormValidationError: If ``requests`` is empty.
        """
        clean_id = _require_non_empty(form_id, "form_id")
        if not requests:
            raise FormValidationError("'requests' must contain at least one update operation.")

        body: dict[str, Any] = {
            "requests": requests,
            "includeFormInResponse": include_form_in_response,
        }
        wc = build_write_control(write_control)
        if wc is not None:
            body["writeControl"] = wc

        service = self._get_service()
        result = self._execute(
            service.forms().batchUpdate(formId=clean_id, body=body),
            "forms.batchUpdate",
        )
        if "form" in result and isinstance(result["form"], dict):
            result = {**result, "form": _with_edit_uri(result["form"])}
        return result

    def update_form_info(
        self,
        form_id: str,
        *,
        title: str | None = None,
        description: str | None = None,
        write_control: WriteControlInput | None = None,
    ) -> dict[str, Any]:
        """Update the visible title and/or description of an existing form."""
        request = build_update_form_info_request(title=title, description=description)
        return self.batch_update(form_id, [request], write_control=write_control)

    def update_form_settings(
        self,
        form_id: str,
        *,
        is_quiz: bool | None = None,
        email_collection_type: EmailCollectionType | None = None,
        write_control: WriteControlInput | None = None,
    ) -> dict[str, Any]:
        """Update quiz mode and/or email collection settings of an existing form."""
        request = build_update_settings_request(
            is_quiz=is_quiz,
            email_collection_type=email_collection_type,
        )
        return self.batch_update(form_id, [request], write_control=write_control)

    def set_publish_settings(
        self,
        form_id: str,
        settings: PublishSettingsInput,
    ) -> dict[str, Any]:
        """Update whether a form is published and accepting responses."""
        clean_id = _require_non_empty(form_id, "form_id")
        body = build_publish_settings_body(settings)
        service = self._get_service()
        return self._execute(
            service.forms().setPublishSettings(formId=clean_id, body=body),
            "forms.setPublishSettings",
        )

    def add_items(
        self,
        form_id: str,
        items: list[FormItemInput],
        *,
        start_index: int | None = None,
        include_form_in_response: bool = True,
        write_control: WriteControlInput | None = None,
    ) -> dict[str, Any]:
        """Insert one or more items/questions sequentially into a form.

        Args:
            form_id: Target Google Form ID.
            items: Non-empty list of validated form items.
            start_index: Zero-based insertion index. When ``None``, appends after
                all existing items in the form.
            include_form_in_response: Whether to include the updated form in response.
            write_control: Optional optimistic revision constraint.

        Returns:
            ``BatchUpdateFormResponse`` dictionary.

        Raises:
            FormValidationError: If ``items`` is empty or ``start_index`` is negative.
        """
        if not items:
            raise FormValidationError("'items' must contain at least one item.")
        if start_index is not None and start_index < 0:
            raise FormValidationError(f"start_index must be non-negative, got {start_index}.")

        base_index = start_index
        if base_index is None:
            current_form = self.get_form(form_id)
            base_index = len(current_form.get("items", []))

        requests = [
            build_create_item_request(item, index=base_index + offset)
            for offset, item in enumerate(items)
        ]
        return self.batch_update(
            form_id,
            requests,
            include_form_in_response=include_form_in_response,
            write_control=write_control,
        )

    def update_item(
        self,
        form_id: str,
        index: int,
        item: FormItemInput,
        *,
        update_mask: str = "*",
        include_form_in_response: bool = True,
        write_control: WriteControlInput | None = None,
    ) -> dict[str, Any]:
        """Replace or partially update an item at ``index``."""
        request = build_update_item_request(item, index=index, update_mask=update_mask)
        return self.batch_update(
            form_id,
            [request],
            include_form_in_response=include_form_in_response,
            write_control=write_control,
        )

    def move_item(
        self,
        form_id: str,
        original_index: int,
        new_index: int,
        *,
        include_form_in_response: bool = True,
        write_control: WriteControlInput | None = None,
    ) -> dict[str, Any]:
        """Move an item from ``original_index`` to ``new_index``."""
        request = build_move_item_request(original_index=original_index, new_index=new_index)
        return self.batch_update(
            form_id,
            [request],
            include_form_in_response=include_form_in_response,
            write_control=write_control,
        )

    def delete_item(
        self,
        form_id: str,
        index: int,
        *,
        include_form_in_response: bool = True,
        write_control: WriteControlInput | None = None,
    ) -> dict[str, Any]:
        """Delete the item at ``index`` from a form."""
        request = build_delete_item_request(index=index)
        return self.batch_update(
            form_id,
            [request],
            include_form_in_response=include_form_in_response,
            write_control=write_control,
        )

    def list_responses(
        self,
        form_id: str,
        *,
        page_size: int | None = None,
        page_token: str | None = None,
        filter_expr: str | None = None,
        fetch_all: bool = False,
        include_question_titles: bool = False,
    ) -> dict[str, Any]:
        """List submitted responses for a form, optionally paginating and enriching titles."""
        clean_id = _require_non_empty(form_id, "form_id")
        if page_size is not None and (page_size < 1 or page_size > 5000):
            raise FormValidationError("page_size must be between 1 and 5000.")

        service = self._get_service()
        responses: list[dict[str, Any]] = []
        current_token = page_token
        next_page_token: str | None = None

        while True:
            kwargs: dict[str, Any] = {"formId": clean_id}
            if page_size is not None:
                kwargs["pageSize"] = page_size
            if current_token is not None:
                kwargs["pageToken"] = current_token
            if filter_expr is not None and filter_expr.strip():
                kwargs["filter"] = filter_expr.strip()

            page = self._execute(
                service.forms().responses().list(**kwargs),
                "forms.responses.list",
            )
            responses.extend(page.get("responses", []))
            next_page_token = page.get("nextPageToken")
            if not fetch_all or not next_page_token:
                break
            current_token = next_page_token

        if include_question_titles and responses:
            question_map = extract_question_map(self.get_form(clean_id))
            responses = [enrich_response(resp, question_map) for resp in responses]

        result: dict[str, Any] = {
            "formId": clean_id,
            "count": len(responses),
            "responses": responses,
        }
        if next_page_token and not fetch_all:
            result["nextPageToken"] = next_page_token
        return result

    def get_response(
        self,
        form_id: str,
        response_id: str,
        *,
        include_question_titles: bool = False,
    ) -> dict[str, Any]:
        """Retrieve a single submitted form response by ID."""
        clean_form_id = _require_non_empty(form_id, "form_id")
        clean_resp_id = _require_non_empty(response_id, "response_id")
        service = self._get_service()
        response = self._execute(
            service.forms().responses().get(formId=clean_form_id, responseId=clean_resp_id),
            "forms.responses.get",
        )
        if include_question_titles:
            question_map = extract_question_map(self.get_form(clean_form_id))
            return enrich_response(response, question_map)
        return response

    def summarize_form_responses(
        self,
        form_id: str,
        *,
        filter_expr: str | None = None,
    ) -> dict[str, Any]:
        """Fetch all matching responses and compute local aggregate statistics."""
        clean_id = _require_non_empty(form_id, "form_id")
        form = self.get_form(clean_id)
        listing = self.list_responses(
            clean_id,
            filter_expr=filter_expr,
            fetch_all=True,
            include_question_titles=False,
        )
        return summarize_responses(form, listing["responses"])

    def create_watch(self, form_id: str, watch: WatchCreateInput) -> dict[str, Any]:
        """Create a Cloud Pub/Sub notification watch on a form (7-day TTL)."""
        clean_id = _require_non_empty(form_id, "form_id")
        body = build_watch_body(watch)
        service = self._get_service()
        return self._execute(
            service.forms().watches().create(formId=clean_id, body=body),
            "forms.watches.create",
        )

    def list_watches(self, form_id: str) -> dict[str, Any]:
        """List active or suspended watches configured on a form."""
        clean_id = _require_non_empty(form_id, "form_id")
        service = self._get_service()
        return self._execute(
            service.forms().watches().list(formId=clean_id),
            "forms.watches.list",
        )

    def renew_watch(self, form_id: str, watch_id: str) -> dict[str, Any]:
        """Extend an existing watch's expiration by another 7 days."""
        clean_form_id = _require_non_empty(form_id, "form_id")
        clean_watch_id = _require_non_empty(watch_id, "watch_id")
        service = self._get_service()
        return self._execute(
            service.forms().watches().renew(formId=clean_form_id, watchId=clean_watch_id),
            "forms.watches.renew",
        )

    def delete_watch(self, form_id: str, watch_id: str) -> dict[str, Any]:
        """Delete a watch subscription from a form."""
        clean_form_id = _require_non_empty(form_id, "form_id")
        clean_watch_id = _require_non_empty(watch_id, "watch_id")
        service = self._get_service()
        self._execute(
            service.forms().watches().delete(formId=clean_form_id, watchId=clean_watch_id),
            "forms.watches.delete",
        )
        return {"deleted": True, "formId": clean_form_id, "watchId": clean_watch_id}
