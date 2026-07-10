from __future__ import annotations

from backend.models import MatchSession, Player
from backend.tools.player_tools import get_players_tool, rank_players_tool, select_reserve_players_tool


class PlayerAgent:
    name = "Player Agent"

    def select_initial_invites(self, session: MatchSession) -> list[Player]:
        candidates = rank_players_tool(get_players_tool(session.group_name))
        regular_candidates = [player for player in candidates if "Reserve Pool" not in player.groups]
        invited = regular_candidates[:12]
        session.add_event(self.name, f"Found {len(candidates)} candidate players in {session.group_name}.")
        session.add_event(
            self.name,
            "Inviting the regular players who accept most often first (ranked by acceptance rate, then skill).",
            {"players": [f"{player.name} ({round(player.reliability * 100)}% accept)" for player in invited]},
        )
        return invited

    def select_reserves(self, session: MatchSession) -> list[Player]:
        excluded = {player["id"] for player in session.confirmed_players + session.declined_players + session.maybe_players}
        reserves = select_reserve_players_tool(excluded, limit=4)
        session.add_event(self.name, "Inviting reserve players because confirmations are below target.", {"players": [p.name for p in reserves]})
        return reserves
