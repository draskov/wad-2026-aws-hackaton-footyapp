from __future__ import annotations

from backend.bedrock_client import extract_json
from backend.data.mock_data import VENUES
from backend.models import MatchSession
from backend.tools.player_tools import get_players_tool
from backend.tools.venue_tools import score_venues_tool, search_venues_tool, select_venue_tool


VENUE_REPLY_SYSTEM_PROMPT = (
    "You interpret a football venue's reply about hosting a match. "
    "Return only a compact JSON object. No markdown, no prose."
)

VENUE_PROXIMITY_SYSTEM_PROMPT = (
    "You choose the football venue that minimises total travel for a group of players spread across a city. "
    "Reason about how central each venue is to where the players live. Return only a compact JSON object."
)


class VenueAgent:
    name = "Venue Agent"

    # --- Non-interactive (batch) path, kept for the deterministic demo runtime ---
    def select_venue(self, session: MatchSession) -> None:
        venues = search_venues_tool(session.preferred_date, session.preferred_time_after, session.selected_format or "6v6")
        scored = score_venues_tool(venues, len(session.confirmed_players), session.budget_per_player, prefer_indoor=True)
        if not scored:
            session.venue_candidates = []
            session.selected_venue = None
            session.add_event(self.name, "No matching venues found for the parsed constraints.", {})
            return
        session.venue_candidates = [
            item["venue"].to_dict() | {"score": item["score"], "pricePerPlayer": item["pricePerPlayer"]}
            for item in scored
        ]
        session.selected_venue = select_venue_tool(scored, session.selected_format or "6v6", session.preferred_time_after)
        session.add_event(self.name, f"Found {len(scored)} matching venues.", {"venues": [venue["name"] for venue in session.venue_candidates]})
        session.add_event(self.name, f"Selected venue: {session.selected_venue['name']}.", {"reason": session.selected_venue["decisionReason"]})

    # --- Interactive path: venues are inquired first, then the organiser chooses ---
    def prepare_manual_inquiries(self, session: MatchSession) -> None:
        formats = "/".join(session.formats_allowed) or "football"
        requests = [
            {
                "id": venue.id,
                "name": venue.name,
                "type": venue.type,
                "location": venue.location,
                "supportedFormats": venue.supported_formats,
                "question": (
                    f"Do you have a {formats} slot {session.preferred_date} after {session.preferred_time_after} "
                    f"for about EUR {session.budget_per_player} per player? Please include the time and price."
                ),
            }
            for venue in VENUES
        ]
        requests.append(
            {
                "id": "venue-nightowl",
                "name": "NightOwl Dome",
                "type": "INDOOR",
                "location": "Friedrichshain",
                "supportedFormats": ["5v5", "6v6"],
                "question": (
                    f"Do you have a {formats} slot {session.preferred_date} after {session.preferred_time_after}? "
                    "Please include the time and price per player."
                ),
            }
        )
        session.pending_venue_requests = requests
        session.add_event(self.name, "Contacted venues for availability.", {"venues": [venue["name"] for venue in requests]})

    def collect_and_rank_venues(self, session: MatchSession) -> None:
        candidates = []
        for request in session.pending_venue_requests:
            reply = session.venue_replies.get(request["id"], "")
            candidate = self._candidate_from_reply(session, request, reply)
            if candidate:
                candidates.append(candidate)

        if not candidates:
            session.venue_candidates = []
            session.selected_venue = None
            session.add_event(
                self.name,
                "No venue replies matched the requested time and budget.",
                {
                    "preferredDate": session.preferred_date,
                    "preferredTimeAfter": session.preferred_time_after,
                    "budgetPerPlayer": session.budget_per_player,
                },
            )
            return

        self._rank_by_proximity(session, candidates)
        session.venue_candidates = candidates
        recommended = next((c for c in candidates if c.get("recommended")), candidates[0])
        session.add_event(
            self.name,
            f"{len(candidates)} venue(s) available. Recommended {recommended['name']} — closest to the group.",
            {
                "interpreter": "Amazon Bedrock",
                "recommended": recommended["name"],
                "reason": recommended.get("recommendationReason", ""),
                "venues": [
                    {"name": c["name"], "location": c["location"], "pricePerPlayer": c["pricePerPlayer"], "recommended": c.get("recommended", False)}
                    for c in candidates
                ],
            },
        )

    def _candidate_from_reply(self, session: MatchSession, request: dict, reply: str) -> dict | None:
        if not reply:
            return None

        interpretation, interpreted_by = self._interpret_reply(session, request, reply)
        if not interpretation.get("available"):
            return None

        start = interpretation.get("startTime") or session.preferred_time_after
        if start < session.preferred_time_after:
            return None

        price = interpretation.get("pricePerPlayer")
        if price is None:
            price = session.budget_per_player
        if price > session.budget_per_player:
            return None

        supported = request.get("supportedFormats", [])
        compatible = [fmt for fmt in session.formats_allowed if fmt in supported]
        if not compatible:
            return None

        capacity = 14 if "7v7" in compatible else 12 if "6v6" in compatible else 10
        return {
            "id": request["id"],
            "name": request["name"],
            "type": request.get("type", "INDOOR"),
            "supportedFormats": supported,
            "compatibleFormats": compatible,
            "price": price * capacity,
            "capacity": capacity,
            "location": request.get("location", "Berlin"),
            "travelScore": 0.8,
            "availableSlots": [{"date": session.preferred_date, "start": start, "end": "23:30"}],
            "score": 2.8,
            "pricePerPlayer": price,
            "interpretedBy": interpreted_by,
            "decisionReason": f"Available from {start} at EUR {price} per player in {request.get('location', 'Berlin')}.",
        }

    def _rank_by_proximity(self, session: MatchSession, candidates: list[dict]) -> None:
        player_locations = [player.location for player in get_players_tool(session.group_name)]
        payload = extract_json(
            VENUE_PROXIMITY_SYSTEM_PROMPT,
            (
                "The players in this football group live in these areas:\n"
                f"{', '.join(player_locations)}\n\n"
                "These venues are available:\n"
                + "\n".join(f"- {c['name']} (in {c['location']})" for c in candidates)
                + "\n\nRank the venues from most central to least (shortest total travel for the whole group). "
                "Return JSON with this schema:\n"
                "{\n"
                '  "ranking": [venue name, ...],      // most central first\n'
                '  "recommendedVenue": venue name,     // the single best choice\n'
                '  "reason": string                    // one short sentence\n'
                "}"
            ),
            label="Venue proximity ranking",
        )

        ranking = payload.get("ranking") if isinstance(payload.get("ranking"), list) else []
        order = {name: index for index, name in enumerate(ranking)}
        candidates.sort(key=lambda candidate: order.get(candidate["name"], len(order) + 1))

        recommended_name = payload.get("recommendedVenue")
        reason = payload.get("reason") if isinstance(payload.get("reason"), str) else ""
        for candidate in candidates:
            candidate["recommended"] = candidate["name"] == recommended_name
        if not any(candidate.get("recommended") for candidate in candidates):
            candidates[0]["recommended"] = True
        recommended = next(candidate for candidate in candidates if candidate["recommended"])
        recommended["recommendationReason"] = reason or "Most central location for the group."

    def _interpret_reply(self, session: MatchSession, request: dict, reply: str) -> tuple[dict, str]:
        payload = extract_json(
            VENUE_REPLY_SYSTEM_PROMPT,
            (
                f"The organiser asked if the venue can host a match after {session.preferred_time_after} "
                f"for about EUR {session.budget_per_player} per player.\n"
                "Interpret the venue's reply. Return JSON with this schema:\n"
                "{\n"
                '  "available": true | false,          // can they host at or after the requested time\n'
                '  "startTime": "HH:MM" | null,          // earliest slot they offer\n'
                '  "pricePerPlayer": number | null       // price per player in EUR (convert a total if needed)\n'
                "}\n\n"
                f"Reply: {reply}"
            ),
            label=f"Venue reply — {request.get('name', request['id'])}",
        )
        start_raw = payload.get("startTime")
        price_raw = payload.get("pricePerPlayer")
        return (
            {
                "available": bool(payload.get("available")),
                "startTime": start_raw if isinstance(start_raw, str) and start_raw.strip() else None,
                "pricePerPlayer": price_raw if isinstance(price_raw, (int, float)) else None,
            },
            "bedrock",
        )
