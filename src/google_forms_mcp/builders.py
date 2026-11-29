"""Pure payload builders translating validated schemas to Google Forms API v1 JSON."""

from typing import Any

from google_forms_mcp.exceptions import FormValidationError
from google_forms_mcp.schemas import (
    ChoiceOptionInput,
    ChoiceQuestionItemInput,
    DateQuestionItemInput,
    EmailCollectionType,
    ExtraMaterialInput,
    FeedbackInput,
    FormItemInput,
    GradingInput,
    GridQuestionItemInput,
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
    WriteControlInput,
)


def _build_media_properties(properties: MediaPropertiesInput | None) -> dict[str, Any] | None:
    """Convert optional media properties into the Google Forms API dictionary."""
    if properties is None:
        return None
    payload: dict[str, Any] = {}
    if properties.width is not None:
        payload["width"] = properties.width
    if properties.alignment is not None:
        payload["alignment"] = properties.alignment
    return payload or None


def build_image(image: ImageInput) -> dict[str, Any]:
    """Build a Google Forms API ``Image`` object.

    Args:
        image: Validated image input definition.

    Returns:
        Dictionary matching the Google Forms API ``Image`` schema.
    """
    payload: dict[str, Any] = {"sourceUri": image.source_uri}
    if image.alt_text is not None:
        payload["altText"] = image.alt_text
    props = _build_media_properties(image.properties)
    if props is not None:
        payload["properties"] = props
    return payload


def build_video(video: VideoInput) -> dict[str, Any]:
    """Build a Google Forms API ``Video`` object.

    Args:
        video: Validated YouTube video input definition.

    Returns:
        Dictionary matching the Google Forms API ``Video`` schema.
    """
    payload: dict[str, Any] = {"youtubeUri": video.youtube_uri}
    props = _build_media_properties(video.properties)
    if props is not None:
        payload["properties"] = props
    return payload


def _build_extra_material(material: ExtraMaterialInput) -> dict[str, Any]:
    """Convert an ``ExtraMaterialInput`` to an API ``ExtraMaterial`` object."""
    if material.link_uri is not None:
        return {
            "link": {
                "uri": material.link_uri,
                "displayText": material.link_display_text,
            }
        }
    return {
        "video": {
            "youtubeUri": material.video_youtube_uri,
            "displayText": material.video_display_text,
        }
    }


def build_feedback(feedback: FeedbackInput) -> dict[str, Any]:
    """Build a Google Forms API ``Feedback`` object.

    Args:
        feedback: Validated quiz feedback definition.

    Returns:
        Dictionary matching the Google Forms API ``Feedback`` schema.
    """
    payload: dict[str, Any] = {"text": feedback.text}
    if feedback.materials:
        payload["material"] = [_build_extra_material(m) for m in feedback.materials]
    return payload


def build_grading(grading: GradingInput) -> dict[str, Any]:
    """Build a Google Forms API ``Grading`` object.

    Args:
        grading: Validated quiz grading definition.

    Returns:
        Dictionary matching the Google Forms API ``Grading`` schema.
    """
    payload: dict[str, Any] = {"pointValue": grading.point_value}
    if grading.correct_answers:
        payload["correctAnswers"] = {
            "answers": [{"value": answer} for answer in grading.correct_answers]
        }
    if grading.when_right is not None:
        payload["whenRight"] = build_feedback(grading.when_right)
    if grading.when_wrong is not None:
        payload["whenWrong"] = build_feedback(grading.when_wrong)
    if grading.general_feedback is not None:
        payload["generalFeedback"] = build_feedback(grading.general_feedback)
    return payload


def _build_choice_option(option: ChoiceOptionInput) -> dict[str, Any]:
    """Convert a ``ChoiceOptionInput`` into a Google Forms API ``Option`` object."""
    payload: dict[str, Any] = {}
    if option.is_other:
        payload["isOther"] = True
    elif option.value is not None:
        payload["value"] = option.value

    if option.image is not None:
        payload["image"] = build_image(option.image)
    if option.go_to_action is not None:
        payload["goToAction"] = option.go_to_action
    if option.go_to_section_id is not None:
        payload["goToSectionId"] = option.go_to_section_id
    return payload


def _build_question_envelope(
    question_body: dict[str, Any],
    *,
    required: bool,
    grading: GradingInput | None,
    image: ImageInput | None,
) -> dict[str, Any]:
    """Wrap a concrete question definition into a ``questionItem`` payload."""
    question: dict[str, Any] = {"required": required, **question_body}
    if grading is not None:
        question["grading"] = build_grading(grading)
    envelope: dict[str, Any] = {"question": question}
    if image is not None:
        envelope["image"] = build_image(image)
    return envelope


