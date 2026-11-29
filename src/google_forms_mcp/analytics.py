"""Local response enrichment and summary statistics for Google Forms."""

from collections import Counter
from typing import Any


def _detect_question_kind(question: dict[str, Any]) -> str:
    """Identify the question subtype key present on a Forms API ``Question`` dict."""
    for key in (
        "choiceQuestion",
        "textQuestion",
        "scaleQuestion",
        "ratingQuestion",
        "dateQuestion",
        "timeQuestion",
        "fileUploadQuestion",
        "rowQuestion",
    ):
        if key in question:
            return key
    return "unknown"


def extract_question_map(form: dict[str, Any]) -> dict[str, dict[str, str]]:
    """Map every ``questionId`` in a form to its readable title and item metadata.

    Args:
        form: Google Forms API ``Form`` resource dictionary.

    Returns:
        Mapping of ``question_id -> {"title": ..., "item_id": ..., "question_kind": ...}``.
    """
    mapping: dict[str, dict[str, str]] = {}
    for item in form.get("items", []):
        item_id = str(item.get("itemId", ""))
        item_title = str(item.get("title", "")).strip()

        question_item = item.get("questionItem")
        if isinstance(question_item, dict):
            question = question_item.get("question", {})
            q_id = question.get("questionId")
            if q_id:
                mapping[str(q_id)] = {
                    "title": item_title or f"Question {q_id}",
                    "item_id": item_id,
                    "question_kind": _detect_question_kind(question),
                }

        group_item = item.get("questionGroupItem")
        if isinstance(group_item, dict):
            for question in group_item.get("questions", []):
                q_id = question.get("questionId")
                if not q_id:
                    continue
                row_title = str(question.get("rowQuestion", {}).get("title", "")).strip()
                combined = (
                    f"{item_title} — {row_title}"
                    if item_title and row_title
                    else (row_title or item_title or f"Question {q_id}")
                )
                mapping[str(q_id)] = {
                    "title": combined,
                    "item_id": item_id,
                    "question_kind": "rowQuestion",
                }

    return mapping


def _extract_answer_values(answer: dict[str, Any]) -> list[str]:
    """Extract human-readable answer values from an API ``Answer`` entry."""
    text_answers = answer.get("textAnswers", {}).get("answers", [])
    if text_answers:
        return [str(entry.get("value", "")) for entry in text_answers]

    file_answers = answer.get("fileUploadAnswers", {}).get("answers", [])
    if file_answers:
        return [
            f"{entry.get('fileName', 'file')} ({entry.get('fileId', '')})" for entry in file_answers
        ]
    return []


def enrich_response(
    response: dict[str, Any],
    question_map: dict[str, dict[str, str]],
) -> dict[str, Any]:
    """Attach question titles and extracted value lists to a form response.

    Args:
        response: Raw ``FormResponse`` dictionary from the Forms API.
        question_map: Lookup produced by ``extract_question_map``.

    Returns:
        Copy of ``response`` augmented with ``readableAnswers``.
    """
    readable: list[dict[str, Any]] = []
    raw_answers = response.get("answers", {})
    for q_id, answer_obj in raw_answers.items():
        meta = question_map.get(q_id, {})
        entry: dict[str, Any] = {
            "questionId": q_id,
            "questionTitle": meta.get("title", q_id),
            "questionKind": meta.get("question_kind", "unknown"),
            "values": _extract_answer_values(answer_obj),
        }
        if "grade" in answer_obj:
            entry["grade"] = answer_obj["grade"]
        readable.append(entry)

    return {**response, "readableAnswers": readable}


def summarize_responses(
    form: dict[str, Any],
    responses: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute aggregate statistics and per-question answer distributions.

    Args:
        form: Google Forms API ``Form`` dictionary.
        responses: List of ``FormResponse`` dictionaries.

    Returns:
        Structured summary dictionary containing response counts, timestamp bounds,
        quiz score metrics (when graded responses exist), and per-question breakdowns.
    """
    question_map = extract_question_map(form)
    submission_times = [
        str(resp["lastSubmittedTime"]) for resp in responses if resp.get("lastSubmittedTime")
    ]
    scores = [float(resp["totalScore"]) for resp in responses if resp.get("totalScore") is not None]

    value_counters: dict[str, Counter[str]] = {q_id: Counter() for q_id in question_map}
    respondent_counts: dict[str, int] = {q_id: 0 for q_id in question_map}

    for response in responses:
        for q_id, answer_obj in response.get("answers", {}).items():
            values = _extract_answer_values(answer_obj)
            if q_id not in value_counters:
                value_counters[q_id] = Counter()
                respondent_counts[q_id] = 0
            if values:
                respondent_counts[q_id] += 1
                value_counters[q_id].update(values)

    question_summaries: list[dict[str, Any]] = []
    for q_id, counter in value_counters.items():
        meta = question_map.get(q_id, {})
        question_summaries.append(
            {
                "questionId": q_id,
                "questionTitle": meta.get("title", q_id),
                "questionKind": meta.get("question_kind", "unknown"),
                "responseCount": respondent_counts[q_id],
                "valueCounts": dict(counter.most_common()),
            }
        )

    quiz_summary: dict[str, float | int] | None = None
    if scores:
        quiz_summary = {
            "gradedCount": len(scores),
            "minScore": min(scores),
            "maxScore": max(scores),
            "meanScore": round(sum(scores) / len(scores), 4),
        }

    return {
        "formId": form.get("formId", ""),
        "title": form.get("info", {}).get("title", ""),
        "totalResponses": len(responses),
        "firstSubmissionTime": min(submission_times) if submission_times else None,
        "lastSubmissionTime": max(submission_times) if submission_times else None,
        "quizSummary": quiz_summary,
        "questions": question_summaries,
    }
