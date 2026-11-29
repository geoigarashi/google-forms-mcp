# API Reference

`google-forms-mcp` exposes **34 MCP tools** and **1 MCP resource** over `stdio` JSON-RPC using the official `mcp` (`MCPServer`) SDK. It wraps **Google Forms API v1** and **Google Drive API v3** (`drive.file` scope).

---

## Authentication and Default Scopes

All tools require a valid OAuth 2.0 user token generated via `python -m google_forms_mcp --auth`. Default scopes:

- `https://www.googleapis.com/auth/forms.body` (read and edit forms)
- `https://www.googleapis.com/auth/forms.responses.readonly` (read form responses)
- `https://www.googleapis.com/auth/drive.file` (list, copy, rename, move, share, and delete forms created or opened by this app)

---

## MCP Resource

### `google-forms://capabilities`
Returns a JSON object describing:
- `server` (`google-forms-mcp`) and `version`
- `formsApiVersion` (`v1`) and `driveApiVersion` (`v3`)
- `defaultScopes`
- Supported item `kinds` (`text`, `choice`, `scale`, `rating`, `date`, `time`, `grid`, `section`, `text_block`, `image`, `video`) and API constraints.

---

## Form Lifecycle and Settings

### `create_form`
Create a new Google Form and optionally configure settings and initial items.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `title` | `string` | Yes | | Visible title shown to respondents. |
| `document_title` | `string \| null` | No | `null` | Filename in Google Drive (defaults to `title`). |
| `description` | `string \| null` | No | `null` | Form instructions or subtitle. |
| `unpublished` | `boolean` | No | `false` | Create in unpublished state (requires `set_publish_settings` later). |
| `is_quiz` | `boolean \| null` | No | `null` | Enable quiz grading mode before adding graded items. |
| `email_collection_type` | `string \| null` | No | `null` | `DO_NOT_COLLECT`, `VERIFIED`, or `RESPONDER_INPUT`. |
| `items` | `array \| null` | No | `null` | Ordered list of items (`FormItemInput` objects). |

Returns the created `Form` resource including `formId`, `responderUri`, and `editUri`.

### `get_form`
Retrieve the full schema, settings, publish state, and items of a Google Form.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |

### `update_form_info`
Update the respondent-visible title and/or description of a form.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `title` | `string \| null` | No | `null` | New visible title. |
| `description` | `string \| null` | No | `null` | New description. |
| `required_revision_id` | `string \| null` | No | `null` | Optimistic concurrency revision ID. |

### `update_form_settings`
Update quiz mode and/or respondent email collection policy on a form.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `is_quiz` | `boolean \| null` | No | `null` | Enable or disable quiz mode. |
| `email_collection_type` | `string \| null` | No | `null` | `DO_NOT_COLLECT`, `VERIFIED`, or `RESPONDER_INPUT`. |
| `required_revision_id` | `string \| null` | No | `null` | Optimistic concurrency revision ID. |

### `set_publish_settings`
Publish, unpublish, or open/close response collection on a form.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `is_published` | `boolean` | Yes | | Whether the form is published. |
| `is_accepting_responses` | `boolean` | Yes | | Whether respondents can submit answers. |

---

## Question and Item Creation

### `add_questions`
Add one or more questions, grids, sections, or media items in a single atomic batch.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `items` | `array` | Yes | | List of items discriminated by `kind` (`text`, `choice`, `scale`, `rating`, `date`, `time`, `grid`, `section`, `text_block`, `image`, `video`). |
| `start_index` | `integer \| null` | No | `null` | Zero-based insertion index (appends to end if omitted). |
| `include_form_in_response` | `boolean` | No | `true` | Return updated `Form` in the response. |

### `add_text_question`
Add a short-answer or paragraph text question.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `title` | `string` | Yes | | Question prompt. |
| `description` | `string \| null` | No | `null` | Helper text. |
| `paragraph` | `boolean` | No | `false` | `false` for short answer, `true` for paragraph. |
| `required` | `boolean` | No | `false` | Require an answer before submission. |
| `image` | `object \| null` | No | `null` | Optional `ImageInput` (`source_uri`, `alt_text`, `width`, `alignment`). |
| `grading` | `object \| null` | No | `null` | Optional `GradingInput` (`point_value`, `correct_answers`, `when_right`, `when_wrong`). |
| `index` | `integer \| null` | No | `null` | Zero-based insertion index. |

