"""Integration tests for ``MCPServer`` tool registration, schemas, and invocation."""

import json

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from google_forms_mcp.drive_client import GoogleDriveFormsClient
from google_forms_mcp.forms_client import GoogleFormsClient
from google_forms_mcp.server import create_server

EXPECTED_TOOLS = {
    "create_form",
    "get_form",
    "update_form_info",
    "update_form_settings",
    "set_publish_settings",
    "add_questions",
    "add_text_question",
    "add_choice_question",
    "add_scale_question",
    "add_rating_question",
    "add_date_question",
    "add_time_question",
    "add_grid_question",
    "add_section",
    "add_text_block",
    "add_image_item",
    "add_video_item",
    "update_item",
    "move_item",
    "delete_item",
    "batch_update_form",
    "list_responses",
    "get_response",
    "summarize_responses",
    "create_watch",
    "list_watches",
    "renew_watch",
    "delete_watch",
    "list_forms",
    "copy_form",
    "rename_form_document",
    "move_form_to_folder",
    "share_form",
    "delete_form",
}


def test_server_registers_all_tools_and_capabilities_resource(
    forms_client: GoogleFormsClient,
    drive_client: GoogleDriveFormsClient,
) -> None:
    import asyncio

    server = create_server(forms_client=forms_client, drive_client=drive_client)

    async def inspect() -> tuple[set[str], dict[str, object]]:
        tools = await server.list_tools()
        resources = await server.read_resource("google-forms://capabilities")
        caps = json.loads(resources[0].content)
        return {tool.name for tool in tools}, caps

    tool_names, caps = asyncio.run(inspect())
    assert tool_names == EXPECTED_TOOLS
    assert caps["formsApiVersion"] == "v1"
    assert len(caps["supportedItemKinds"]) == 11


def test_server_executes_tools_end_to_end(
    forms_client: GoogleFormsClient,
    drive_client: GoogleDriveFormsClient,
) -> None:
    import asyncio

    server = create_server(forms_client=forms_client, drive_client=drive_client)

    async def run_flow() -> None:
        res_create = await server.call_tool(
            "create_form",
            {
                "title": "Onboarding Survey",
                "description": "Tell us about your setup",
                "unpublished": True,
                "is_quiz": False,
                "items": [
                    {"kind": "text", "title": "Role", "paragraph": False, "required": True},
                    {"kind": "rating", "title": "Experience", "icon_type": "STAR"},
                ],
            },
        )
        assert res_create.is_error is False
        assert res_create.structured_content is not None
        assert res_create.structured_content["formId"] == "form-123"
        assert len(res_create.structured_content["items"]) == 2

        res_choice = await server.call_tool(
            "add_choice_question",
            {
                "form_id": "form-123",
                "title": "Preferred OS",
                "choice_type": "RADIO",
                "options": [{"value": "Windows"}, {"value": "Linux"}, {"is_other": True}],
            },
        )
        assert res_choice.is_error is False
        assert len(res_choice.structured_content["form"]["items"]) == 3

        res_grid = await server.call_tool(
            "add_grid_question",
            {
                "form_id": "form-123",
                "title": "Tool Ratings",
                "columns": ["Poor", "Great"],
                "rows": [{"title": "CLI", "required": True}],
            },
        )
        assert res_grid.is_error is False
        assert len(res_grid.structured_content["form"]["items"]) == 4

        res_pub = await server.call_tool(
            "set_publish_settings",
            {
                "form_id": "form-123",
                "is_published": True,
                "is_accepting_responses": True,
            },
        )
        assert res_pub.is_error is False
        assert res_pub.structured_content["publishSettings"]["publishState"]["isPublished"] is True

        res_summary = await server.call_tool("summarize_responses", {"form_id": "form-123"})
        assert res_summary.is_error is False
        assert res_summary.structured_content["totalResponses"] == 2

        res_drive = await server.call_tool("list_forms", {"query": "Sample"})
        assert res_drive.is_error is False
        assert len(res_drive.structured_content["files"]) == 1

    asyncio.run(run_flow())


def test_server_tool_returns_error_result_on_invalid_input(
    forms_client: GoogleFormsClient,
    drive_client: GoogleDriveFormsClient,
) -> None:
    import asyncio

    server = create_server(forms_client=forms_client, drive_client=drive_client)

    async def run_bad() -> None:
        with pytest.raises(ToolError, match="is_accepting_responses=True"):
            await server.call_tool(
                "set_publish_settings",
                {
                    "form_id": "form-123",
                    "is_published": False,
                    "is_accepting_responses": True,
                },
            )

    asyncio.run(run_bad())
