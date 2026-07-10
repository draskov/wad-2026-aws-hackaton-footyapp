import unittest

from backend.bedrock_client import bedrock_available
from backend.goal_parser import apply_clarification_answers, apply_goal_constraints
from backend.models import MatchSession


@unittest.skipUnless(bedrock_available(), "AWS Bedrock credentials required (goal parsing is Bedrock-only)")
class GoalParserTest(unittest.TestCase):
    def test_applies_time_budget_formats_and_group(self):
        session = MatchSession(
            id="match-test",
            status="PLANNING",
            goal="Organize football Saturday after 20:30. Flexible format 5v5 or 6v6. Invite players from the Thursday Regulars group. Budget around EUR 10 per player.",
        )

        apply_goal_constraints(session)

        self.assertEqual(session.preferred_date, "Saturday")
        self.assertEqual(session.preferred_time_after, "20:30")
        self.assertEqual(session.formats_allowed, ["5v5", "6v6"])
        self.assertEqual(session.group_name, "Thursday Regulars")
        self.assertEqual(session.budget_per_player, 10)

    def test_preserves_next_friday_relative_date(self):
        session = MatchSession(
            id="match-test",
            status="PLANNING",
            goal="Organize a football match next Friday after 21",
        )

        apply_goal_constraints(session)

        self.assertEqual(session.preferred_date, "Next Friday")
        self.assertEqual(session.preferred_time_after, "21:00")
        self.assertEqual(
            [question["id"] for question in session.clarification_questions],
            ["formatsAllowed", "budgetPerPlayer"],
        )

    def test_clarification_answers_fill_missing_format_and_budget(self):
        session = MatchSession(
            id="match-test",
            status="NEEDS_INFO",
            goal="Organize a football match next Friday after 21",
        )
        apply_goal_constraints(session)

        apply_clarification_answers(
            session,
            {
                "formatsAllowed": "5v5",
                "budgetPerPlayer": "12",
            },
        )

        self.assertEqual(session.formats_allowed, ["5v5"])
        self.assertEqual(session.budget_per_player, 12)
        self.assertEqual(session.clarification_questions, [])


if __name__ == "__main__":
    unittest.main()