### `add_choice_question`
Add a `RADIO`, `CHECKBOX`, or `DROP_DOWN` choice question. Supports `"Other"` (`is_other`) and conditional section navigation (`go_to_action` or `go_to_section_id`).

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `title` | `string` | Yes | | Question prompt. |
| `choice_type` | `string` | Yes | | `RADIO`, `CHECKBOX`, or `DROP_DOWN`. |
| `options` | `array` | Yes | | List of `ChoiceOptionInput` (`value`, `is_other`, `image`, `go_to_action`, `go_to_section_id`). |
| `description` | `string \| null` | No | `null` | Helper text. |
| `shuffle` | `boolean` | No | `false` | Randomize option order. |
| `required` | `boolean` | No | `false` | Require an answer. |
| `image` | `object \| null` | No | `null` | Optional `ImageInput`. |
| `grading` | `object \| null` | No | `null` | Optional `GradingInput`. |
| `index` | `integer \| null` | No | `null` | Zero-based insertion index. |

### `add_scale_question`
Add a linear numeric scale question.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `title` | `string` | Yes | | Question prompt. |
| `low` | `integer` | No | `1` | Minimum value (`0` or `1`). |
| `high` | `integer` | No | `5` | Maximum value (`2` through `10`). |
| `low_label` | `string \| null` | No | `null` | Label for the minimum value. |
| `high_label` | `string \| null` | No | `null` | Label for the maximum value. |
| `description` | `string \| null` | No | `null` | Helper text. |
| `required` | `boolean` | No | `false` | Require an answer. |
| `image` | `object \| null` | No | `null` | Optional `ImageInput`. |
| `grading` | `object \| null` | No | `null` | Optional `GradingInput`. |
| `index` | `integer \| null` | No | `null` | Zero-based insertion index. |

### `add_rating_question`
Add an icon-based rating question.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `title` | `string` | Yes | | Question prompt. |
| `icon_type` | `string` | No | `"STAR"` | `STAR`, `HEART`, or `THUMB_UP`. |
| `rating_scale_level` | `integer` | No | `5` | Number of levels (`3` through `10`). |
| `description` | `string \| null` | No | `null` | Helper text. |
| `required` | `boolean` | No | `false` | Require an answer. |
| `image` | `object \| null` | No | `null` | Optional `ImageInput`. |
| `grading` | `object \| null` | No | `null` | Optional `GradingInput`. |
| `index` | `integer \| null` | No | `null` | Zero-based insertion index. |

### `add_date_question`
Add a date question.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `title` | `string` | Yes | | Question prompt. |
| `include_year` | `boolean` | No | `true` | Include year input. |
| `include_time` | `boolean` | No | `false` | Include time-of-day input. |
| `description` | `string \| null` | No | `null` | Helper text. |
| `required` | `boolean` | No | `false` | Require an answer. |
| `image` | `object \| null` | No | `null` | Optional `ImageInput`. |
| `grading` | `object \| null` | No | `null` | Optional `GradingInput`. |
| `index` | `integer \| null` | No | `null` | Zero-based insertion index. |

### `add_time_question`
Add a time-of-day or elapsed duration question.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `title` | `string` | Yes | | Question prompt. |
| `duration` | `boolean` | No | `false` | `false` for time of day, `true` for elapsed duration. |
| `description` | `string \| null` | No | `null` | Helper text. |
| `required` | `boolean` | No | `false` | Require an answer. |
| `image` | `object \| null` | No | `null` | Optional `ImageInput`. |
| `grading` | `object \| null` | No | `null` | Optional `GradingInput`. |
| `index` | `integer \| null` | No | `null` | Zero-based insertion index. |

