"""Tests for Google Forms API v1 JSON payload builders."""

import pytest

from google_forms_mcp.builders import (
    build_create_item_request,
    build_delete_item_request,
    build_item,
    build_move_item_request,
    build_publish_settings_body,
    build_update_form_info_request,
    build_update_item_request,
    build_update_settings_request,
    build_watch_body,
)
from google_forms_mcp.exceptions import FormValidationError
from google_forms_mcp.schemas import (
    ChoiceOptionInput,
    ChoiceQuestionItemInput,
    DateQuestionItemInput,
    ExtraMaterialInput,
    FeedbackInput,
    GradingInput,
    GridQuestionItemInput,
    GridRowInput,
    ImageBlockItemInput,
    ImageInput,
    MediaPropertiesInput,
    PublishSettingsInput,
    RatingQuestionItemInput,
    ScaleQuestionItemInput,
    SectionItemInput,
    TextBlockItemInput,
    TextQuestionItemInput,
    TimeQuestionItemInput,
    VideoBlockItemInput,
    VideoInput,
    WatchCreateInput,
)


def test_build_choice_item_with_grading_branching_and_other() -> None:
    item = ChoiceQuestionItemInput(
        title="Favorite Language",
        description="Choose one",
        choice_type="RADIO",
        shuffle=True,
        required=True,
        options=[
            ChoiceOptionInput(value="Python", go_to_section_id="sec-py"),
            ChoiceOptionInput(value="Go", go_to_action="SUBMIT_FORM"),
            ChoiceOptionInput(is_other=True),
        ],
        grading=GradingInput(
            point_value=5,
            correct_answers=["Python"],
            when_right=FeedbackInput(
                text="Correct!",
                materials=[
                    ExtraMaterialInput(
                        link_uri="https://example.com/docs",
                        link_display_text="Docs",
                    )
                ],
            ),
            when_wrong=FeedbackInput(text="Try Python."),
        ),
    )

    payload = build_item(item)
    q = payload["questionItem"]["question"]
    assert q["required"] is True
    assert q["choiceQuestion"] == {
        "type": "RADIO",
        "shuffle": True,
        "options": [
            {"value": "Python", "goToSectionId": "sec-py"},
            {"value": "Go", "goToAction": "SUBMIT_FORM"},
            {"isOther": True},
        ],
    }
    assert q["grading"] == {
        "pointValue": 5,
        "correctAnswers": {"answers": [{"value": "Python"}]},
        "whenRight": {
            "text": "Correct!",
            "material": [{"link": {"uri": "https://example.com/docs", "displayText": "Docs"}}],
        },
        "whenWrong": {"text": "Try Python."},
    }


