import unittest

from backend.agents.reminder_agent import ReminderAgent
from backend.models import MatchSession


class ReminderAgentTest(unittest.TestCase):
    def test_reminds_only_unanswered_pending_players(self):
        session = MatchSession("match-test", "NEEDS_PLAYER_REPLIES", "Organize a match")
        session.pending_player_requests = [
            {"id": "player-001", "name": "Marko"},
            {"id": "player-002", "name": "Stefan"},
        ]
        session.player_replies = {"player-001": "Yes"}

        reminders = ReminderAgent().check_and_remind_players(session, invoked_by="manual")

        self.assertEqual(len(reminders), 1)
        self.assertEqual(reminders[0]["playerId"], "player-002")
        self.assertEqual(session.reminder_count, 1)
        self.assertTrue(any(event.agent == "Reminder Agent" for event in session.activity_log))

    def test_no_reminder_when_not_waiting_for_players(self):
        session = MatchSession("match-test", "RUNNING", "Organize a match")
        session.pending_player_requests = [{"id": "player-001", "name": "Marko"}]

        reminders = ReminderAgent().check_and_remind_players(session)

        self.assertEqual(reminders, [])
        self.assertEqual(session.reminder_messages, [])


if __name__ == "__main__":
    unittest.main()
