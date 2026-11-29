"""MCPServer definition exposing Google Forms API v1 and Drive v3 tools."""

import json
from collections.abc import Callable
from functools import wraps
from typing import Any, ParamSpec, TypeVar

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import ValidationError

from google_forms_mcp import __version__
from google_forms_mcp.auth import GoogleAuthManager
from google_forms_mcp.config import DEFAULT_SCOPES, Settings, load_settings
from google_forms_mcp.drive_client import GoogleDriveFormsClient
from google_forms_mcp.exceptions import GoogleFormsMCPError
from google_forms_mcp.forms_client import GoogleFormsClient
from google_forms_mcp.schemas import (
    ChoiceOptionInput,
    ChoiceQuestionItemInput,
    ChoiceType,
    DateQuestionItemInput,
    EmailCollectionType,
    FormItemInput,
    GradingInput,
    GridChoiceType,
    GridQuestionItemInput,
    GridRowInput,
    ImageBlockItemInput,
    ImageInput,
    PublishSettingsInput,
    RatingIconType,
    RatingQuestionItemInput,
    ScaleQuestionItemInput,
    SectionItemInput,
    ShareRole,
    ShareType,
    TextBlockItemInput,
    TextQuestionItemInput,
    TimeQuestionItemInput,
    VideoBlockItemInput,
    VideoInput,
    WatchCreateInput,
    WatchEventType,
    WriteControlInput,
)

_SERVER_INSTRUCTIONS = (
    "Google Forms MCP server providing full access to Google Forms API v1 "
    "(creating forms, all question/media/section/grid types, quiz grading, conditional "
    "section branching, publish controls, responses, analytics, and Pub/Sub watches) "
    "plus Google Drive v3 form management (list, copy, rename, move, share, trash/delete)."
)

_CAPABILITIES_PAYLOAD: dict[str, Any] = {
    "server": "google-forms-mcp",
    "version": __version__,
    "formsApiVersion": "v1",
    "driveApiVersion": "v3",
    "defaultScopes": list(DEFAULT_SCOPES),
    "supportedItemKinds": [
        "text",
        "choice",
        "scale",
        "rating",
        "date",
        "time",
        "grid",
        "section",
        "text_block",
        "image",
        "video",
    ],
    "apiConstraints": {
        "fileUploadQuestion": (
            "Read-only in Google Forms API v1; file upload questions cannot be created "
            "or modified programmatically."
        ),
        "publishSettings": (
            "New forms created with unpublished=True require set_publish_settings before "
            "respondents can submit answers."
        ),
        "watchExpirationDays": 7,
    },
}


_P = ParamSpec("_P")
_R = TypeVar("_R")


def _register_tool(
    mcp: MCPServer,
) -> Callable[[Callable[_P, _R]], Callable[_P, _R]]:
    """Register a tool converting domain/validation errors into ``ToolError``."""

    def decorator(func: Callable[_P, _R]) -> Callable[_P, _R]:
        @wraps(func)
        def wrapper(*args: _P.args, **kwargs: _P.kwargs) -> _R:
            try:
                return func(*args, **kwargs)
            except (GoogleFormsMCPError, ValidationError, ValueError) as exc:
                raise ToolError(str(exc)) from exc

        return mcp.tool()(wrapper)

    return decorator


