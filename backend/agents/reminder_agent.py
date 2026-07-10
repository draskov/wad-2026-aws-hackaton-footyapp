from __future__ import annotations

from datetime import datetime, timezone

from backend.models import MatchSession


class ReminderAgent:
    name = "Reminder Agent"

    def check_and_remind_players(self, session: MatchSession, invoked_by: str = "timer") -> list[dict]:
        pending = self._pending_players_without_replies(session)
        if not pending:
            session.add_event(
                self.name,
                "Checked player replies. No reminders needed.",
                {"invokedBy": invoked_by},
            )
            return []

        session.reminder_count += 1
        reminders = []
        for player in pending:
            message = self._message_for(session, player)
            reminder = {
                "id": len(session.reminder_messages) + len(reminders) + 1,
                "playerId": player["id"],
                "playerName": player["name"],
                "message": message,
                "invokedBy": invoked_by,
                "createdAt": datetime.now(timezone.utc).isoformat(),
            }
            reminders.append(reminder)

        session.reminder_messages.extend(reminders)
        session.add_event(
            self.name,
            f"Sent {len(reminders)} player reminder{'s' if len(reminders) != 1 else ''}.",
            {
                "invokedBy": invoked_by,
                "intervalSeconds": session.reminder_interval_seconds,
                "players": [reminder["playerName"] for reminder in reminders],
            },
        )
        return reminders

    def _pending_players_without_replies(self, session: MatchSession) -> list[dict]:
        if session.status != "NEEDS_PLAYER_REPLIES":
            return []
        return [
            player
            for player in session.pending_player_requests
            if player["id"] not in session.player_replies
        ]

    def _message_for(self, session: MatchSession, player: dict) -> str:
        if player.get("guestQuestion"):
            return "Quick reminder: please send your guest's name and skill/rating so I can balance teams."
        return (
            f"Reminder: can you confirm if you can play {session.preferred_date} "
            f"after {session.preferred_time_after}? A yes/no/maybe is enough."
        )
