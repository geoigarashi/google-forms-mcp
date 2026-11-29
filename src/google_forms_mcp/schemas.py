"""Pydantic v2 input schemas and domain validators for Google Forms MCP tools."""

import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

MediaAlignment = Literal["LEFT", "RIGHT", "CENTER"]
ChoiceType = Literal["RADIO", "CHECKBOX", "DROP_DOWN"]
GridChoiceType = Literal["RADIO", "CHECKBOX"]
GoToAction = Literal["NEXT_SECTION", "RESTART_FORM", "SUBMIT_FORM"]
RatingIconType = Literal["STAR", "HEART", "THUMB_UP"]
EmailCollectionType = Literal["DO_NOT_COLLECT", "VERIFIED", "RESPONDER_INPUT"]
WatchEventType = Literal["SCHEMA", "RESPONSES"]
ShareType = Literal["user", "group", "domain", "anyone"]
ShareRole = Literal["reader", "commenter", "writer"]

_WATCH_ID_PATTERN = re.compile(r"^[a-z-]{4,63}$")
_PUBSUB_TOPIC_PATTERN = re.compile(r"^projects/[^/]+/topics/[^/]+$")


class StrictModel(BaseModel):
    """Base schema rejecting unknown fields for deterministic tool validation."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class MediaPropertiesInput(StrictModel):
    """Display properties for an image or video inside a Google Form."""

    width: int | None = Field(
        default=None,
        ge=1,
        le=740,
        description="Media width in pixels (1 to 740 inclusive).",
    )
    alignment: MediaAlignment | None = Field(
        default=None,
        description="Horizontal alignment: LEFT, RIGHT, or CENTER.",
    )


class ImageInput(StrictModel):
    """Image definition referenced by an item, question, or choice option."""

    source_uri: str = Field(min_length=1, description="Publicly reachable HTTPS image URI.")
    alt_text: str | None = Field(default=None, description="Alternative text for screen readers.")
    properties: MediaPropertiesInput | None = Field(
        default=None,
        description="Optional width and alignment properties.",
    )


class VideoInput(StrictModel):
    """YouTube video definition for a video item."""

    youtube_uri: str = Field(min_length=1, description="YouTube video URL.")
    properties: MediaPropertiesInput | None = Field(
        default=None,
        description="Optional width and alignment properties.",
    )


class ExtraMaterialInput(StrictModel):
    """Supplementary feedback material (either a web link or a YouTube video)."""

    link_uri: str | None = Field(default=None, description="Target URL for a text link.")
    link_display_text: str | None = Field(default=None, description="Display label for the link.")
    video_youtube_uri: str | None = Field(default=None, description="YouTube URL for video help.")
    video_display_text: str | None = Field(
        default=None,
        description="Display label for the video link.",
    )

    @model_validator(mode="after")
    def _validate_material_choice(self) -> "ExtraMaterialInput":
        has_link = self.link_uri is not None or self.link_display_text is not None
        has_video = self.video_youtube_uri is not None or self.video_display_text is not None
        if has_link == has_video:
            raise ValueError("Provide either link fields or video fields, not both or neither.")
        if has_link and (not self.link_uri or not self.link_display_text):
            raise ValueError("Both link_uri and link_display_text are required for link material.")
        if has_video and (not self.video_youtube_uri or not self.video_display_text):
            raise ValueError(
                "Both video_youtube_uri and video_display_text are required for video material."
            )
        return self


class FeedbackInput(StrictModel):
    """Quiz feedback displayed to respondents after grading."""

    text: str = Field(min_length=1, description="Feedback message displayed to respondents.")
    materials: list[ExtraMaterialInput] = Field(
        default_factory=list,
        description="Optional supplementary links or YouTube videos.",
    )


class GradingInput(StrictModel):
    """Quiz grading configuration attached to a question."""

    point_value: int = Field(default=0, ge=0, description="Non-negative point value.")
    correct_answers: list[str] = Field(
        default_factory=list,
        description="Exact string values treated as correct answers.",
    )
    when_right: FeedbackInput | None = Field(
        default=None,
        description="Feedback shown when the answer is graded correct.",
    )
    when_wrong: FeedbackInput | None = Field(
        default=None,
        description="Feedback shown when the answer is graded incorrect.",
    )
    general_feedback: FeedbackInput | None = Field(
        default=None,
        description="Feedback shown for non-automatically-graded questions.",
    )


class ChoiceOptionInput(StrictModel):
    """Single option in a choice question (RADIO, CHECKBOX, or DROP_DOWN)."""

    value: str | None = Field(
        default=None,
        description="Option text shown to the respondent (omit when is_other=True).",
    )
    is_other: bool = Field(
        default=False,
        description="Whether this option renders an 'Other' free-text input.",
    )
    image: ImageInput | None = Field(
        default=None,
        description="Optional image displayed next to this choice option.",
    )
    go_to_action: GoToAction | None = Field(
        default=None,
        description="Section navigation action: NEXT_SECTION, RESTART_FORM, or SUBMIT_FORM.",
    )
    go_to_section_id: str | None = Field(
        default=None,
        description="Target pageBreakItem itemId for conditional section branching.",
    )

    @model_validator(mode="after")
    def _validate_option(self) -> "ChoiceOptionInput":
        if self.is_other:
            if self.value is not None:
                raise ValueError("Do not specify 'value' when 'is_other' is True.")
        elif not self.value:
            raise ValueError("Option 'value' is required unless 'is_other' is True.")

        if self.go_to_action is not None and self.go_to_section_id is not None:
            raise ValueError("Specify either 'go_to_action' or 'go_to_section_id', not both.")
        return self


class GridRowInput(StrictModel):
    """Single row question belonging to a GridQuestionItem."""

    title: str = Field(min_length=1, description="Row label shown to respondents.")
    required: bool = Field(default=False, description="Whether answering this row is required.")
    grading: GradingInput | None = Field(
        default=None,
        description="Optional quiz grading configuration for this row.",
    )


class _BaseItemInput(StrictModel):
    """Common metadata shared by all Google Forms items."""

    title: str = Field(default="", description="Primary title shown for the item.")
    description: str | None = Field(default=None, description="Optional helper text.")


class TextQuestionItemInput(_BaseItemInput):
    """Short-answer or paragraph text question."""

    kind: Literal["text"] = "text"
    title: str = Field(min_length=1, description="Question prompt.")
    paragraph: bool = Field(default=False, description="True for multi-line paragraph answer.")
    required: bool = Field(default=False, description="Whether an answer is mandatory.")
    image: ImageInput | None = Field(default=None, description="Optional question image.")
    grading: GradingInput | None = Field(default=None, description="Optional quiz grading.")


class ChoiceQuestionItemInput(_BaseItemInput):
    """Multiple-choice, checkbox, or drop-down question."""

    kind: Literal["choice"] = "choice"
    title: str = Field(min_length=1, description="Question prompt.")
    choice_type: ChoiceType = Field(description="RADIO, CHECKBOX, or DROP_DOWN.")
    options: list[ChoiceOptionInput] = Field(min_length=1, description="Selectable options.")
    shuffle: bool = Field(default=False, description="Shuffle option display order.")
    required: bool = Field(default=False, description="Whether an answer is mandatory.")
    image: ImageInput | None = Field(default=None, description="Optional question image.")
    grading: GradingInput | None = Field(default=None, description="Optional quiz grading.")

    @model_validator(mode="after")
    def _validate_choice_rules(self) -> "ChoiceQuestionItemInput":
        for option in self.options:
            if option.is_other and self.choice_type == "DROP_DOWN":
                raise ValueError("'is_other=True' is only supported for RADIO and CHECKBOX.")
            if (
                option.go_to_action is not None or option.go_to_section_id is not None
            ) and self.choice_type == "CHECKBOX":
                raise ValueError("Section navigation is only supported for RADIO and DROP_DOWN.")
        return self


class ScaleQuestionItemInput(_BaseItemInput):
    """Linear numeric scale question (e.g., 1 to 5)."""

    kind: Literal["scale"] = "scale"
    title: str = Field(min_length=1, description="Question prompt.")
    low: int = Field(default=1, ge=0, le=1, description="Lower bound: 0 or 1.")
    high: int = Field(default=5, ge=2, le=10, description="Upper bound: 2 to 10.")
    low_label: str | None = Field(default=None, description="Label for the lowest value.")
    high_label: str | None = Field(default=None, description="Label for the highest value.")
    required: bool = Field(default=False, description="Whether an answer is mandatory.")
    image: ImageInput | None = Field(default=None, description="Optional question image.")
    grading: GradingInput | None = Field(default=None, description="Optional quiz grading.")

    @model_validator(mode="after")
    def _validate_bounds(self) -> "ScaleQuestionItemInput":
        if self.high <= self.low:
            raise ValueError("Scale 'high' must be strictly greater than 'low'.")
        return self


class RatingQuestionItemInput(_BaseItemInput):
    """Icon-based rating question (STAR, HEART, or THUMB_UP)."""

    kind: Literal["rating"] = "rating"
    title: str = Field(min_length=1, description="Question prompt.")
    icon_type: RatingIconType = Field(default="STAR", description="STAR, HEART, or THUMB_UP.")
    rating_scale_level: int = Field(
        default=5,
        ge=3,
        le=10,
        description="Number of rating icons (3 to 10).",
    )
    required: bool = Field(default=False, description="Whether an answer is mandatory.")
    image: ImageInput | None = Field(default=None, description="Optional question image.")
    grading: GradingInput | None = Field(default=None, description="Optional quiz grading.")


class DateQuestionItemInput(_BaseItemInput):
    """Calendar date (and optional time/year) question."""

    kind: Literal["date"] = "date"
    title: str = Field(min_length=1, description="Question prompt.")
    include_year: bool = Field(default=True, description="Include the year input field.")
    include_time: bool = Field(default=False, description="Include time-of-day input fields.")
    required: bool = Field(default=False, description="Whether an answer is mandatory.")
    image: ImageInput | None = Field(default=None, description="Optional question image.")
    grading: GradingInput | None = Field(default=None, description="Optional quiz grading.")


class TimeQuestionItemInput(_BaseItemInput):
    """Time-of-day or elapsed duration question."""

    kind: Literal["time"] = "time"
    title: str = Field(min_length=1, description="Question prompt.")
    duration: bool = Field(
        default=False,
        description="True for elapsed duration (hh:mm:ss), False for time of day.",
    )
    required: bool = Field(default=False, description="Whether an answer is mandatory.")
    image: ImageInput | None = Field(default=None, description="Optional question image.")
    grading: GradingInput | None = Field(default=None, description="Optional quiz grading.")


class GridQuestionItemInput(_BaseItemInput):
    """Matrix grid of radio or checkbox rows sharing the same columns."""

    kind: Literal["grid"] = "grid"
    title: str = Field(min_length=1, description="Grid question title.")
    column_type: GridChoiceType = Field(default="RADIO", description="RADIO or CHECKBOX.")
    columns: list[str] = Field(min_length=1, description="Column option labels.")
    rows: list[GridRowInput] = Field(min_length=1, description="Row questions in the grid.")
    shuffle_questions: bool = Field(default=False, description="Randomize row display order.")
    image: ImageInput | None = Field(default=None, description="Optional grid header image.")

    @model_validator(mode="after")
    def _validate_columns(self) -> "GridQuestionItemInput":
        if any(not col.strip() for col in self.columns):
            raise ValueError("Grid column labels must be non-empty strings.")
        return self


class SectionItemInput(_BaseItemInput):
    """Section header / page break separating pages in a form."""

    kind: Literal["section"] = "section"
    title: str = Field(min_length=1, description="Section title.")


class TextBlockItemInput(_BaseItemInput):
    """Non-interactive title and description block."""

    kind: Literal["text_block"] = "text_block"
    title: str = Field(min_length=1, description="Text block heading.")


class ImageBlockItemInput(_BaseItemInput):
    """Standalone image item (not attached to a question)."""

    kind: Literal["image"] = "image"
    image: ImageInput = Field(description="Image payload to embed.")


class VideoBlockItemInput(_BaseItemInput):
    """Standalone YouTube video item."""

    kind: Literal["video"] = "video"
    caption: str | None = Field(default=None, description="Optional caption below the video.")
    video: VideoInput = Field(description="YouTube video payload to embed.")


FormItemInput = Annotated[
    TextQuestionItemInput
    | ChoiceQuestionItemInput
    | ScaleQuestionItemInput
    | RatingQuestionItemInput
    | DateQuestionItemInput
    | TimeQuestionItemInput
    | GridQuestionItemInput
    | SectionItemInput
    | TextBlockItemInput
    | ImageBlockItemInput
    | VideoBlockItemInput,
    Field(discriminator="kind"),
]


class PublishSettingsInput(StrictModel):
    """Publishing and response-acceptance state for a form."""

    is_published: bool = Field(description="Whether the form is published to respondents.")
    is_accepting_responses: bool = Field(
        description="Whether new submissions are currently accepted.",
    )

    @model_validator(mode="after")
    def _validate_publish_combination(self) -> "PublishSettingsInput":
        if not self.is_published and self.is_accepting_responses:
            raise ValueError("Cannot set is_accepting_responses=True when is_published=False.")
        return self


class WatchCreateInput(StrictModel):
    """Configuration for creating a Cloud Pub/Sub watch on a form."""

    event_type: WatchEventType = Field(description="SCHEMA or RESPONSES.")
    topic_name: str = Field(
        description="Full Pub/Sub topic resource name: projects/{project}/topics/{topic}.",
    )
    watch_id: str | None = Field(
        default=None,
        description="Optional 4-63 character ID matching ^[a-z-]+$.",
    )

    @model_validator(mode="after")
    def _validate_watch(self) -> "WatchCreateInput":
        if not _PUBSUB_TOPIC_PATTERN.match(self.topic_name):
            raise ValueError("topic_name must match 'projects/{project}/topics/{topic}'.")
        if self.watch_id is not None and not _WATCH_ID_PATTERN.match(self.watch_id):
            raise ValueError(
                "watch_id must be 4-63 characters using only lowercase ASCII letters and '-'."
            )
        return self


class WriteControlInput(StrictModel):
    """Optimistic concurrency control for batchUpdate requests."""

    required_revision_id: str | None = Field(
        default=None,
        description="Fail if the form revision does not match this ID.",
    )
    target_revision_id: str | None = Field(
        default=None,
        description="Transform changes against this recent revision ID.",
    )

    @model_validator(mode="after")
    def _validate_write_control(self) -> "WriteControlInput":
        if self.required_revision_id is not None and self.target_revision_id is not None:
            raise ValueError(
                "Specify at most one of 'required_revision_id' or 'target_revision_id'."
            )
        return self
