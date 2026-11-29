"""Tests for ``GoogleFormsClient`` operations, pagination, analytics, and error handling."""

import pytest

from google_forms_mcp.exceptions import FormsAPIError, FormValidationError
from google_forms_mcp.forms_client import GoogleFormsClient
from google_forms_mcp.schemas import (
    PublishSettingsInput,
    ScaleQuestionItemInput,
    TextQuestionItemInput,
    WatchCreateInput,
)
from tests.conftest import FakeFormsService, make_http_error


def test_create_form_minimal_and_composite(
    forms_client: GoogleFormsClient,
    fake_forms_service: FakeFormsService,
) -> None:
    created = forms_client.create_form(
        title="Quiz Title",
        document_title="Quiz Doc",
        description="Answer all items",
        unpublished=True,
        is_quiz=True,
        email_collection_type="VERIFIED",
        items=[
            TextQuestionItemInput(title="Name", required=True),
            ScaleQuestionItemInput(title="Confidence", low=1, high=5),
        ],
    )

    assert created["formId"] == "form-123"
    assert created["editUri"] == "https://docs.google.com/forms/d/form-123/edit"
    assert created["info"]["description"] == "Answer all items"
    assert created["settings"]["quizSettings"]["isQuiz"] is True
    assert len(created["items"]) == 2

    batch_calls = [c for c in fake_forms_service.calls if c[0] == "forms.batchUpdate"]
    assert len(batch_calls) == 1
    reqs = batch_calls[0][1]["body"]["requests"]
    assert list(reqs[0].keys()) == ["updateFormInfo"]
    assert list(reqs[1].keys()) == ["updateSettings"]
    assert reqs[2]["createItem"]["location"]["index"] == 0
    assert reqs[3]["createItem"]["location"]["index"] == 1


def test_add_update_move_delete_items_and_publish(
    forms_client: GoogleFormsClient,
) -> None:
    added = forms_client.add_items(
        "form-123",
        [
            TextQuestionItemInput(title="Comments"),
            ScaleQuestionItemInput(title="Score", low=1, high=5),
        ],
    )
    items = added["form"]["items"]
    assert len(items) == 4
    assert items[2]["title"] == "Comments"
    assert items[3]["title"] == "Score"

    updated = forms_client.update_item(
        "form-123",
        index=2,
        item=TextQuestionItemInput(title="Additional Comments", paragraph=True),
    )
    assert updated["form"]["items"][2]["title"] == "Additional Comments"

    moved = forms_client.move_item("form-123", original_index=3, new_index=0)
    assert moved["form"]["items"][0]["title"] == "Score"

    deleted = forms_client.delete_item("form-123", index=0)
    assert len(deleted["form"]["items"]) == 3

    pub = forms_client.set_publish_settings(
        "form-123",
        PublishSettingsInput(is_published=True, is_accepting_responses=True),
    )
    assert pub["publishSettings"]["publishState"] == {
        "isPublished": True,
        "isAcceptingResponses": True,
    }


def test_list_responses_pagination_enrichment_and_summary(
    forms_client: GoogleFormsClient,
    fake_forms_service: FakeFormsService,
) -> None:
    fake_forms_service.response_pages = {
        None: {
            "responses": [fake_forms_service.responses["resp-1"]],
            "nextPageToken": "page-2",
        },
        "page-2": {
            "responses": [fake_forms_service.responses["resp-2"]],
        },
    }

    listed = forms_client.list_responses(
        "form-123",
        fetch_all=True,
        include_question_titles=True,
    )
    assert listed["count"] == 2
    assert listed["responses"][0]["readableAnswers"][0]["questionTitle"] == "Your Name"

    single = forms_client.get_response("form-123", "resp-1", include_question_titles=True)
    assert single["readableAnswers"][1]["values"] == ["Great"]

    summary = forms_client.summarize_form_responses("form-123")
    assert summary["totalResponses"] == 2
    assert summary["quizSummary"] == {
        "gradedCount": 2,
        "minScore": 8.0,
        "maxScore": 10.0,
        "meanScore": 9.0,
    }
    sat_summary = next(q for q in summary["questions"] if q["questionId"] == "q-sat")
    assert sat_summary["valueCounts"] == {"Great": 1, "Good": 1}


def test_watches_lifecycle(forms_client: GoogleFormsClient) -> None:
    created = forms_client.create_watch(
        "form-123",
        WatchCreateInput(
            event_type="RESPONSES",
            topic_name="projects/demo-proj/topics/forms-sub",
            watch_id="resp-watch",
        ),
    )
    assert created["id"] == "resp-watch"

    listed = forms_client.list_watches("form-123")
    assert len(listed["watches"]) == 1

    renewed = forms_client.renew_watch("form-123", "resp-watch")
    assert "expireTime" in renewed

    deleted = forms_client.delete_watch("form-123", "resp-watch")
    assert deleted == {"deleted": True, "formId": "form-123", "watchId": "resp-watch"}


def test_http_error_wraps_into_forms_api_error(
    forms_client: GoogleFormsClient,
    fake_forms_service: FakeFormsService,
) -> None:
    fake_forms_service.next_error = make_http_error(
        404, "Requested entity was not found.", "NOT_FOUND"
    )
    with pytest.raises(FormsAPIError) as exc_info:
        forms_client.get_form("missing-form")
    assert exc_info.value.status_code == 404
    assert "Requested entity was not found." in str(exc_info.value)


def test_client_rejects_empty_inputs(forms_client: GoogleFormsClient) -> None:
    with pytest.raises(FormValidationError):
        forms_client.get_form("   ")
    with pytest.raises(FormValidationError):
        forms_client.add_items("form-123", [])
    with pytest.raises(FormValidationError):
        forms_client.list_responses("form-123", page_size=5001)