### `add_grid_question`
Add a multiple-choice or checkbox grid matrix question.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `title` | `string` | Yes | | Grid prompt. |
| `columns` | `array` | Yes | | List of column labels (`string`). |
| `rows` | `array` | Yes | | List of `GridRowInput` (`title`, `required`, `grading`). |
| `column_type` | `string` | No | `"RADIO"` | `RADIO` or `CHECKBOX`. |
| `shuffle_questions` | `boolean` | No | `false` | Shuffle row order. |
| `description` | `string \| null` | No | `null` | Helper text. |
| `image` | `object \| null` | No | `null` | Optional `ImageInput`. |
| `index` | `integer \| null` | No | `null` | Zero-based insertion index. |

### `add_section`
Add a section / page break divider to split a form into multiple pages.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `title` | `string` | Yes | | Section heading. |
| `description` | `string \| null` | No | `null` | Section description. |
| `index` | `integer \| null` | No | `null` | Zero-based insertion index. |

### `add_text_block`
Add a non-interactive title and description block.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `title` | `string` | Yes | | Block title. |
| `description` | `string \| null` | No | `null` | Block body text. |
| `index` | `integer \| null` | No | `null` | Zero-based insertion index. |

### `add_image_item`
Add a standalone image item from a public HTTPS URI.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `image` | `object` | Yes | | `ImageInput` (`source_uri` HTTPS URL, optional `alt_text`, `width` 1..740, `alignment`). |
| `title` | `string` | No | `""` | Optional title above the image. |
| `description` | `string \| null` | No | `null` | Optional description. |
| `index` | `integer \| null` | No | `null` | Zero-based insertion index. |

### `add_video_item`
Add a standalone YouTube video item.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `video` | `object` | Yes | | `VideoInput` (`youtube_uri`, optional `width` 1..740, `alignment`). |
| `title` | `string` | No | `""` | Optional title above the video. |
| `description` | `string \| null` | No | `null` | Optional description. |
| `caption` | `string \| null` | No | `null` | Video caption. |
| `index` | `integer \| null` | No | `null` | Zero-based insertion index. |

---

## Item Editing and Raw Batch

### `update_item`
Update or replace an existing item at a zero-based index.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `index` | `integer` | Yes | | Zero-based item index. |
| `item` | `object` | Yes | | Replacement `FormItemInput` object. |
| `update_mask` | `string` | No | `"*"` | Field mask for partial updates (`"*"` replaces the item). |
| `required_revision_id` | `string \| null` | No | `null` | Optimistic concurrency revision ID. |

### `move_item`
Move an item from `original_index` to `new_index`.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `original_index` | `integer` | Yes | | Current zero-based index. |
| `new_index` | `integer` | Yes | | Destination zero-based index. |
| `required_revision_id` | `string \| null` | No | `null` | Optimistic concurrency revision ID. |

### `delete_item`
Remove the item at `index` from a form.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `index` | `integer` | Yes | | Zero-based index to delete. |
| `required_revision_id` | `string \| null` | No | `null` | Optimistic concurrency revision ID. |

### `batch_update_form`
Execute raw Google Forms API `batchUpdate` requests atomically.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `requests` | `array` | Yes | | List of raw Google Forms API v1 `Request` objects. |
| `include_form_in_response` | `boolean` | No | `true` | Return updated `Form` resource. |
| `write_control` | `object \| null` | No | `null` | Optional `WriteControlInput` (`required_revision_id` or `target_revision_id`). |

---

## Responses and Analytics

### `list_responses`
List submitted responses with optional RFC3339 timestamp filter and pagination.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `page_size` | `integer \| null` | No | `null` | Maximum responses per page. |
| `page_token` | `string \| null` | No | `null` | Pagination cursor from previous call. |
| `filter_expr` | `string \| null` | No | `null` | Filter expression, e.g. `timestamp >= 2026-01-01T00:00:00Z`. |
| `fetch_all` | `boolean` | No | `false` | Automatically follow `nextPageToken` until all pages are fetched. |
| `include_question_titles` | `boolean` | No | `true` | Enrich answers with question titles from `get_form`. |

### `get_response`
Retrieve a single form response by `response_id`.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `response_id` | `string` | Yes | | Target response ID. |
| `include_question_titles` | `boolean` | No | `true` | Enrich answers with question titles. |

