"""Tests for Pydantic v2 schema validation across all Google Forms item types."""

import pytest
from pydantic import TypeAdapter, ValidationError

from google_forms_mcp.schemas import (
    ChoiceOptionInput,
    ChoiceQuestionItemInput,
    ExtraMaterialInput,
    FormItemInput,
    MediaPropertiesInput,
    PublishSettingsInput,
    RatingQuestionItemInput,
    ScaleQuestionItemInput,
    WatchCreateInput,
    WriteControlInput,
)

_ITEM_ADAPTER = TypeAdapter(FormItemInput)


def test_discriminated_union_accepts_all_eleven_kinds() -> None:
    raw_items = [
        {"kind": "text", "title": "Full Name", "paragraph": False},
        {
            "kind": "choice",
            "title": "Plan",
            "choice_type": "RADIO",
            "options": [{"value": "Basic"}, {"is_other": True}],
        },
        {"kind": "scale", "title": "NPS", "low": 0, "high": 10},
        {"kind": "rating", "title": "Quality", "icon_type": "STAR", "rating_scale_level": 5},
        {"kind": "date", "title": "Birth Date", "include_year": True, "include_time": False},
        {"kind": "time", "title": "Duration", "duration": True},
        {
            "kind": "grid",
            "title": "Matrix",
            "column_type": "RADIO",
            "columns": ["Low", "High"],
            "rows": [{"title": "Speed", "required": True}],
        },
        {"kind": "section", "title": "Part 2"},
        {"kind": "text_block", "title": "Instructions", "description": "Read carefully."},
        {
            "kind": "image",
            "title": "Diagram",
            "image": {"source_uri": "https://example.com/diagram.png"},
        },
        {
            "kind": "video",
            "title": "Intro",
            "video": {"youtube_uri": "https://www.youtube.com/watch?v=dQw4w9WgXcQ"},
        },
    ]
    parsed = [_ITEM_ADAPTER.validate_python(entry) for entry in raw_items]
    assert len(parsed) == 11


def test_choice_validation_rejects_invalid_combinations() -> None:
    with pytest.raises(ValidationError, match="is_other"):
        ChoiceQuestionItemInput(
            title="Country",
            choice_type="DROP_DOWN",
            options=[ChoiceOptionInput(is_other=True)],
        )

    with pytest.raises(ValidationError, match="Section navigation"):
        ChoiceQuestionItemInput(
            title="Topics",
            choice_type="CHECKBOX",
            options=[ChoiceOptionInput(value="AI", go_to_action="SUBMIT_FORM")],
        )

    with pytest.raises(ValidationError, match="go_to_action"):
        ChoiceOptionInput(value="Yes", go_to_action="NEXT_SECTION", go_to_section_id="sec-1")

    with pytest.raises(ValidationError, match="value"):
        ChoiceOptionInput(value="Custom", is_other=True)


def test_scale_and_rating_bounds() -> None:
    with pytest.raises(ValidationError):
        ScaleQuestionItemInput(title="Bad", low=2, high=5)
    with pytest.raises(ValidationError):
        ScaleQuestionItemInput(title="Bad", low=1, high=1)
    with pytest.raises(ValidationError):
        RatingQuestionItemInput(title="Bad", rating_scale_level=2)
    with pytest.raises(ValidationError):
        RatingQuestionItemInput(title="Bad", rating_scale_level=11)


def test_media_width_and_extra_material_validation() -> None:
    with pytest.raises(ValidationError):
        MediaPropertiesInput(width=741)
    with pytest.raises(ValidationError):
        MediaPropertiesInput(width=0)
    with pytest.raises(ValidationError, match="either link fields or video fields"):
        ExtraMaterialInput(
            link_uri="https://example.com",
            link_display_text="Docs",
            video_youtube_uri="https://youtube.com/watch?v=1",
            video_display_text="Video",
        )


def test_publish_watch_and_write_control_validation() -> None:
    with pytest.raises(ValidationError, match="is_accepting_responses=True"):
        PublishSettingsInput(is_published=False, is_accepting_responses=True)

    with pytest.raises(ValidationError, match="topic_name"):
        WatchCreateInput(event_type="RESPONSES", topic_name="invalid-topic")

    with pytest.raises(ValidationError, match="watch_id"):
        WatchCreateInput(
            event_type="SCHEMA",
            topic_name="projects/demo-proj/topics/forms-events",
            watch_id="BAD_ID_1",
        )

    with pytest.raises(ValidationError, match="at most one"):
        WriteControlInput(required_revision_id="rev-1", target_revision_id="rev-2")
