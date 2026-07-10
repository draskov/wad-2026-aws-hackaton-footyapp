from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


SkillLevel = Literal["BEGINNER", "INTERMEDIATE", "ADVANCED"]
ResponseStatus = Literal["YES", "NO", "MAYBE", "CONDITIONAL_YES", "INJURED"]


@dataclass(frozen=True)
class Player:
    id: str
    name: str
    skill_level: SkillLevel
    rating: float
    groups: list[str]
    reliability: float
    preferred_format: list[str]
    preferred_surface: list[str]
    location: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "skillLevel": self.skill_level,
            "rating": self.rating,
            "groups": self.groups,
            "reliability": self.reliability,
            "preferredFormat": self.preferred_format,
            "preferredSurface": self.preferred_surface,
            "location": self.location,
        }


@dataclass(frozen=True)
class PollResponse:
    player_id: str
    raw_text: str
    status: ResponseStatus
    earliest_time: str | None = None
    can_bring_guest: bool = False
    injury_flag: bool = False
    interpreted_by: str = "rules"
    guest_name: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "playerId": self.player_id,
            "rawText": self.raw_text,
            "status": self.status,
            "earliestTime": self.earliest_time,
            "canBringGuest": self.can_bring_guest,
            "injuryFlag": self.injury_flag,
            "interpretedBy": self.interpreted_by,
            "guestName": self.guest_name,
        }


@dataclass(frozen=True)
class Venue:
    id: str
    name: str
    type: Literal["INDOOR", "OUTDOOR"]
    supported_formats: list[str]
    price: int
    capacity: int
    location: str
    travel_score: float
    available_slots: list[dict[str, str]]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "supportedFormats": self.supported_formats,
            "price": self.price,
            "capacity": self.capacity,
            "location": self.location,
            "travelScore": self.travel_score,
            "availableSlots": self.available_slots,
        }


@dataclass
class ActivityEvent:
    id: int
    agent: str
    message: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "agent": self.agent,
            "message": self.message,
            "details": self.details,
        }


@dataclass
class MatchSession:
    id: str
    status: str
    goal: str
    preferred_date: str = "Friday"
    preferred_time_after: str = "19:00"
    formats_allowed: list[str] = field(default_factory=lambda: ["5v5", "6v6", "7v7"])
    selected_format: str | None = None
    surface_preference: str = "INDOOR_IF_BAD_WEATHER"
    budget_per_player: int = 8
    group_name: str = "Thursday Regulars"
    provided_constraints: list[str] = field(default_factory=list)
    clarification_questions: list[dict[str, Any]] = field(default_factory=list)
    workflow_phase: str = "NEW"
    pending_player_requests: list[dict[str, Any]] = field(default_factory=list)
    player_replies: dict[str, str] = field(default_factory=dict)
    pending_venue_requests: list[dict[str, Any]] = field(default_factory=list)
    venue_replies: dict[str, str] = field(default_factory=dict)
    reminder_interval_seconds: int = 120
    reminder_count: int = 0
    reminder_watch_active: bool = False
    reminder_timer_version: int = 0
    reminder_messages: list[dict[str, Any]] = field(default_factory=list)
    next_reminder_at: str | None = None
    poll_url: str | None = None
    invite_message: str | None = None
    confirmed_players: list[dict[str, Any]] = field(default_factory=list)
    declined_players: list[dict[str, Any]] = field(default_factory=list)
    maybe_players: list[dict[str, Any]] = field(default_factory=list)
    selected_venue: dict[str, Any] | None = None
    venue_candidates: list[dict[str, Any]] = field(default_factory=list)
    teams: dict[str, Any] | None = None
    final_message: str | None = None
    validation: list[str] = field(default_factory=list)
    activity_log: list[ActivityEvent] = field(default_factory=list)

    def add_event(self, agent: str, message: str, details: dict[str, Any] | None = None) -> None:
        event_id = len(self.activity_log) + 1
        self.activity_log.append(ActivityEvent(event_id, agent, message, details or {}))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "status": self.status,
            "goal": self.goal,
            "preferredDate": self.preferred_date,
            "preferredTimeAfter": self.preferred_time_after,
            "formatsAllowed": self.formats_allowed,
            "selectedFormat": self.selected_format,
            "surfacePreference": self.surface_preference,
            "budgetPerPlayer": self.budget_per_player,
            "groupName": self.group_name,
            "providedConstraints": self.provided_constraints,
            "clarificationQuestions": self.clarification_questions,
            "workflowPhase": self.workflow_phase,
            "pendingPlayerRequests": self.pending_player_requests,
            "playerReplies": self.player_replies,
            "pendingVenueRequests": self.pending_venue_requests,
            "venueReplies": self.venue_replies,
            "reminderIntervalSeconds": self.reminder_interval_seconds,
            "reminderCount": self.reminder_count,
            "reminderMessages": self.reminder_messages,
            "nextReminderAt": self.next_reminder_at,
            "pollUrl": self.poll_url,
            "inviteMessage": self.invite_message,
            "confirmedPlayers": self.confirmed_players,
            "declinedPlayers": self.declined_players,
            "maybePlayers": self.maybe_players,
            "selectedVenue": self.selected_venue,
            "venueCandidates": self.venue_candidates,
            "teams": self.teams,
            "finalMessage": self.final_message,
            "validation": self.validation,
            "activityLog": [event.to_dict() for event in self.activity_log],
        }
