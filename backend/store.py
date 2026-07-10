from __future__ import annotations

from backend.goal_parser import apply_clarification_answers, apply_goal_constraints
from backend.models import MatchSession


class MatchStore:
    def __init__(self) -> None:
        self._sessions: dict[str, MatchSession] = {}
        self._next_id = 1

    def create(self, goal: str) -> MatchSession:
        match_id = f"match-{self._next_id:03d}"
        self._next_id += 1
        session = MatchSession(id=match_id, status="PLANNING", goal=goal)
        apply_goal_constraints(session)
        if session.clarification_questions:
            session.status = "NEEDS_INFO"
        self._sessions[match_id] = session
        return session

    def get(self, match_id: str) -> MatchSession | None:
        return self._sessions.get(match_id)

    def clarify(self, match_id: str, answers: dict) -> MatchSession | None:
        session = self.get(match_id)
        if not session:
            return None
        apply_clarification_answers(session, answers)
        session.status = "NEEDS_INFO" if session.clarification_questions else "PLANNING"
        return session


store = MatchStore()
