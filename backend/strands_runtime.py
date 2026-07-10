from __future__ import annotations

import json
import os
from typing import Any

from backend.agents.orchestrator import OrchestratorAgent
from backend.goal_parser import apply_goal_constraints
from backend.models import MatchSession
from backend.tools.communication_tools import (
    create_poll_tool,
    interpret_response_tool,
    read_poll_responses_tool,
    send_final_message_tool,
    send_simulated_group_message_tool,
)
from backend.tools.player_tools import get_players_tool, rank_players_tool, select_reserve_players_tool
from backend.tools.rules_tools import validate_match_plan_tool
from backend.tools.team_tools import build_balanced_teams_tool
from backend.tools.venue_tools import score_venues_tool, search_venues_tool, select_venue_tool

try:
    from strands import Agent, tool
except ImportError:  # pragma: no cover - exercised when optional dependency is absent locally.
    Agent = None

    def tool(func):
        return func


STRANDS_SYSTEM_PROMPT = """
You are FootyAgent, a multi-agent football match organizer.
Use the available tools to reason about players, poll responses, venues,
team balance, and safety. External communication and venue booking are
simulated unless a human explicitly approves real-world actions.
"""


@tool
def get_players(group_name: str) -> list[dict[str, Any]]:
    """Return available player profiles for a named football group."""
    return [player.to_dict() for player in get_players_tool(group_name)]


@tool
def rank_players(group_name: str, limit: int = 12) -> list[dict[str, Any]]:
    """Rank players in a group by reliability and rating."""
    players = rank_players_tool(get_players_tool(group_name))
    return [player.to_dict() for player in players[:limit]]


@tool
def select_reserve_players(excluded_ids_json: str, limit: int = 4) -> list[dict[str, Any]]:
    """Select reserve players, excluding IDs already invited or resolved."""
    excluded_ids = _parse_id_list(excluded_ids_json)
    return [player.to_dict() for player in select_reserve_players_tool(excluded_ids, limit)]


@tool
def create_poll(match_id: str) -> str:
    """Create a simulated poll URL for a match."""
    return create_poll_tool(match_id)


@tool
def send_simulated_group_message(poll_url: str) -> str:
    """Create the simulated WhatsApp or Viber group invite message."""
    return send_simulated_group_message_tool(poll_url)


@tool
def read_poll_responses(response_set: str = "initial") -> list[dict[str, Any]]:
    """Read simulated poll responses for the demo."""
    return [response.to_dict() for response in read_poll_responses_tool(response_set)]


@tool
def interpret_response(player_id: str, raw_text: str) -> dict[str, Any]:
    """Interpret a natural-language football availability response."""
    return interpret_response_tool(player_id, raw_text).to_dict()


@tool
def search_venues(date: str, time_after: str, selected_format: str) -> list[dict[str, Any]]:
    """Search simulated venues by date, time, and football format."""
    demo_date = "Friday" if date else "Friday"
    return [venue.to_dict() for venue in search_venues_tool(demo_date, time_after, selected_format)]


@tool
def score_venues(venues_json: str, player_count: int, budget_per_player: int, prefer_indoor: bool = True) -> list[dict[str, Any]]:
    """Score venue candidates by budget, capacity, surface, and travel score."""
    venue_ids = {venue["id"] for venue in json.loads(venues_json or "[]")}
    venues = [venue for venue in search_venues_tool("Friday", "19:00", "6v6") if venue.id in venue_ids]
    return [
        item["venue"].to_dict() | {"score": item["score"], "pricePerPlayer": item["pricePerPlayer"]}
        for item in score_venues_tool(venues, player_count, budget_per_player, prefer_indoor)
    ]


@tool
def build_balanced_teams(players_json: str) -> dict[str, Any]:
    """Build balanced teams from confirmed player dictionaries."""
    return build_balanced_teams_tool(json.loads(players_json or "[]"))


@tool
def validate_match_plan(session_json: str) -> list[str]:
    """Validate player count, budget, venue capacity, safety, and team balance."""
    return validate_match_plan_tool(json.loads(session_json))


@tool
def send_final_message() -> str:
    """Generate the final simulated player confirmation message."""
    return send_final_message_tool()


FOOTY_STRANDS_TOOLS = [
    get_players,
    rank_players,
    select_reserve_players,
    create_poll,
    send_simulated_group_message,
    read_poll_responses,
    interpret_response,
    search_venues,
    score_venues,
    build_balanced_teams,
    validate_match_plan,
    send_final_message,
]


