from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from backend.agents.communication_agent import CommunicationAgent
from backend.agents.orchestrator import OrchestratorAgent
from backend.agents.reminder_agent import ReminderAgent
from backend.bedrock_client import BedrockError, clear_log, get_log
from backend.data.mock_data import PLAYERS, VENUES
from backend.strands_runtime import run_agentcore_goal, strands_is_available
from backend.store import store


ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT / "frontend"


class FootyAgentHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, directory=str(FRONTEND_DIR), **kwargs)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        parts = parsed.path.strip("/").split("/")

        if parsed.path == "/ping":
            return self._json({"status": "healthy", "strandsAvailable": strands_is_available()})
        if parsed.path == "/api/players":
            return self._json([player.to_dict() for player in PLAYERS])
        if parsed.path == "/api/venues":
            return self._json([venue.to_dict() for venue in VENUES])
        if len(parts) == 3 and parts[:2] == ["api", "matches"]:
            session = store.get(parts[2])
            return self._json_or_404(self._session_payload(session) if session else None)
        if len(parts) == 4 and parts[:2] == ["api", "matches"] and parts[3] == "events":
            session = store.get(parts[2])
            return self._json_or_404([event.to_dict() for event in session.activity_log] if session else None)

        if parsed.path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        parts = parsed.path.strip("/").split("/")

        if parts == ["invocations"]:
            payload = self._read_json()
            goal = payload.get("input", {}).get("prompt") or payload.get("prompt") or "Organize a football match."
            try:
                return self._json({"output": run_agentcore_goal(goal)})
            except Exception as error:
                return self._json(
                    {
                        "error": "Agent invocation failed",
                        "type": type(error).__name__,
                        "message": str(error),
                    },
                    status=502,
                )

        if parts == ["api", "matches", "start"]:
            payload = self._read_json()
            goal = payload.get("goal") or "Organize a football match next Friday after 21."
            clear_log()
            try:
                session = store.create(goal)
            except BedrockError as error:
                return self._json(
                    {"error": "AWS Bedrock is required to understand your message.", "message": str(error)},
                    status=502,
                )
            if session.status == "NEEDS_INFO":
                session.add_event(
                    "Orchestrator",
                    "I need a few missing details before starting the agents.",
                    {"questions": session.clarification_questions},
                )
            else:
                session.add_event("System", "Match session created. Starting agents now.")
                threading.Thread(target=self._run_agents, args=(session.id,), daemon=True).start()
            return self._json(self._session_payload(session), status=202)

        if len(parts) == 4 and parts[:2] == ["api", "matches"] and parts[3] == "clarify":
            payload = self._read_json()
            try:
                session = store.clarify(parts[2], payload.get("answers", {}))
            except BedrockError as error:
                return self._json(
                    {"error": "AWS Bedrock is required to understand your answer.", "message": str(error)},
                    status=502,
                )
            if not session:
                return self._json({"error": "Match not found"}, status=404)
            session.add_event(
                "Orchestrator",
                "Received clarification answers.",
                {"providedConstraints": session.provided_constraints},
            )
            if session.status == "NEEDS_INFO":
                session.add_event(
                    "Orchestrator",
                    "More details are still needed before agents can start.",
                    {"questions": session.clarification_questions},
                )
            else:
                session.add_event("System", "All required details are present. Starting agents now.")
                threading.Thread(target=self._run_agents, args=(session.id,), daemon=True).start()
            return self._json(self._session_payload(session), status=202)

        if len(parts) == 4 and parts[:2] == ["api", "matches"] and parts[3] in {"player-replies", "venue-replies"}:
            session = store.get(parts[2])
            if not session:
                return self._json({"error": "Match not found"}, status=404)
            payload = self._read_json()
            entity_id = payload.get("id")
            reply = payload.get("reply")
            if not entity_id or not reply:
                return self._json({"error": "Missing id or reply"}, status=400)

            if parts[3] == "player-replies":
                session.player_replies[entity_id] = reply
                request = self._pending_player_request(session, entity_id)
                name = request["name"] if request else entity_id

                try:
                    if request and request.get("guestQuestion"):
                        # This reply describes the guest — interpret name + rating and add them.
                        guest = CommunicationAgent().add_guest_from_reply(session, request, reply)
                        session.add_event("Player Reply", reply, {"name": name, "guest": guest["name"]})
                    else:
                        allow_maybe = session.workflow_phase == "WAITING_RESERVE_PLAYER_REPLIES"
                        response = CommunicationAgent().apply_single_reply(session, entity_id, reply, allow_maybe, name)
                        session.add_event(
                            "Player Reply",
                            reply,
                            {
                                "name": name,
                                "status": response.status,
                                "earliestTime": response.earliest_time,
                                "canBringGuest": response.can_bring_guest,
                                "guestName": response.guest_name,
                            },
                        )
                        if response.can_bring_guest:
                            # Immediately follow up in this same thread for the guest's name + rating.
                            self._ask_for_guest(session, entity_id, name, response.guest_name)
                except BedrockError as error:
                    session.status = "ERROR"
                    session.add_event("System", "Player reply interpretation failed.", {"error": str(error)})
                    return self._json(self._session_payload(session), status=502)

                if self._all_pending_players_replied(session):
                    session.add_event("Orchestrator", "All pending player replies received. Continuing workflow.")
                    session.status = "RUNNING"
                    threading.Thread(target=self._run_agents, args=(session.id,), daemon=True).start()
                else:
                    self._ensure_reminder_watch(session)
            else:
                session.venue_replies[entity_id] = reply
                session.add_event("Venue Agent", "Received venue chat reply.", {"id": entity_id, "reply": reply})
                if self._all_pending_venues_replied(session):
                    session.add_event("Orchestrator", "All pending venue replies received. Continuing workflow.")
                    session.status = "RUNNING"
                    threading.Thread(target=self._run_agents, args=(session.id,), daemon=True).start()

            return self._json(self._session_payload(session), status=202)

        if len(parts) == 4 and parts[:2] == ["api", "matches"] and parts[3] == "choose-venue":
            session = store.get(parts[2])
            if not session:
                return self._json({"error": "Match not found"}, status=404)
            payload = self._read_json()
            venue_id = payload.get("id")
            candidate = next((venue for venue in session.venue_candidates if venue["id"] == venue_id), None)
            if not candidate:
                return self._json({"error": "Unknown venue choice"}, status=400)
            session.selected_venue = candidate
            session.workflow_phase = "INVITING_PLAYERS"
            session.status = "RUNNING"
            session.add_event("You", f"Let's go with {candidate['name']} in {candidate['location']}.")
            session.add_event("Orchestrator", f"Organiser chose venue: {candidate['name']} ({candidate['location']}).", {"venue": candidate["name"]})
            threading.Thread(target=self._run_agents, args=(session.id,), daemon=True).start()
            return self._json(self._session_payload(session), status=202)

        if len(parts) == 4 and parts[:2] == ["api", "matches"] and parts[3] == "reminders":
            session = store.get(parts[2])
            if not session:
                return self._json({"error": "Match not found"}, status=404)
            reminders = ReminderAgent().check_and_remind_players(session, invoked_by="manual")
            self._restart_reminder_watch(session)
            return self._json(self._session_payload(session) | {"sentReminders": reminders}, status=202)

        if len(parts) == 4 and parts[:2] == ["api", "matches"] and parts[3] == "finalize":
            session = store.get(parts[2])
            if not session:
                return self._json({"error": "Match not found"}, status=404)
            session.status = "CONFIRMED"
            session.add_event("Orchestrator", "Finalize endpoint confirmed match summary.")
            return self._json(self._session_payload(session))

        return self._json({"error": "Not found"}, status=404)

    def _run_agents(self, match_id: str) -> None:
        session = store.get(match_id)
        if not session:
            return
        try:
            OrchestratorAgent(after_step=lambda: time.sleep(0.9), interactive=True).run(session)
            self._ensure_reminder_watch(session)
        except Exception as error:
            session.status = "ERROR"
            session.add_event("System", "Agent workflow failed.", {"error": str(error)})

    def _ensure_reminder_watch(self, session) -> None:
        if session.status != "NEEDS_PLAYER_REPLIES":
            session.reminder_watch_active = False
            return
        if session.reminder_watch_active:
            return
        session.reminder_timer_version += 1
        session.reminder_watch_active = True
        threading.Thread(
            target=self._reminder_watch_loop,
            args=(session.id, session.reminder_timer_version),
            daemon=True,
        ).start()

    def _restart_reminder_watch(self, session) -> None:
        if session.status != "NEEDS_PLAYER_REPLIES":
            session.reminder_watch_active = False
            session.next_reminder_at = None
            return
        session.reminder_timer_version += 1
        session.reminder_watch_active = True
        session.next_reminder_at = (
            datetime.now(timezone.utc) + timedelta(seconds=session.reminder_interval_seconds)
        ).isoformat()
        threading.Thread(
            target=self._reminder_watch_loop,
            args=(session.id, session.reminder_timer_version),
            daemon=True,
        ).start()

    def _reminder_watch_loop(self, match_id: str, timer_version: int) -> None:
        while True:
            session = store.get(match_id)
            if not session or session.status != "NEEDS_PLAYER_REPLIES" or session.reminder_timer_version != timer_version:
                if session:
                    if session.reminder_timer_version == timer_version:
                        session.reminder_watch_active = False
                        session.next_reminder_at = None
                return
            session.next_reminder_at = (
                datetime.now(timezone.utc) + timedelta(seconds=session.reminder_interval_seconds)
            ).isoformat()
            time.sleep(session.reminder_interval_seconds)
            session = store.get(match_id)
            if not session or session.status != "NEEDS_PLAYER_REPLIES" or session.reminder_timer_version != timer_version:
                if session:
                    if session.reminder_timer_version == timer_version:
                        session.reminder_watch_active = False
                        session.next_reminder_at = None
                return
            ReminderAgent().check_and_remind_players(session, invoked_by="timer")

    def _all_pending_players_replied(self, session) -> bool:
        return bool(session.pending_player_requests) and all(
            player["id"] in session.player_replies for player in session.pending_player_requests
        )

    def _all_pending_venues_replied(self, session) -> bool:
        return bool(session.pending_venue_requests) and all(
            venue["id"] in session.venue_replies for venue in session.pending_venue_requests
        )

    def _session_payload(self, session) -> dict:
        return session.to_dict() | {"bedrockLog": get_log()}

    def _pending_player_request(self, session, entity_id: str):
        for player in session.pending_player_requests:
            if player["id"] == entity_id:
                return player
        return None

    def _ask_for_guest(self, session, host_id: str, host_name: str, guest_name) -> None:
        # Turn the host's pending entry into a guest question and wait for a fresh answer in their thread.
        session.player_replies.pop(host_id, None)
        for request in session.pending_player_requests:
            if request["id"] == host_id:
                request.update(
                    {
                        "guestQuestion": True,
                        "hostId": host_id,
                        "hostName": host_name,
                        "guestName": guest_name,
                        "name": host_name,
                        "question": (
                            "You're bringing a guest — what's their name, and how good are they "
                            "(beginner / intermediate / advanced, or a 1-10 rating)?"
                        ),
                        "quickReplies": ["Beginner, around 4", "Intermediate, around 6", "Advanced, around 8"],
                    }
                )
                break
        session.add_event(
            "Orchestrator",
            f"{host_name} is bringing a guest — asking for the guest's name and rating in their chat.",
            {"players": [host_name]},
        )

    def _read_json(self) -> dict:
        length = int(self.headers.get("content-length", "0"))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def _json_or_404(self, payload) -> None:
        if payload is None:
            self._json({"error": "Not found"}, status=404)
        else:
            self._json(payload)

    def _json(self, payload, status: int = 200) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run(port: int | None = None) -> None:
    host = os.environ.get("HOST", "127.0.0.1")
    selected_port = port or int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer((host, selected_port), FootyAgentHandler)
    print(f"FootyAgent running at http://{host}:{selected_port}")
    server.serve_forever()


if __name__ == "__main__":
    run()
