from __future__ import annotations

from backend.models import MatchSession
from backend.tools.rules_tools import validate_match_plan_tool


class RulesAgent:
    name = "Rules Agent"

    def validate(self, session: MatchSession) -> None:
        session.validation = validate_match_plan_tool(session.to_dict())
        session.add_event(self.name, "Validated player count, venue capacity, budget, safety, and team balance.", {"checks": session.validation})
