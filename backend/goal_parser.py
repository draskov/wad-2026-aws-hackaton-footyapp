from __future__ import annotations

from datetime import datetime
from typing import Any

from backend.bedrock_client import extract_json
from backend.models import MatchSession


FORMATS = ["5v5", "6v6", "7v7"]
REQUIRED_CLARIFICATIONS = {
    "preferredDate",
    "preferredTimeAfter",
    "formatsAllowed",
    "budgetPerPlayer",
}

GOAL_SYSTEM_PROMPT = (
    "You extract football match planning constraints. Return only compact JSON. "
    "Do not include markdown, prose, or explanations."
)


def apply_goal_constraints(session: MatchSession) -> None:
    extracted = _extract_with_ai(session.goal)
    provided_constraints = _provided_constraint_keys(extracted)

    session.preferred_date = extracted.get("preferredDate") or session.preferred_date
    session.preferred_time_after = extracted.get("preferredTimeAfter") or session.preferred_time_after
    session.formats_allowed = extracted.get("formatsAllowed") or session.formats_allowed
    session.budget_per_player = extracted.get("budgetPerPlayer") or session.budget_per_player
    session.group_name = extracted.get("groupName") or session.group_name
    session.surface_preference = extracted.get("surfacePreference") or session.surface_preference
    session.provided_constraints = sorted(set(session.provided_constraints) | provided_constraints)
    session.clarification_questions = _build_clarification_questions(session.provided_constraints)


def apply_clarification_answers(session: MatchSession, answers: dict[str, Any]) -> None:
    notes: list[str] = []

    format_answer = str(answers.get("formatsAllowed", "")).strip()
    if format_answer:
        if format_answer == "Flexible":
            session.formats_allowed = FORMATS.copy()
            notes.append("Format: flexible between 5v5, 6v6, and 7v7")
        elif format_answer in FORMATS:
            session.formats_allowed = [format_answer]
            notes.append(f"Format: {format_answer}")
        session.provided_constraints.append("formatsAllowed")

    budget_answer = answers.get("budgetPerPlayer")
    if budget_answer not in (None, ""):
        try:
            session.budget_per_player = int(budget_answer)
            session.provided_constraints.append("budgetPerPlayer")
            notes.append(f"Venue budget: EUR {session.budget_per_player} per player")
        except (TypeError, ValueError):
            pass

    date_answer = str(answers.get("preferredDate", "")).strip()
    if date_answer:
        session.preferred_date = date_answer
        session.provided_constraints.append("preferredDate")
        notes.append(f"Date: {date_answer}")

    time_answer = _interpret_time(str(answers.get("preferredTimeAfter", "")))
    if time_answer:
        session.preferred_time_after = time_answer
        session.provided_constraints.append("preferredTimeAfter")
        notes.append(f"After: {time_answer}")

    # Free-text answer: let Bedrock read it and fill whatever it can.
    free_text = str(answers.get("freeText", "")).strip()
    if free_text:
        extracted = _extract_with_ai(free_text)
        if extracted.get("preferredDate"):
            session.preferred_date = extracted["preferredDate"]
            session.provided_constraints.append("preferredDate")
        if extracted.get("preferredTimeAfter"):
            session.preferred_time_after = extracted["preferredTimeAfter"]
            session.provided_constraints.append("preferredTimeAfter")
        if extracted.get("formatsAllowed"):
            session.formats_allowed = extracted["formatsAllowed"]
            session.provided_constraints.append("formatsAllowed")
        if extracted.get("budgetPerPlayer"):
            session.budget_per_player = extracted["budgetPerPlayer"]
            session.provided_constraints.append("budgetPerPlayer")
        if extracted.get("groupName"):
            session.group_name = extracted["groupName"]
        notes.append(free_text)

    if notes:
        session.goal = f"{session.goal}\nClarifications: {'; '.join(notes)}."

    session.provided_constraints = sorted(set(session.provided_constraints))
    session.clarification_questions = _build_clarification_questions(session.provided_constraints)


