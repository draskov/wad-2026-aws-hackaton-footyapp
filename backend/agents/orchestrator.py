from __future__ import annotations

from collections.abc import Callable

from backend.agents.communication_agent import CommunicationAgent
from backend.agents.player_agent import PlayerAgent
from backend.agents.rules_agent import RulesAgent
from backend.agents.team_builder_agent import TeamBuilderAgent
from backend.agents.venue_agent import VenueAgent
from backend.models import MatchSession


PLAN = [
    "Parse match constraints",
    "Find suitable candidate players",
    "Create availability poll",
    "Send invitations",
    "Monitor responses",
    "Decide optimal match format",
    "Search available venues",
    "Select venue",
    "Balance teams",
    "Prepare final confirmation",
]


class OrchestratorAgent:
    name = "Orchestrator"

    def __init__(self, after_step: Callable[[], None] | None = None, interactive: bool = False) -> None:
        self.player_agent = PlayerAgent()
        self.communication_agent = CommunicationAgent()
        self.venue_agent = VenueAgent()
        self.team_builder_agent = TeamBuilderAgent()
        self.rules_agent = RulesAgent()
        self.after_step = after_step or (lambda: None)
        self.interactive = interactive

    def run(self, session: MatchSession) -> MatchSession:
        if self.interactive:
            return self._run_interactive(session)

        session.status = "RUNNING"
        session.add_event(self.name, "Parsed goal into match constraints.", self._constraint_summary(session))
        self.after_step()
        session.add_event(self.name, "Plan created.", {"plan": PLAN})
        self.after_step()

        invited_players = self.player_agent.select_initial_invites(session)
        self.after_step()
        self.communication_agent.create_poll_and_invite(session)
        self.after_step()
        self.communication_agent.collect_initial_responses(session, invited_players)
        self.after_step()

        if len(session.confirmed_players) < 10:
            session.add_event(
                self.name,
                f"Only {len(session.confirmed_players)} confirmed players. Need at least 10 for 5v5, so recovery is required.",
            )
            self.after_step()
            self.player_agent.select_reserves(session)
            self.after_step()
            session.add_event(
                self.name,
                "Recovery decision: invite reserves, keep 5v5 as fallback, continue searching for 6v6.",
            )
            self.after_step()
            self.communication_agent.collect_recovery_responses(session)
            self.after_step()

        session.selected_format = self._choose_format(len(session.confirmed_players), session.formats_allowed)
        session.add_event(
            self.name,
            f"{len(session.confirmed_players)} players confirmed. Recommended format: {session.selected_format}.",
            {"reason": "Enough players confirmed, suitable for available indoor venues, and within budget."},
        )
        self.after_step()

        self.venue_agent.select_venue(session)
        self.after_step()
        if not session.selected_venue:
            session.status = "NEEDS_VENUE"
            session.add_event(self.name, "Match cannot be confirmed until a suitable venue is found.", {"status": session.status})
            return session
        self.team_builder_agent.build_teams(session)
        self.after_step()
        self.rules_agent.validate(session)
        self.after_step()
        self.communication_agent.prepare_final_message(session)
        self.after_step()

        session.status = "CONFIRMED"
        session.add_event(self.name, "Match confirmed.", {"status": session.status})
        return session

    def _run_interactive(self, session: MatchSession) -> MatchSession:
        # 1. Contact venues first and wait for their availability.
        if session.workflow_phase in {"NEW", "PLANNING"}:
            session.status = "RUNNING"
            session.add_event(self.name, "Parsed goal into match constraints.", self._constraint_summary(session))
            self.after_step()
            session.add_event(self.name, "Plan created.", {"plan": PLAN})
            self.after_step()

            self.venue_agent.prepare_manual_inquiries(session)
            session.workflow_phase = "WAITING_VENUE_REPLIES"
            session.status = "NEEDS_VENUE_REPLIES"
            session.add_event(
                self.name,
                "Contacting venues first to check availability before inviting players.",
                {"venues": [venue["name"] for venue in session.pending_venue_requests]},
            )
            return session

        # 2. Venues answered — rank by proximity to players and let the organiser choose.
        if session.workflow_phase == "WAITING_VENUE_REPLIES":
            session.status = "RUNNING"
            self.venue_agent.collect_and_rank_venues(session)
            self.after_step()
            if not session.venue_candidates:
                session.status = "NEEDS_VENUE"
                session.add_event(self.name, "No venue matched the requested time and budget. Try a higher budget or earlier time.", {"status": session.status})
                return session
            session.workflow_phase = "CHOOSING_VENUE"
            session.status = "NEEDS_VENUE_CHOICE"
            recommended = next((venue for venue in session.venue_candidates if venue.get("recommended")), session.venue_candidates[0])
            session.add_event(
                self.name,
                f"Venue options are ready — please choose one. I recommend {recommended['name']} (closest to the group).",
                {"venues": [venue["name"] for venue in session.venue_candidates], "recommended": recommended["name"]},
            )
            return session

        # 3. Organiser picked a venue (see the choose-venue endpoint) — now invite the players.
        if session.workflow_phase == "INVITING_PLAYERS":
            session.status = "RUNNING"
            invited_players = self.player_agent.select_initial_invites(session)
            session.pending_player_requests = [player.to_dict() for player in invited_players]
            self.communication_agent.create_poll_and_invite(session)
            session.workflow_phase = "WAITING_INITIAL_PLAYER_REPLIES"
            session.status = "NEEDS_PLAYER_REPLIES"
            session.add_event(
                self.name,
                "Venue booked. Inviting players and waiting for their availability.",
                {"players": [player["name"] for player in session.pending_player_requests]},
            )
            return session

        if session.workflow_phase == "WAITING_INITIAL_PLAYER_REPLIES":
            # Replies are interpreted by Bedrock the moment each one arrives (player-replies endpoint).
            session.status = "RUNNING"
            session.pending_player_requests = []
            self.after_step()

            if len(session.confirmed_players) < 10:
                session.add_event(
                    self.name,
                    f"Only {len(session.confirmed_players)} confirmed players. Need at least 10 for 5v5, so recovery is required.",
                )
                reserves = self.player_agent.select_reserves(session)
                session.pending_player_requests = [player.to_dict() for player in reserves]
                session.workflow_phase = "WAITING_RESERVE_PLAYER_REPLIES"
                session.status = "NEEDS_PLAYER_REPLIES"
                session.add_event(
                    self.name,
                    "Waiting for reserve player replies before finalising teams.",
                    {"players": [player["name"] for player in session.pending_player_requests]},
                )
                return session

            return self._finalize(session)

        if session.workflow_phase == "WAITING_RESERVE_PLAYER_REPLIES":
            session.status = "RUNNING"
            session.pending_player_requests = []
            self.after_step()
            return self._finalize(session)

        return session

    def _finalize(self, session: MatchSession) -> MatchSession:
        venue_formats = session.selected_venue.get("supportedFormats", session.formats_allowed) if session.selected_venue else session.formats_allowed
        allowed = [fmt for fmt in session.formats_allowed if fmt in venue_formats] or session.formats_allowed
        session.selected_format = self._choose_format(len(session.confirmed_players), allowed)
        session.add_event(
            self.name,
            f"{len(session.confirmed_players)} players confirmed. Playing {session.selected_format} at {session.selected_venue['name']}.",
            {"reason": "Format chosen from the confirmed player count and the booked venue."},
        )
        self.after_step()
        self.team_builder_agent.build_teams(session)
        self.after_step()
        self.rules_agent.validate(session)
        self.after_step()
        self.communication_agent.prepare_final_message(session)
        self.after_step()
        session.add_event(
            self.name,
            f"Sent booking confirmation to {session.selected_venue['name']} and final details to {len(session.confirmed_players)} players.",
            {"venue": session.selected_venue["name"], "playerCount": len(session.confirmed_players)},
        )
        self.after_step()
        session.workflow_phase = "CONFIRMED"
        session.status = "CONFIRMED"
        session.add_event(self.name, "Match confirmed.", {"status": session.status})
        return session

    def _choose_format(self, confirmed_count: int, allowed_formats: list[str]) -> str:
        if confirmed_count >= 14 and "7v7" in allowed_formats:
            return "7v7"
        if confirmed_count >= 12 and "6v6" in allowed_formats:
            return "6v6"
        return "5v5"

    def _constraint_summary(self, session: MatchSession) -> dict:
        return {
            "preferredDate": session.preferred_date,
            "preferredTimeAfter": session.preferred_time_after,
            "formatsAllowed": session.formats_allowed,
            "surfacePreference": session.surface_preference,
            "budgetPerPlayer": session.budget_per_player,
            "groupName": session.group_name,
        }
