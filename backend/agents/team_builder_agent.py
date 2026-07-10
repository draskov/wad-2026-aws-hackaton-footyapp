from __future__ import annotations

from backend.models import MatchSession
from backend.tools.team_tools import build_balanced_teams_tool


class TeamBuilderAgent:
    name = "Team Builder Agent"

    def build_teams(self, session: MatchSession) -> None:
        session.teams = build_balanced_teams_tool(session.confirmed_players)
        session.add_event(self.name, "Balanced teams using ratings and skill levels.", {"ratingDifference": session.teams["ratingDifference"]})