def build_item(item: FormItemInput) -> dict[str, Any]:
    """Build a Google Forms API ``Item`` payload from any supported item schema.

    Args:
        item: Discriminated union instance representing one of the 11 supported form
            item types (questions, grids, sections, text blocks, images, or videos).

    Returns:
        Dictionary matching the Google Forms API ``Item`` schema.
    """
    payload: dict[str, Any] = {}
    if item.title:
        payload["title"] = item.title
    if item.description is not None:
        payload["description"] = item.description

    match item:
        case TextQuestionItemInput():
            payload["questionItem"] = _build_question_envelope(
                {"textQuestion": {"paragraph": item.paragraph}},
                required=item.required,
                grading=item.grading,
                image=item.image,
            )
        case ChoiceQuestionItemInput():
            payload["questionItem"] = _build_question_envelope(
                {
                    "choiceQuestion": {
                        "type": item.choice_type,
                        "options": [_build_choice_option(opt) for opt in item.options],
                        "shuffle": item.shuffle,
                    }
                },
                required=item.required,
                grading=item.grading,
                image=item.image,
            )
        case ScaleQuestionItemInput():
            scale_body: dict[str, Any] = {"low": item.low, "high": item.high}
            if item.low_label is not None:
                scale_body["lowLabel"] = item.low_label
            if item.high_label is not None:
                scale_body["highLabel"] = item.high_label
            payload["questionItem"] = _build_question_envelope(
                {"scaleQuestion": scale_body},
                required=item.required,
                grading=item.grading,
                image=item.image,
            )
        case RatingQuestionItemInput():
            payload["questionItem"] = _build_question_envelope(
                {
                    "ratingQuestion": {
                        "iconType": item.icon_type,
                        "ratingScaleLevel": item.rating_scale_level,
                    }
                },
                required=item.required,
                grading=item.grading,
                image=item.image,
            )
        case DateQuestionItemInput():
            payload["questionItem"] = _build_question_envelope(
                {
                    "dateQuestion": {
                        "includeYear": item.include_year,
                        "includeTime": item.include_time,
                    }
                },
                required=item.required,
                grading=item.grading,
                image=item.image,
            )
        case TimeQuestionItemInput():
            payload["questionItem"] = _build_question_envelope(
                {"timeQuestion": {"duration": item.duration}},
                required=item.required,
                grading=item.grading,
                image=item.image,
            )
        case GridQuestionItemInput():
            row_questions: list[dict[str, Any]] = []
            for row in item.rows:
                row_q: dict[str, Any] = {
                    "required": row.required,
                    "rowQuestion": {"title": row.title},
                }
                if row.grading is not None:
                    row_q["grading"] = build_grading(row.grading)
                row_questions.append(row_q)
            group_item: dict[str, Any] = {
                "grid": {
                    "columns": {
                        "type": item.column_type,
                        "options": [{"value": col} for col in item.columns],
                    },
                    "shuffleQuestions": item.shuffle_questions,
                },
                "questions": row_questions,
            }
            if item.image is not None:
                group_item["image"] = build_image(item.image)
            payload["questionGroupItem"] = group_item
        case SectionItemInput():
            payload["pageBreakItem"] = {}
        case TextBlockItemInput():
            payload["textItem"] = {}
        case ImageBlockItemInput():
            payload["imageItem"] = {"image": build_image(item.image)}
        case VideoBlockItemInput():
            video_item: dict[str, Any] = {"video": build_video(item.video)}
            if item.caption is not None:
                video_item["caption"] = item.caption
            payload["videoItem"] = video_item

    return payload


def build_create_item_request(item: FormItemInput, index: int) -> dict[str, Any]:
    """Build a ``createItem`` request entry for ``forms.batchUpdate``.

    Args:
        item: Validated form item definition.
        index: Zero-based target position in the form's items list.

    Returns:
        Dictionary matching ``Request.createItem``.

    Raises:
        FormValidationError: If ``index`` is negative.
    """
    if index < 0:
        raise FormValidationError(f"Item index must be non-negative, got {index}.")
    return {
        "createItem": {
            "item": build_item(item),
            "location": {"index": index},
        }
    }


def build_update_item_request(
    item: FormItemInput,
    index: int,
    *,
    update_mask: str = "*",
) -> dict[str, Any]:
    """Build an ``updateItem`` request entry for ``forms.batchUpdate``.

    Args:
        item: Updated form item definition.
        index: Zero-based index of the existing item to update.
        update_mask: Comma-separated field mask or ``*``.

    Returns:
        Dictionary matching ``Request.updateItem``.

    Raises:
        FormValidationError: If ``index`` is negative or ``update_mask`` is blank.
    """
    if index < 0:
        raise FormValidationError(f"Item index must be non-negative, got {index}.")
    mask = update_mask.strip()
    if not mask:
        raise FormValidationError("update_mask must be a non-empty string.")
    return {
        "updateItem": {
            "item": build_item(item),
            "location": {"index": index},
            "updateMask": mask,
        }
    }