def test_build_all_other_item_types() -> None:
    text_payload = build_item(TextQuestionItemInput(title="Bio", paragraph=True, required=True))
    assert text_payload["questionItem"]["question"]["textQuestion"] == {"paragraph": True}

    scale_payload = build_item(
        ScaleQuestionItemInput(
            title="NPS",
            low=0,
            high=10,
            low_label="Unlikely",
            high_label="Likely",
        )
    )
    assert scale_payload["questionItem"]["question"]["scaleQuestion"] == {
        "low": 0,
        "high": 10,
        "lowLabel": "Unlikely",
        "highLabel": "Likely",
    }

    rating_payload = build_item(
        RatingQuestionItemInput(title="Stars", icon_type="HEART", rating_scale_level=7)
    )
    assert rating_payload["questionItem"]["question"]["ratingQuestion"] == {
        "iconType": "HEART",
        "ratingScaleLevel": 7,
    }

    date_payload = build_item(
        DateQuestionItemInput(title="Start", include_year=False, include_time=True)
    )
    assert date_payload["questionItem"]["question"]["dateQuestion"] == {
        "includeYear": False,
        "includeTime": True,
    }

    time_payload = build_item(TimeQuestionItemInput(title="Elapsed", duration=True))
    assert time_payload["questionItem"]["question"]["timeQuestion"] == {"duration": True}

    grid_payload = build_item(
        GridQuestionItemInput(
            title="Skill Matrix",
            column_type="CHECKBOX",
            columns=["Beginner", "Expert"],
            rows=[GridRowInput(title="Python", required=True)],
            shuffle_questions=True,
        )
    )
    assert grid_payload["questionGroupItem"] == {
        "grid": {
            "columns": {
                "type": "CHECKBOX",
                "options": [{"value": "Beginner"}, {"value": "Expert"}],
            },
            "shuffleQuestions": True,
        },
        "questions": [{"required": True, "rowQuestion": {"title": "Python"}}],
    }

    assert build_item(SectionItemInput(title="Sec 2")) == {
        "title": "Sec 2",
        "pageBreakItem": {},
    }
    assert build_item(TextBlockItemInput(title="Note", description="Read")) == {
        "title": "Note",
        "description": "Read",
        "textItem": {},
    }

    img_payload = build_item(
        ImageBlockItemInput(
            title="Logo",
            image=ImageInput(
                source_uri="https://example.com/logo.png",
                alt_text="Logo",
                properties=MediaPropertiesInput(width=400, alignment="CENTER"),
            ),
        )
    )
    assert img_payload["imageItem"] == {
        "image": {
            "sourceUri": "https://example.com/logo.png",
            "altText": "Logo",
            "properties": {"width": 400, "alignment": "CENTER"},
        }
    }

    vid_payload = build_item(
        VideoBlockItemInput(
            title="Walkthrough",
            caption="Watch first",
            video=VideoInput(
                youtube_uri="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                properties=MediaPropertiesInput(width=640, alignment="LEFT"),
            ),
        )
    )
    assert vid_payload["videoItem"] == {
        "caption": "Watch first",
        "video": {
            "youtubeUri": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "properties": {"width": 640, "alignment": "LEFT"},
        },
    }


def test_build_batch_and_settings_requests() -> None:
    req = build_create_item_request(TextQuestionItemInput(title="Q1"), index=2)
    assert req["createItem"]["location"] == {"index": 2}

    upd = build_update_item_request(
        TextQuestionItemInput(title="Q1b"), index=0, update_mask="title"
    )
    assert upd["updateItem"]["updateMask"] == "title"

    assert build_move_item_request(0, 3) == {
        "moveItem": {"originalLocation": {"index": 0}, "newLocation": {"index": 3}}
    }
    assert build_delete_item_request(1) == {"deleteItem": {"location": {"index": 1}}}

    assert build_update_form_info_request(title="New", description="Desc") == {
        "updateFormInfo": {
            "info": {"title": "New", "description": "Desc"},
            "updateMask": "title,description",
        }
    }
    assert build_update_settings_request(is_quiz=True, email_collection_type="VERIFIED") == {
        "updateSettings": {
            "settings": {
                "quizSettings": {"isQuiz": True},
                "emailCollectionType": "VERIFIED",
            },
            "updateMask": "quizSettings.isQuiz,emailCollectionType",
        }
    }

    pub = build_publish_settings_body(
        PublishSettingsInput(is_published=True, is_accepting_responses=False)
    )
    assert pub == {
        "publishSettings": {"publishState": {"isPublished": True, "isAcceptingResponses": False}},
        "updateMask": "publish_state",
    }

    watch = build_watch_body(
        WatchCreateInput(
            event_type="RESPONSES",
            topic_name="projects/demo-proj/topics/form-responses",
            watch_id="responses-watch",
        )
    )
    assert watch == {
        "watchId": "responses-watch",
        "watch": {
            "target": {"topic": {"topicName": "projects/demo-proj/topics/form-responses"}},
            "eventType": "RESPONSES",
        },
    }


def test_builder_validation_errors() -> None:
    with pytest.raises(FormValidationError):
        build_create_item_request(TextQuestionItemInput(title="Q"), index=-1)
    with pytest.raises(FormValidationError):
        build_update_form_info_request()
    with pytest.raises(FormValidationError):
        build_update_settings_request()
