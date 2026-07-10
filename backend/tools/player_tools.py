from __future__ import annotations

from backend.data.mock_data import PLAYERS
from backend.models import Player


def get_players_tool(group_name: str) -> list[Player]:
    return [player for player in PLAYERS if group_name in player.groups]


def rank_players_tool(players: list[Player]) -> list[Player]:
    return sorted(players, key=lambda player: (player.reliability, player.rating), reverse=True)


def select_reserve_players_tool(excluded_ids: set[str], limit: int = 4) -> list[Player]:
    reserves = [player for player in PLAYERS if "Reserve Pool" in player.groups and player.id not in excluded_ids]
    return sorted(reserves, key=lambda player: (player.reliability, player.rating), reverse=True)[:limit]