### `summarize_responses`
Aggregate all form responses locally into per-question counts and quiz score metrics.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `filter_expr` | `string \| null` | No | `null` | Optional RFC3339 timestamp filter expression. |

---

## Cloud Pub/Sub Watches

### `create_watch`
Create a 7-day Cloud Pub/Sub watch for `SCHEMA` or `RESPONSES` events.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `event_type` | `string` | Yes | | `SCHEMA` or `RESPONSES`. |
| `topic_name` | `string` | Yes | | Full Pub/Sub topic name (`projects/<project>/topics/<topic>`). |
| `watch_id` | `string \| null` | No | `null` | Optional custom watch ID. |

### `list_watches`
List all Cloud Pub/Sub watches registered on a form.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |

### `renew_watch`
Renew an expiring watch for another 7 days.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `watch_id` | `string` | Yes | | Watch ID to renew. |

### `delete_watch`
Delete a watch subscription from a form.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `watch_id` | `string` | Yes | | Watch ID to delete. |

---

## Google Drive Form Management

### `list_forms`
List Google Forms files in Drive filtered by optional name substring.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `query` | `string \| null` | No | `null` | Substring filter matched against file name. |
| `page_size` | `integer` | No | `25` | Maximum files per page. |
| `page_token` | `string \| null` | No | `null` | Pagination cursor. |
| `include_trashed` | `boolean` | No | `false` | Include trashed form files. |

### `copy_form`
Duplicate an existing Google Form in Drive.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Source form ID. |
| `new_name` | `string` | Yes | | Drive filename for the copy. |
| `folder_id` | `string \| null` | No | `null` | Optional destination Drive folder ID. |

### `rename_form_document`
Rename a form's Google Drive document title (`documentTitle`).

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `document_title` | `string` | Yes | | New Drive filename. |

### `move_form_to_folder`
Move a Google Form file to a target Google Drive folder.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `folder_id` | `string` | Yes | | Destination Drive folder ID. |

### `share_form`
Share a Google Form in Drive with a user, group, domain, or anyone.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `role` | `string` | Yes | | `reader`, `commenter`, or `writer`. |
| `share_type` | `string` | Yes | | `user`, `group`, `domain`, or `anyone`. |
| `email_address` | `string \| null` | No | `null` | Required when `share_type` is `user` or `group`. |
| `domain` | `string \| null` | No | `null` | Required when `share_type` is `domain`. |
| `send_notification_email` | `boolean` | No | `false` | Send sharing notification email. |

### `delete_form`
Move a form to Google Drive trash (`permanent=false`) or permanently delete it (`permanent=true`).

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `form_id` | `string` | Yes | | Target form ID. |
| `permanent` | `boolean` | No | `false` | Bypass trash and delete permanently. |

---

## Error Hierarchy and Constraints

All domain and API failures inherit from `GoogleFormsMCPError` and surface as MCP `ToolError` responses:

| Exception | Cause |
| :--- | :--- |
| `ConfigurationError` | Invalid environment variable or `.env` setting (port, scopes, log level). |
| `AuthenticationError` | Missing, corrupted, or expired OAuth token that cannot refresh non-interactively. |
| `FormValidationError` | Invalid tool input or schema violation (e.g., scale bounds, invalid choice combination). |
| `FormsAPIError` | HTTP error from Google Forms API v1 (`status_code`, `reason`, `details`). |
| `DriveAPIError` | HTTP error from Google Drive API v3 (`status_code`, `reason`, `details`). |

### Google Forms API v1 Constraints
- **File upload questions (`fileUploadQuestion`):** Read-only in Google Forms API v1. They cannot be created or modified programmatically.
- **Unpublished forms:** Forms created with `unpublished=true` do not accept responses until `set_publish_settings(is_published=true, is_accepting_responses=true)` is called.
- **Media items:** Standalone and option images require a public `https://` URI (`width` between `1` and `740`). Videos require a YouTube URI.
- **Watches:** Cloud Pub/Sub watches expire after 7 days unless renewed with `renew_watch`.
