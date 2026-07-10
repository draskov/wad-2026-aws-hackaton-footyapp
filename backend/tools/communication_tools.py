from __future__ import annotations

from backend.bedrock_client import BedrockError, extract_json
from backend.models import PollResponse


DEMO_INITIAL_RESPONSES = {
    "player-001": "Yes, but only after 20:00",
    "player-002": "Yes",
    "player-003": "Yes, I am in",
    "player-004": "Maybe, depends on work",
    "player-005": "Yes after 20:30",
    "player-006": "Yes",
    "player-007": "Yes",
    "player-008": "Yes",
    "player-009": "Yes and I can bring one friend",
    "player-010": "Yes",
    "player-015": "No, family dinner",
    "player-016": "No, injured",
    "player-017": "Maybe",
    "player-018": "No",
}

DEMO_RESERVE_RESPONSES = {
    "player-004": "Yes, work is sorted, I can play",
    "player-011": "YES, can play after 20:00",
    "player-012": "YES, intermediate level",
}


def create_poll_tool(match_id: str) -> str:
    return f"https://footyagent.local/poll/{match_id}"


def send_simulated_group_message_tool(poll_url: str, preferred_date: str, preferred_time_after: str) -> str:
    return (
        f"FootyAgent is organizing football {preferred_date} after {preferred_time_after}. "
        f"Please confirm availability here: {poll_url}"
    )


RESPONSE_STATUSES = {"YES", "NO", "MAYBE", "CONDITIONAL_YES", "INJURED"}

PLAYER_REPLY_SYSTEM_PROMPT = (
    "You interpret a football player's short reply about whether they can play a match. "
    "Return only a compact JSON object. No markdown, no prose."
)


def interpret_response_tool(player_id: str, raw_text: str, player_name: str | None = None) -> PollResponse:
    payload = extract_json(
        PLAYER_REPLY_SYSTEM_PROMPT,
        (
            "Interpret this reply to the question \"Can you play the match?\".\n"
            "Return JSON with this schema:\n"
            "{\n"
            '  "status": "YES" | "CONDITIONAL_YES" | "MAYBE" | "NO" | "INJURED",\n'
            '  "earliestTime": "HH:MM" | null,   // set only if they can play only after a time\n'
            '  "canBringGuest": true | false,     // they offered to bring an extra/guest player\n'
            '  "guestName": string | null,        // the guest\'s name if they mention it\n'
            '  "injuryFlag": true | false          // they mention being injured\n'
            "}\n"
            "Use CONDITIONAL_YES when they say yes but only after a certain time. "
            "Use INJURED when they decline because of an injury.\n\n"
            f"Reply: {raw_text}"
        ),
        label=f"Player reply — {player_name or player_id}",
    )

    status = str(payload.get("status", "")).upper()
    if status not in RESPONSE_STATUSES:
        raise BedrockError(f"AWS Bedrock returned an invalid player status: {payload.get('status')!r}")

    earliest_raw = payload.get("earliestTime")
    earliest_time = earliest_raw if isinstance(earliest_raw, str) and earliest_raw.strip() else None
    can_bring_guest = bool(payload.get("canBringGuest"))
    injury_flag = bool(payload.get("injuryFlag")) or status == "INJURED"
    guest_raw = payload.get("guestName")
    guest_name = guest_raw.strip() if isinstance(guest_raw, str) and guest_raw.strip() else None

    return PollResponse(
        player_id,
        raw_text,
        status,  # type: ignore[arg-type]
        earliest_time,
        can_bring_guest,
        injury_flag,
        interpreted_by="bedrock",
        guest_name=guest_name,
    )


def read_poll_responses_tool(response_set: str = "initial") -> list[PollResponse]:
    source = DEMO_RESERVE_RESPONSES if response_set == "reserve" else DEMO_INITIAL_RESPONSES
    return [interpret_response_tool(player_id, raw_text) for player_id, raw_text in source.items()]


def send_final_message_tool(
    preferred_date: str,
    preferred_time_after: str,
    venue_name: str,
    selected_format: str,
    venue_type: str,
    price_per_player: int | float,
) -> str:
    return (
        "Football confirmed\n"
        f"{preferred_date} after {preferred_time_after}\n"
        f"{venue_name}\n"
        f"{selected_format} {venue_type.lower()}\n"
        f"EUR {price_per_player} per player\n\n"
        "Teams are balanced and listed in the FootyAgent app.\n"
        "Please arrive 10 minutes early."
    )
