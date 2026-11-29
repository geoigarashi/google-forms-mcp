# Examples

These examples show how to prompt an AI assistant connected to `google-forms-mcp` and what the underlying tool payloads look like.

## 1. Create a Feedback Survey in One Call

**Prompt:**
> Create a new Google Form titled "Workshop Feedback" with three questions: a required short-answer Name field, a 1 to 5 rating scale for overall quality, and an optional paragraph box for comments.

**Underlying `create_form` payload:**

```json
{
  "title": "Workshop Feedback",
  "description": "Tell us how the session went.",
  "items": [
    {
      "kind": "text",
      "title": "Your Name",
      "paragraph": false,
      "required": true
    },
    {
      "kind": "scale",
      "title": "Overall session quality",
      "low": 1,
      "high": 5,
      "low_label": "Poor",
      "high_label": "Excellent",
      "required": true
    },
    {
      "kind": "text",
      "title": "Additional comments",
      "paragraph": true,
      "required": false
    }
  ]
}
```

---

## 2. Create a Graded Quiz

Set `is_quiz=true` when calling `create_form` (or via `update_form_settings` before adding graded items).

**Prompt:**
> Create a quiz called "Python Basics Check" with one multiple-choice question worth 10 points: "Which keyword defines a function in Python?" with options `func`, `def` (correct), `fn`, and `lambda`.

**Underlying `create_form` payload:**

```json
{
  "title": "Python Basics Check",
  "is_quiz": true,
  "email_collection_type": "VERIFIED",
  "items": [
    {
      "kind": "choice",
      "title": "Which keyword defines a function in Python?",
      "choice_type": "RADIO",
      "required": true,
      "options": [
        { "value": "func" },
        { "value": "def" },
        { "value": "fn" },
        { "value": "lambda" }
      ],
      "grading": {
        "point_value": 10,
        "correct_answers": ["def"],
        "when_right": "Correct. Functions are defined with def.",
        "when_wrong": "In Python, use the def keyword."
      }
    }
  ]
}
```

---

## 3. Conditional Section Branching

To branch based on an answer, create the target sections first (so Google Forms assigns each section an `itemId`), read those `itemId` values with `get_form`, and then add a `RADIO` or `DROP_DOWN` question referencing `go_to_section_id` or `go_to_action`.

**Example workflow:**
1. Call `add_section(form_id=..., title="Support Details")` and note its returned `itemId` (for example, `"1a2b3c4d"`).
2. Call `add_choice_question` with:

```json
{
  "form_id": "<form_id>",
  "title": "Do you need follow-up support?",
  "choice_type": "RADIO",
  "required": true,
  "options": [
    { "value": "Yes", "go_to_section_id": "1a2b3c4d" },
    { "value": "No", "go_to_action": "SUBMIT_FORM" }
  ]
}
```

Supported `go_to_action` values: `NEXT_SECTION`, `RESTART_FORM`, `SUBMIT_FORM`.

---

## 4. Read and Summarize Responses

**Prompt:**
> List all responses submitted since November 1, 2026 for form `<form_id>` and give me a summary of the answers.

**Tools called:**
1. `list_responses(form_id="<form_id>", filter_expr="timestamp >= 2026-11-01T00:00:00Z", fetch_all=true)`
2. `summarize_responses(form_id="<form_id>", filter_expr="timestamp >= 2026-11-01T00:00:00Z")`

---

## 5. Manage Forms in Google Drive

**Prompt:**
> Find my form named "Workshop Feedback", make a copy called "Workshop Feedback - December", move the copy to folder `<folder_id>`, and share it as a reader with `teammate@example.com`.

**Tools called:**
1. `list_forms(query="Workshop Feedback")`
2. `copy_form(form_id="<source_id>", new_name="Workshop Feedback - December", folder_id="<folder_id>")`
3. `share_form(form_id="<new_id>", role="reader", share_type="user", email_address="teammate@example.com", send_notification_email=true)`

---

## 6. Cloud Pub/Sub Watches

If you have a Google Cloud Pub/Sub topic configured with Forms API publish permissions, you can subscribe to schema or response events (7-day TTL):

```json
{
  "form_id": "<form_id>",
  "event_type": "RESPONSES",
  "topic_name": "projects/my-gcp-project/topics/forms-events"
}
```

Use `renew_watch` before expiration to extend the watch for another 7 days.