def strands_is_available() -> bool:
    return Agent is not None


def create_footy_agent():
    if Agent is None:
        raise RuntimeError("strands-agents is not installed. Install requirements.txt to enable Strands runtime.")
    model = _create_bedrock_model()
    return Agent(
        model=model,
        system_prompt=STRANDS_SYSTEM_PROMPT,
        tools=FOOTY_STRANDS_TOOLS,
        trace_attributes={
            "service": "footyagent",
            "env": os.environ.get("FOOTY_AGENT_ENV", "local"),
            "runtime": "strands",
        },
    )


def _create_bedrock_model():
    from strands.models.bedrock import BedrockModel

    return BedrockModel(
        model_id=os.environ.get("FOOTY_AGENT_MODEL_ID", "amazon.nova-lite-v1:0"),
        region_name=os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "eu-central-1",
        temperature=float(os.environ.get("FOOTY_AGENT_TEMPERATURE", "0.2")),
        max_tokens=int(os.environ.get("FOOTY_AGENT_MAX_TOKENS", "1800")),
    )


def _parse_id_list(raw_value: str) -> set[str]:
    if not raw_value:
        return set()
    try:
        parsed = json.loads(raw_value)
        if isinstance(parsed, list):
            return {str(item) for item in parsed}
        if isinstance(parsed, str):
            return {parsed}
    except json.JSONDecodeError:
        pass
    cleaned = raw_value.replace("[", "").replace("]", "").replace('"', "").replace("'", "")
    return {part.strip() for part in cleaned.split(",") if part.strip()}


def run_strands_goal(goal: str) -> dict[str, Any]:
    session = MatchSession(id="agentcore-strands", status="PLANNING", goal=goal)
    apply_goal_constraints(session)
    OrchestratorAgent().run(session)
    session_dict = session.to_dict()

    agent = create_summary_agent()
    prompt = (
        "Summarize this completed FootyAgent workflow for a hackathon judge. "
        "Explain the agent decisions, recovery step, selected venue, team balance, and safety/budget checks. "
        "Keep it concise and do not invent facts outside the JSON.\n\n"
        f"User goal:\n{goal}"
        f"\n\nMatch session JSON:\n{json.dumps(session_dict, indent=2)}"
    )
    result = agent(prompt)
    return {
        "runtime": "strands",
        "result": str(result),
        "matchSession": session_dict,
        "metrics": _safe_metrics(result),
    }


def create_summary_agent():
    if Agent is None:
        raise RuntimeError("strands-agents is not installed. Install requirements.txt to enable Strands runtime.")
    return Agent(
        model=_create_bedrock_model(),
        system_prompt=(
            "You are FootyAgent's AWS Bedrock explanation agent. "
            "You receive completed match-planning state and produce transparent, responsible summaries."
        ),
        tools=[],
        trace_attributes={
            "service": "footyagent",
            "env": os.environ.get("FOOTY_AGENT_ENV", "local"),
            "runtime": "strands-bedrock-summary",
        },
    )


def run_deterministic_goal(goal: str, match_id: str = "agentcore-local") -> dict[str, Any]:
    session = MatchSession(id=match_id, status="PLANNING", goal=goal)
    OrchestratorAgent().run(session)
    return {
        "runtime": "deterministic-fallback",
        "result": session.to_dict(),
        "note": "Set FOOTY_AGENT_RUNTIME=strands and configure AWS Bedrock credentials to invoke the Strands Agent loop.",
    }


def run_agentcore_goal(goal: str) -> dict[str, Any]:
    if os.environ.get("FOOTY_AGENT_RUNTIME") == "strands":
        return run_strands_goal(goal)
    return run_deterministic_goal(goal)


def _safe_metrics(result) -> dict[str, Any] | None:
    metrics = getattr(result, "metrics", None)
    if not metrics or not hasattr(metrics, "get_summary"):
        return None
    try:
        summary = metrics.get_summary()
        return {
            "total_cycles": summary.get("total_cycles"),
            "total_duration": summary.get("total_duration"),
            "tool_usage": {
                name: data.get("execution_stats", {})
                for name, data in summary.get("tool_usage", {}).items()
            },
            "accumulated_usage": summary.get("accumulated_usage"),
        }
    except Exception:
        return None