def _extract_with_ai(goal: str) -> dict[str, Any]:
    current_date = datetime.now().date().isoformat()
    payload = extract_json(
        GOAL_SYSTEM_PROMPT,
        (
            "Extract constraints from the user goal into this JSON schema:\n"
            "{\n"
            '  "preferredDate": string|null, // preserve relative phrases like "Next Friday" or "This Friday"\n'
            '  "preferredTimeAfter": "HH:MM"|null,\n'
            '  "formatsAllowed": ["5v5"|"6v6"|"7v7"]|null,\n'
            '  "budgetPerPlayer": number|null,\n'
            '  "groupName": string|null,\n'
            '  "surfacePreference": "INDOOR"|"OUTDOOR"|"INDOOR_IF_BAD_WEATHER"|null\n'
            "}\n"
            f"Current date: {current_date}. Timezone: Europe/Berlin.\n"
            'If the user says "next Friday", preferredDate must be "Next Friday", not "Friday".\n'
            "If no day or date for the MATCH is mentioned, preferredDate MUST be null — never guess or assume a day.\n"
            "A group name is NOT a day: a group called \"Thursday Regulars\" does NOT mean the match is on Thursday. "
            "Never derive preferredDate from the group name.\n"
            'Example: "Organize a 6v6 at 8pm for the Thursday Regulars" -> preferredDate: null (no match day given).\n'
            "If no time is mentioned, preferredTimeAfter MUST be null.\n"
            'If no group is mentioned, use "Thursday Regulars".\n'
            "If no format is mentioned, use null.\n"
            "If no budget is mentioned, use null.\n\n"
            f"User goal: {goal}"
        ),
        label="Goal parsing",
    )
    return _coerce_ai_constraints(payload)


def _coerce_ai_constraints(payload: dict[str, Any]) -> dict[str, Any]:
    allowed_formats = payload.get("formatsAllowed")
    if isinstance(allowed_formats, list):
        payload["formatsAllowed"] = [fmt for fmt in allowed_formats if fmt in FORMATS] or None
    else:
        payload["formatsAllowed"] = None

    time_value = payload.get("preferredTimeAfter")
    payload["preferredTimeAfter"] = time_value if isinstance(time_value, str) and time_value.strip() else None

    budget_value = payload.get("budgetPerPlayer")
    if budget_value is not None:
        try:
            payload["budgetPerPlayer"] = int(budget_value)
        except (TypeError, ValueError):
            payload["budgetPerPlayer"] = None

    surface = payload.get("surfacePreference")
    if surface not in {"INDOOR", "OUTDOOR", "INDOOR_IF_BAD_WEATHER"}:
        payload["surfacePreference"] = None

    return payload


def _interpret_time(text: str) -> str | None:
    if not text.strip():
        return None
    payload = extract_json(
        "You extract a start time from text. Return only compact JSON.",
        'Return {"time": "HH:MM" | null} for the earliest start time in this text.\n\n'
        f"Text: {text}",
        label="Clarification time",
    )
    value = payload.get("time")
    return value if isinstance(value, str) and value.strip() else None


def _provided_constraint_keys(extracted: dict[str, Any]) -> set[str]:
    return {key for key, value in extracted.items() if value not in (None, "", [])}


def _build_clarification_questions(provided_constraints: list[str]) -> list[dict[str, Any]]:
    missing = REQUIRED_CLARIFICATIONS - set(provided_constraints)
    questions: list[dict[str, Any]] = []

    if "preferredDate" in missing:
        questions.append(
            {
                "id": "preferredDate",
                "label": "Date",
                "question": "Which day should we organize the match for?",
                "type": "text",
                "placeholder": "Next Friday",
            }
        )
    if "preferredTimeAfter" in missing:
        questions.append(
            {
                "id": "preferredTimeAfter",
                "label": "Earliest start",
                "question": "What is the earliest acceptable start time?",
                "type": "text",
                "placeholder": "21:00",
            }
        )
    if "formatsAllowed" in missing:
        questions.append(
            {
                "id": "formatsAllowed",
                "label": "Format",
                "question": "Which format should the agents optimize for?",
                "type": "select",
                "options": ["Flexible", "5v5", "6v6", "7v7"],
            }
        )
    if "budgetPerPlayer" in missing:
        questions.append(
            {
                "id": "budgetPerPlayer",
                "label": "Venue budget",
                "question": "What is the maximum venue price per player?",
                "type": "number",
                "placeholder": "8",
                "suffix": "EUR per player",
            }
        )

    return questions
