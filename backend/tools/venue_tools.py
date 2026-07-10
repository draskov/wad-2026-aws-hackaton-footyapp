from __future__ import annotations

from backend.data.mock_data import VENUES
from backend.models import Venue


def search_venues_tool(date: str, time_after: str, selected_format: str) -> list[Venue]:
    return [
        venue
        for venue in VENUES
        if selected_format in venue.supported_formats
        and any(_date_matches(slot["date"], date) and slot["start"] >= time_after for slot in venue.available_slots)
    ]


def score_venues_tool(venues: list[Venue], player_count: int, budget_per_player: int, prefer_indoor: bool) -> list[dict]:
    scored = []
    for venue in venues:
        price_per_player = venue.price / player_count
        budget_fit = 1 if price_per_player <= budget_per_player else 0
        indoor_bonus = 0.25 if prefer_indoor and venue.type == "INDOOR" else 0
        capacity_fit = 1 if venue.capacity >= player_count else -1
        score = venue.travel_score + budget_fit + indoor_bonus + capacity_fit
        scored.append(
            {
                "venue": venue,
                "score": round(score, 2),
                "pricePerPlayer": round(price_per_player, 2),
            }
        )
    return sorted(scored, key=lambda item: item["score"], reverse=True)


def select_venue_tool(scored_venues: list[dict], selected_format: str, preferred_time_after: str) -> dict:
    selected = scored_venues[0]
    venue = selected["venue"].to_dict()
    venue["score"] = selected["score"]
    venue["pricePerPlayer"] = selected["pricePerPlayer"]
    venue["decisionReason"] = (
        f"{venue['type'].title()} venue scored highest, supports {selected_format}, "
        f"has a slot after {preferred_time_after}, and costs EUR {venue['pricePerPlayer']} per player."
    )
    return venue


def _date_matches(slot_date: str, requested_date: str) -> bool:
    return slot_date.lower() in requested_date.lower()
