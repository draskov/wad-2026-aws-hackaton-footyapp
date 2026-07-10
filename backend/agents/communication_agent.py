from __future__ import annotations

from backend.bedrock_client import extract_json
from backend.data.mock_data import PLAYERS
from backend.models import MatchSession, Player, PollResponse
from backend.tools.communication_tools import create_poll_tool, interpret_response_tool, read_poll_responses_tool, send_final_message_tool, send_simulated_group_message_tool


GUEST_RATING_SYSTEM_PROMPT = (
    "You interpret a message describing a guest football player's skill. "
    "Return only a compact JSON object. No markdown, no prose."
)

SKILL_LEVELS = {"BEGINNER", "INTERMEDIATE", "ADVANCED"}
SKILL_DEFAULT_RATING = {"BEGINNER": 4.0, "INTERMEDIATE": 6.0, "ADVANCED": 8.0}


class CommunicationAgent:
    name = "Communication Agent"

    def create_poll_and_invite(self, session: MatchSession) -> None:
        session.poll_url = create_poll_tool(session.id)
        session.invite_message = send_simulated_group_message_tool(
            session.poll_url,
            session.preferred_date,
            session.preferred_time_after,
        )
        session.add_event(self.name, "Created poll link.", {"pollUrl": session.poll_url})
        session.add_event(self.name, "Prepared simulated WhatsApp/Viber group message.", {"message": session.invite_message})

    def collect_initial_responses(self, session: MatchSession, invited_players: list[Player]) -> None:
        invited_ids = {player.id for player in invited_players}
        responses = [response for response in read_poll_responses_tool("initial") if response.player_id in invited_ids]
        self._apply_responses(session, responses)
        session.add_event(self.name, f"Received {len(session.confirmed_players)} confirmations from initial poll responses.")

    def collect_manual_responses(self, session: MatchSession, pending_players: list[dict], allow_maybe_conversion: bool = False) -> None:
        pending_ids = {player["id"] for player in pending_players}
        names_by_id = {player["id"]: player["name"] for player in pending_players}
        responses = [
            interpret_response_tool(player_id, raw_text)
            for player_id, raw_text in session.player_replies.items()
            if player_id in pending_ids
        ]
        self._apply_responses(session, responses, allow_maybe_conversion=allow_maybe_conversion)

        used_bedrock = any(response.interpreted_by == "bedrock" for response in responses)
        interpreter = "Amazon Bedrock" if used_bedrock else "keyword rules"
        session.add_event(
            self.name,
            f"Interpreted {len(responses)} player replies with {interpreter}.",
            {
                "interpreter": interpreter,
                "interpretations": [
                    {
                        "player": names_by_id.get(response.player_id, response.player_id),
                        "reply": response.raw_text,
                        "status": response.status,
                        "earliestTime": response.earliest_time,
                    }
                    for response in responses
                ],
            },
        )
        session.add_event(
            self.name,
            f"Processed {len(responses)} manual player replies from chat threads.",
            {"confirmedPlayers": [player["name"] for player in session.confirmed_players]},
        )

    def apply_single_reply(
        self,
        session: MatchSession,
        player_id: str,
        reply: str,
        allow_maybe_conversion: bool = False,
        player_name: str | None = None,
    ) -> PollResponse:
        """Interpret one player reply with Bedrock immediately and apply it to the session."""
        response = interpret_response_tool(player_id, reply, player_name)
        self._apply_responses(session, [response], allow_maybe_conversion=allow_maybe_conversion)
        return response

    def add_guest_from_reply(self, session: MatchSession, request: dict, reply: str) -> dict:
        """Interpret one host's guest reply (name + rating) with Bedrock and add the guest to the squad."""
        guest = self._interpret_guest(session, request, reply)
        for player in session.confirmed_players:
            if player["id"] == request["hostId"]:
                player["guestResolved"] = True
        session.confirmed_players.append(guest)
        session.add_event(
            self.name,
            f"Added guest {guest['name']}, rated by Amazon Bedrock.",
            {
                "interpreter": "Amazon Bedrock",
                "guest": {
                    "name": guest["name"],
                    "skillLevel": guest["skillLevel"],
                    "rating": guest["rating"],
                    "invitedBy": guest["invitedBy"],
                },
            },
        )
        return guest

    def _interpret_guest(self, session: MatchSession, request: dict, reply: str) -> dict:
        payload = extract_json(
            GUEST_RATING_SYSTEM_PROMPT,
            (
                f"{request['hostName']} is bringing a guest player and was asked for the guest's name and "
                "skill/rating. Interpret their reply into JSON with this schema:\n"
                "{\n"
                '  "name": string | null,                                  // the guest\'s name\n'
                '  "skillLevel": "BEGINNER" | "INTERMEDIATE" | "ADVANCED" | null,\n'
                '  "rating": number | null                                 // playing strength from 1 to 10\n'
                "}\n\n"
                f"Reply: {reply}"
            ),
            label=f"Guest details ({request['hostName']}'s guest)",
        )

        skill_raw = str(payload.get("skillLevel", "")).upper()
        skill_level = skill_raw if skill_raw in SKILL_LEVELS else "INTERMEDIATE"

        rating_raw = payload.get("rating")
        rating = float(rating_raw) if isinstance(rating_raw, (int, float)) else SKILL_DEFAULT_RATING[skill_level]
        rating = max(1.0, min(10.0, rating))

        name = payload.get("name") or request.get("guestName") or "Guest"
        return {
            "id": f"guest-{request['hostId']}",
            "name": f"{name} (guest of {request['hostName']})",
            "skillLevel": skill_level,
            "rating": round(rating, 1),
            "groups": [session.group_name],
            "reliability": 0.7,
            "preferredFormat": session.formats_allowed,
            "preferredSurface": ["INDOOR", "OUTDOOR"],
            "location": "Guest",
            "isGuest": True,
            "invitedBy": request["hostName"],
            "interpretedBy": "bedrock",
        }

    def collect_recovery_responses(self, session: MatchSession) -> None:
        responses = read_poll_responses_tool("reserve")
        self._apply_responses(session, responses, allow_maybe_conversion=True)
        session.add_event(
            self.name,
            "Processed recovery responses: two reserves confirmed and one maybe converted to yes.",
            {"confirmedPlayers": [player["name"] for player in session.confirmed_players]},
        )

    def prepare_final_message(self, session: MatchSession) -> None:
        venue = session.selected_venue or {}
        session.final_message = send_final_message_tool(
            session.preferred_date,
            session.preferred_time_after,
            venue.get("name", "Selected venue"),
            session.selected_format or "football",
            venue.get("type", "venue"),
            venue.get("pricePerPlayer", session.budget_per_player),
        )
        session.add_event(self.name, "Prepared final confirmation message for players.", {"message": session.final_message})

    def _apply_responses(self, session: MatchSession, responses: list[PollResponse], allow_maybe_conversion: bool = False) -> None:
        players_by_id = {player.id: player for player in PLAYERS}
        confirmed_ids = {player["id"] for player in session.confirmed_players}
        maybe_ids = {player["id"] for player in session.maybe_players}

        for response in responses:
            player = players_by_id.get(response.player_id)
            if not player:
                continue
            player_dict = player.to_dict() | {
                "response": response.to_dict(),
                "earliestTime": response.earliest_time,
                "canBringGuest": response.can_bring_guest,
                "guestName": response.guest_name,
            }
            if response.status in {"YES", "CONDITIONAL_YES"}:
                if response.player_id in maybe_ids and allow_maybe_conversion:
                    session.maybe_players = [item for item in session.maybe_players if item["id"] != response.player_id]
                if response.player_id not in confirmed_ids:
                    session.confirmed_players.append(player_dict)
                    confirmed_ids.add(response.player_id)
            elif response.status == "MAYBE":
                if response.player_id not in maybe_ids:
                    session.maybe_players.append(player_dict)
                    maybe_ids.add(response.player_id)
            else:
                session.declined_players.append(player_dict | {"injuryFlag": response.injury_flag})