def create_server(
    *,
    forms_client: GoogleFormsClient | None = None,
    drive_client: GoogleDriveFormsClient | None = None,
    settings: Settings | None = None,
) -> MCPServer:
    """Create and configure the Google Forms ``MCPServer`` instance.

    Args:
        forms_client: Optional pre-built ``GoogleFormsClient`` (useful for testing).
        drive_client: Optional pre-built ``GoogleDriveFormsClient`` (useful for testing).
        settings: Optional pre-loaded ``Settings`` used when constructing default clients.

    Returns:
        Configured ``MCPServer`` with all tools and resources registered.
    """
    if forms_client is None or drive_client is None:
        active_settings = settings if settings is not None else load_settings()
        auth_manager = GoogleAuthManager(active_settings)
        if forms_client is None:
            forms_client = GoogleFormsClient(auth_manager.build_forms_service)
        if drive_client is None:
            drive_client = GoogleDriveFormsClient(auth_manager.build_drive_service)

    mcp = MCPServer(
        name="google-forms-mcp",
        version=__version__,
        instructions=_SERVER_INSTRUCTIONS,
    )
    tool = _register_tool(mcp)

    @mcp.resource("google-forms://capabilities", mime_type="application/json")
    def get_capabilities() -> str:
        """Return supported item kinds, API constraints, and default OAuth scopes."""
        return json.dumps(_CAPABILITIES_PAYLOAD, indent=2)

    # ------------------------------------------------------------------
    # 1. Form Lifecycle & Settings
    # ------------------------------------------------------------------

    @tool
    def create_form(
        title: str,
        document_title: str | None = None,
        description: str | None = None,
        unpublished: bool = False,
        is_quiz: bool | None = None,
        email_collection_type: EmailCollectionType | None = None,
        items: list[FormItemInput] | None = None,
    ) -> dict[str, Any]:
        """Create a new Google Form and optionally configure settings and initial items.

        Args:
            title: Visible title shown to respondents at the top of the form.
            document_title: Filename shown in Google Drive (defaults to ``title``).
            description: Optional form instructions or subtitle.
            unpublished: Create in unpublished state (requires ``set_publish_settings`` later).
            is_quiz: Enable quiz grading mode before adding graded items.
            email_collection_type: ``DO_NOT_COLLECT``, ``VERIFIED``, or ``RESPONDER_INPUT``.
            items: Optional ordered list of questions, sections, text blocks, or media.

        Returns:
            Created ``Form`` resource including ``formId``, ``responderUri``, and ``editUri``.
        """
        return forms_client.create_form(
            title=title,
            document_title=document_title,
            description=description,
            unpublished=unpublished,
            is_quiz=is_quiz,
            email_collection_type=email_collection_type,
            items=items,
        )

    @tool
    def get_form(form_id: str) -> dict[str, Any]:
        """Retrieve the full schema, settings, publish state, and items of a Google Form."""
        return forms_client.get_form(form_id)

    @tool
    def update_form_info(
        form_id: str,
        title: str | None = None,
        description: str | None = None,
        required_revision_id: str | None = None,
    ) -> dict[str, Any]:
        """Update the respondent-visible title and/or description of a form."""
        wc = (
            WriteControlInput(required_revision_id=required_revision_id)
            if required_revision_id is not None
            else None
        )
        return forms_client.update_form_info(
            form_id,
            title=title,
            description=description,
            write_control=wc,
        )

    @tool
    def update_form_settings(
        form_id: str,
        is_quiz: bool | None = None,
        email_collection_type: EmailCollectionType | None = None,
        required_revision_id: str | None = None,
    ) -> dict[str, Any]:
        """Update quiz mode and/or respondent email collection policy on a form."""
        wc = (
            WriteControlInput(required_revision_id=required_revision_id)
            if required_revision_id is not None
            else None
        )
        return forms_client.update_form_settings(
            form_id,
            is_quiz=is_quiz,
            email_collection_type=email_collection_type,
            write_control=wc,
        )

    @tool
    def set_publish_settings(
        form_id: str,
        is_published: bool,
        is_accepting_responses: bool,
    ) -> dict[str, Any]:
        """Publish, unpublish, or open/close response collection on a form."""
        payload = PublishSettingsInput(
            is_published=is_published,
            is_accepting_responses=is_accepting_responses,
        )
        return forms_client.set_publish_settings(form_id, payload)

    # ------------------------------------------------------------------
    # 2. Item & Question Creation (Batch + Dedicated Helpers)
    # ------------------------------------------------------------------

    @tool
    def add_questions(
        form_id: str,
        items: list[FormItemInput],
        start_index: int | None = None,
        include_form_in_response: bool = True,
    ) -> dict[str, Any]:
        """Add one or more questions, grids, sections, or media items in one batch."""
        return forms_client.add_items(
            form_id,
            items,
            start_index=start_index,
            include_form_in_response=include_form_in_response,
        )

    @tool
    def add_text_question(
        form_id: str,
        title: str,
        description: str | None = None,
        paragraph: bool = False,
        required: bool = False,
        image: ImageInput | None = None,
        grading: GradingInput | None = None,
        index: int | None = None,
    ) -> dict[str, Any]:
        """Add a short-answer or paragraph text question to a form."""
        item = TextQuestionItemInput(
            title=title,
            description=description,
            paragraph=paragraph,
            required=required,
            image=image,
            grading=grading,
        )
        return forms_client.add_items(form_id, [item], start_index=index)

    @tool
    def add_choice_question(
        form_id: str,
        title: str,
        choice_type: ChoiceType,
        options: list[ChoiceOptionInput],
        description: str | None = None,
        shuffle: bool = False,
        required: bool = False,
        image: ImageInput | None = None,
        grading: GradingInput | None = None,
        index: int | None = None,
    ) -> dict[str, Any]:
        """Add a RADIO, CHECKBOX, or DROP_DOWN choice question (supports 'Other' and branching)."""
        item = ChoiceQuestionItemInput(
            title=title,
            description=description,
            choice_type=choice_type,
            options=options,
            shuffle=shuffle,
            required=required,
            image=image,
            grading=grading,
        )
        return forms_client.add_items(form_id, [item], start_index=index)

    @tool
    def add_scale_question(
        form_id: str,
        title: str,
        low: int = 1,
        high: int = 5,
        low_label: str | None = None,
        high_label: str | None = None,
        description: str | None = None,
        required: bool = False,
        image: ImageInput | None = None,
        grading: GradingInput | None = None,
        index: int | None = None,
    ) -> dict[str, Any]:
        """Add a linear numeric scale question (low 0..1, high 2..10)."""
        item = ScaleQuestionItemInput(
            title=title,
            description=description,
            low=low,
            high=high,
            low_label=low_label,
            high_label=high_label,
            required=required,
            image=image,
            grading=grading,
        )
        return forms_client.add_items(form_id, [item], start_index=index)

    @tool
    def add_rating_question(
        form_id: str,
        title: str,
        icon_type: RatingIconType = "STAR",
        rating_scale_level: int = 5,
        description: str | None = None,
        required: bool = False,
        image: ImageInput | None = None,
        grading: GradingInput | None = None,
        index: int | None = None,
    ) -> dict[str, Any]:
        """Add an icon-based rating question (STAR, HEART, or THUMB_UP, 3..10 levels)."""
        item = RatingQuestionItemInput(
            title=title,
            description=description,
            icon_type=icon_type,
            rating_scale_level=rating_scale_level,
            required=required,
            image=image,
            grading=grading,
        )
        return forms_client.add_items(form_id, [item], start_index=index)

    @tool
    def add_date_question(
        form_id: str,
        title: str,
        include_year: bool = True,
        include_time: bool = False,
        description: str | None = None,
        required: bool = False,
        image: ImageInput | None = None,
        grading: GradingInput | None = None,
        index: int | None = None,
    ) -> dict[str, Any]:
        """Add a date question (optionally including year and/or time of day)."""
        item = DateQuestionItemInput(
            title=title,
            description=description,
            include_year=include_year,
            include_time=include_time,
            required=required,
            image=image,
            grading=grading,
        )
        return forms_client.add_items(form_id, [item], start_index=index)

    @tool
    def add_time_question(
        form_id: str,
        title: str,
        duration: bool = False,
        description: str | None = None,
        required: bool = False,
        image: ImageInput | None = None,
        grading: GradingInput | None = None,
        index: int | None = None,
    ) -> dict[str, Any]:
        """Add a time-of-day or elapsed duration question."""
        item = TimeQuestionItemInput(
            title=title,
            description=description,
            duration=duration,
            required=required,
            image=image,
            grading=grading,
        )
        return forms_client.add_items(form_id, [item], start_index=index)

    @tool
    def add_grid_question(
        form_id: str,
        title: str,
        columns: list[str],
        rows: list[GridRowInput],
        column_type: GridChoiceType = "RADIO",
        shuffle_questions: bool = False,
        description: str | None = None,
        image: ImageInput | None = None,
        index: int | None = None,
    ) -> dict[str, Any]:
        """Add a multiple-choice or checkbox grid matrix question."""
        item = GridQuestionItemInput(
            title=title,
            description=description,
            column_type=column_type,
            columns=columns,
            rows=rows,
            shuffle_questions=shuffle_questions,
            image=image,
        )
        return forms_client.add_items(form_id, [item], start_index=index)

    @tool
    def add_section(
        form_id: str,
        title: str,
        description: str | None = None,
        index: int | None = None,
    ) -> dict[str, Any]:
        """Add a section / page break divider to split a form into multiple pages."""
        item = SectionItemInput(title=title, description=description)
        return forms_client.add_items(form_id, [item], start_index=index)

    @tool
    def add_text_block(
        form_id: str,
        title: str,
        description: str | None = None,
        index: int | None = None,
    ) -> dict[str, Any]:
        """Add a non-interactive title and description block to a form."""
        item = TextBlockItemInput(title=title, description=description)
        return forms_client.add_items(form_id, [item], start_index=index)

    @tool
    def add_image_item(
        form_id: str,
        image: ImageInput,
        title: str = "",
        description: str | None = None,
        index: int | None = None,
    ) -> dict[str, Any]:
        """Add a standalone image item from a public HTTPS source URI."""
        item = ImageBlockItemInput(title=title, description=description, image=image)
        return forms_client.add_items(form_id, [item], start_index=index)

    @tool
    def add_video_item(
        form_id: str,
        video: VideoInput,
        title: str = "",
        description: str | None = None,
        caption: str | None = None,
        index: int | None = None,
    ) -> dict[str, Any]:
        """Add a standalone YouTube video item to a form."""
        item = VideoBlockItemInput(
            title=title,
            description=description,
            caption=caption,
            video=video,
        )
        return forms_client.add_items(form_id, [item], start_index=index)

    # ------------------------------------------------------------------
    # 3. Item Editing & Raw Batch Update
    # ------------------------------------------------------------------

    @tool
    def update_item(
        form_id: str,
        index: int,
        item: FormItemInput,
        update_mask: str = "*",
        required_revision_id: str | None = None,
    ) -> dict[str, Any]:
        """Update or replace an existing item at the specified zero-based index."""
        wc = (
            WriteControlInput(required_revision_id=required_revision_id)
            if required_revision_id is not None
            else None
        )
        return forms_client.update_item(
            form_id,
            index=index,
            item=item,
            update_mask=update_mask,
            write_control=wc,
        )

    @tool
    def move_item(
        form_id: str,
        original_index: int,
        new_index: int,
        required_revision_id: str | None = None,
    ) -> dict[str, Any]:
        """Move an item from ``original_index`` to ``new_index`` within a form."""
        wc = (
            WriteControlInput(required_revision_id=required_revision_id)
            if required_revision_id is not None
            else None
        )
        return forms_client.move_item(
            form_id,
            original_index=original_index,
            new_index=new_index,
            write_control=wc,
        )

    @tool
    def delete_item(
        form_id: str,
        index: int,
        required_revision_id: str | None = None,
    ) -> dict[str, Any]:
        """Remove the item at ``index`` from a form."""
        wc = (
            WriteControlInput(required_revision_id=required_revision_id)
            if required_revision_id is not None
            else None
        )
        return forms_client.delete_item(form_id, index=index, write_control=wc)

    @tool
    def batch_update_form(
        form_id: str,
        requests: list[dict[str, Any]],
        include_form_in_response: bool = True,
        write_control: WriteControlInput | None = None,
    ) -> dict[str, Any]:
        """Execute raw Google Forms API ``batchUpdate`` requests atomically."""
        return forms_client.batch_update(
            form_id,
            requests=requests,
            include_form_in_response=include_form_in_response,
            write_control=write_control,
        )

    # ------------------------------------------------------------------
    # 4. Responses & Analytics
    # ------------------------------------------------------------------

    @tool
    def list_responses(
        form_id: str,
        page_size: int | None = None,
        page_token: str | None = None,
        filter_expr: str | None = None,
        fetch_all: bool = False,
        include_question_titles: bool = True,
    ) -> dict[str, Any]:
        """List submitted responses with optional RFC3339 timestamp filter and pagination."""
        return forms_client.list_responses(
            form_id,
            page_size=page_size,
            page_token=page_token,
            filter_expr=filter_expr,
            fetch_all=fetch_all,
            include_question_titles=include_question_titles,
        )

    @tool
    def get_response(
        form_id: str,
        response_id: str,
        include_question_titles: bool = True,
    ) -> dict[str, Any]:
        """Retrieve a single form response by its ``responseId``."""
        return forms_client.get_response(
            form_id,
            response_id,
            include_question_titles=include_question_titles,
        )

    @tool
    def summarize_responses(
        form_id: str,
        filter_expr: str | None = None,
    ) -> dict[str, Any]:
        """Aggregate all form responses into per-question counts and quiz score metrics."""
        return forms_client.summarize_form_responses(form_id, filter_expr=filter_expr)

    # ------------------------------------------------------------------
    # 5. Watches (Cloud Pub/Sub Notifications)
    # ------------------------------------------------------------------

    @tool
    def create_watch(
        form_id: str,
        event_type: WatchEventType,
        topic_name: str,
        watch_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a 7-day Cloud Pub/Sub watch for ``SCHEMA`` or ``RESPONSES`` events."""
        watch_input = WatchCreateInput(
            event_type=event_type,
            topic_name=topic_name,
            watch_id=watch_id,
        )
        return forms_client.create_watch(form_id, watch_input)

    @tool
    def list_watches(form_id: str) -> dict[str, Any]:
        """List all Cloud Pub/Sub watches registered on a form."""
        return forms_client.list_watches(form_id)

    @tool
    def renew_watch(form_id: str, watch_id: str) -> dict[str, Any]:
        """Renew an expiring watch for another 7 days."""
        return forms_client.renew_watch(form_id, watch_id)

    @tool
    def delete_watch(form_id: str, watch_id: str) -> dict[str, Any]:
        """Delete a watch subscription from a form."""
        return forms_client.delete_watch(form_id, watch_id)

    # ------------------------------------------------------------------
    # 6. Google Drive Form Management
    # ------------------------------------------------------------------

    @tool
    def list_forms(
        query: str | None = None,
        page_size: int = 25,
        page_token: str | None = None,
        include_trashed: bool = False,
    ) -> dict[str, Any]:
        """List Google Forms files in Drive filtered by optional name substring."""
        return drive_client.list_forms(
            query=query,
            page_size=page_size,
            page_token=page_token,
            include_trashed=include_trashed,
        )

    @tool
    def copy_form(
        form_id: str,
        new_name: str,
        folder_id: str | None = None,
    ) -> dict[str, Any]:
        """Duplicate an existing Google Form (template cloning) in Drive."""
        return drive_client.copy_form(form_id, new_name=new_name, folder_id=folder_id)

    @tool
    def rename_form_document(form_id: str, document_title: str) -> dict[str, Any]:
        """Rename a form's Google Drive document title (``documentTitle``)."""
        return drive_client.rename_form_document(form_id, document_title=document_title)

    @tool
    def move_form_to_folder(form_id: str, folder_id: str) -> dict[str, Any]:
        """Move a Google Form file to a target Google Drive folder."""
        return drive_client.move_form_to_folder(form_id, folder_id=folder_id)

    @tool
    def share_form(
        form_id: str,
        role: ShareRole,
        share_type: ShareType,
        email_address: str | None = None,
        domain: str | None = None,
        send_notification_email: bool = False,
    ) -> dict[str, Any]:
        """Share a Google Form in Drive with a user, group, domain, or anyone."""
        return drive_client.share_form(
            form_id,
            role=role,
            share_type=share_type,
            email_address=email_address,
            domain=domain,
            send_notification_email=send_notification_email,
        )

    @tool
    def delete_form(form_id: str, permanent: bool = False) -> dict[str, Any]:
        """Move a form to Google Drive trash (default) or permanently delete it."""
        return drive_client.delete_form(form_id, permanent=permanent)

    return mcp