def build_move_item_request(original_index: int, new_index: int) -> dict[str, Any]:
    """Build a ``moveItem`` request entry for ``forms.batchUpdate``.

    Args:
        original_index: Current zero-based index of the item.
        new_index: Destination zero-based index.

    Returns:
        Dictionary matching ``Request.moveItem``.

    Raises:
        FormValidationError: If either index is negative.
    """
    if original_index < 0 or new_index < 0:
        raise FormValidationError("original_index and new_index must be non-negative.")
    return {
        "moveItem": {
            "originalLocation": {"index": original_index},
            "newLocation": {"index": new_index},
        }
    }


def build_delete_item_request(index: int) -> dict[str, Any]:
    """Build a ``deleteItem`` request entry for ``forms.batchUpdate``.

    Args:
        index: Zero-based index of the item to remove.

    Returns:
        Dictionary matching ``Request.deleteItem``.

    Raises:
        FormValidationError: If ``index`` is negative.
    """
    if index < 0:
        raise FormValidationError(f"Item index must be non-negative, got {index}.")
    return {"deleteItem": {"location": {"index": index}}}


def build_update_form_info_request(
    *,
    title: str | None = None,
    description: str | None = None,
) -> dict[str, Any]:
    """Build an ``updateFormInfo`` request entry for ``forms.batchUpdate``.

    Args:
        title: New respondent-visible form title, if updating.
        description: New form description, if updating.

    Returns:
        Dictionary matching ``Request.updateFormInfo``.

    Raises:
        FormValidationError: If neither ``title`` nor ``description`` is provided.
    """
    info: dict[str, Any] = {}
    masks: list[str] = []
    if title is not None:
        info["title"] = title
        masks.append("title")
    if description is not None:
        info["description"] = description
        masks.append("description")
    if not masks:
        raise FormValidationError("Provide at least one of 'title' or 'description'.")
    return {
        "updateFormInfo": {
            "info": info,
            "updateMask": ",".join(masks),
        }
    }


def build_update_settings_request(
    *,
    is_quiz: bool | None = None,
    email_collection_type: EmailCollectionType | None = None,
) -> dict[str, Any]:
    """Build an ``updateSettings`` request entry for ``forms.batchUpdate``.

    Args:
        is_quiz: Toggle quiz mode on or off.
        email_collection_type: Email collection mode (``DO_NOT_COLLECT``, ``VERIFIED``,
            or ``RESPONDER_INPUT``).

    Returns:
        Dictionary matching ``Request.updateSettings``.

    Raises:
        FormValidationError: If neither setting is provided.
    """
    settings_payload: dict[str, Any] = {}
    masks: list[str] = []
    if is_quiz is not None:
        settings_payload["quizSettings"] = {"isQuiz": is_quiz}
        masks.append("quizSettings.isQuiz")
    if email_collection_type is not None:
        settings_payload["emailCollectionType"] = email_collection_type
        masks.append("emailCollectionType")
    if not masks:
        raise FormValidationError("Provide at least one of 'is_quiz' or 'email_collection_type'.")
    return {
        "updateSettings": {
            "settings": settings_payload,
            "updateMask": ",".join(masks),
        }
    }


def build_publish_settings_body(settings: PublishSettingsInput) -> dict[str, Any]:
    """Build the request body for ``forms.setPublishSettings``.

    Args:
        settings: Validated publish state configuration.

    Returns:
        Dictionary matching ``SetPublishSettingsRequest``.
    """
    return {
        "publishSettings": {
            "publishState": {
                "isPublished": settings.is_published,
                "isAcceptingResponses": settings.is_accepting_responses,
            }
        },
        "updateMask": "publish_state",
    }


def build_watch_body(watch: WatchCreateInput) -> dict[str, Any]:
    """Build the request body for ``forms.watches.create``.

    Args:
        watch: Validated Cloud Pub/Sub watch definition.

    Returns:
        Dictionary matching ``CreateWatchRequest``.
    """
    body: dict[str, Any] = {
        "watch": {
            "target": {"topic": {"topicName": watch.topic_name}},
            "eventType": watch.event_type,
        }
    }
    if watch.watch_id is not None:
        body["watchId"] = watch.watch_id
    return body


def build_write_control(write_control: WriteControlInput | None) -> dict[str, Any] | None:
    """Build a ``WriteControl`` object for ``forms.batchUpdate`` when provided.

    Args:
        write_control: Optional revision guard.

    Returns:
        Dictionary matching ``WriteControl``, or ``None``.
    """
    if write_control is None:
        return None
    payload: dict[str, Any] = {}
    if write_control.required_revision_id is not None:
        payload["requiredRevisionId"] = write_control.required_revision_id
    if write_control.target_revision_id is not None:
        payload["targetRevisionId"] = write_control.target_revision_id
    return payload or None
