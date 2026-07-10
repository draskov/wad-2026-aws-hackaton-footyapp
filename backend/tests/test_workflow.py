import unittest

from backend.agents.orchestrator import OrchestratorAgent
from backend.bedrock_client import bedrock_available
from backend.models import MatchSession
from backend.tools.communication_tools import interpret_response_tool, send_simulated_group_message_tool
from backend.tools.team_tools import build_balanced_teams_tool


class WorkflowTest(unittest.TestCase):
    @unittest.skipUnless(bedrock_available(), "AWS Bedrock credentials required (reply parsing is Bedrock-only)")
    def test_response_parser_detects_conditional_yes(self):
        response = interpret_response_tool("player-001", "Yes, but only after 20:30")

        self.assertEqual(response.status, "CONDITIONAL_YES")
        self.assertEqual(response.earliest_time, "20:30")

    def test_team_builder_balances_ratings(self):
        players = [
            {"name": "A", "rating": 8.0, "skillLevel": "ADVANCED"},
            {"name": "B", "rating": 7.0, "skillLevel": "ADVANCED"},
            {"name": "C", "rating": 6.0, "skillLevel": "INTERMEDIATE"},
            {"name": "D", "rating": 5.0, "skillLevel": "BEGINNER"},
        ]

        teams = build_balanced_teams_tool(players)

        self.assertLessEqual(teams["ratingDifference"], 1.0)
        self.assertEqual(len(teams["blueTeam"]), 2)
        self.assertEqual(len(teams["redTeam"]), 2)

    def test_invite_message_uses_parsed_goal_constraints(self):
        message = send_simulated_group_message_tool(
            "https://footyagent.local/poll/match-test",
            "Next Friday",
            "21:00",
        )

        self.assertIn("Next Friday after 21:00", message)
        self.assertNotIn("this Friday after 19:00", message)

    @unittest.skipUnless(bedrock_available(), "AWS Bedrock credentials required (reply parsing is Bedrock-only)")
    def test_orchestrator_runs_recovery_to_confirmed_match(self):
        session = MatchSession("match-test", "PLANNING", "Organize a match this Friday after 19:00")

        result = OrchestratorAgent().run(session)

        self.assertEqual(result.status, "CONFIRMED")
        self.assertEqual(result.selected_format, "6v6")
        self.assertEqual(len(result.confirmed_players), 12)
        self.assertEqual(result.selected_venue["name"], "Berlin Sports Arena")
        self.assertLessEqual(result.teams["ratingDifference"], 0.5)
        self.assertTrue(any("Recovery decision" in event.message for event in result.activity_log))


if __name__ == "__main__":
    unittest.main()
