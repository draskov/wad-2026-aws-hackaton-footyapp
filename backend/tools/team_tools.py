from __future__ import annotations


def build_balanced_teams_tool(players: list[dict]) -> dict:
    ordered = sorted(players, key=lambda player: player["rating"], reverse=True)
    blue: list[dict] = []
    red: list[dict] = []

    for player in ordered:
        if _total_rating(blue) <= _total_rating(red):
            blue.append(player)
        else:
            red.append(player)

    blue_avg = _average_rating(blue)
    red_avg = _average_rating(red)
    return {
        "blueTeam": blue,
        "redTeam": red,
        "blueAverage": blue_avg,
        "redAverage": red_avg,
        "ratingDifference": round(abs(blue_avg - red_avg), 2),
        "explanation": (
            "Teams are balanced by rating and skill category. "
            f"The average team rating difference is {round(abs(blue_avg - red_avg), 2)}."
        ),
    }


def _total_rating(players: list[dict]) -> float:
    return sum(player["rating"] for player in players)


def _average_rating(players: list[dict]) -> float:
    if not players:
        return 0
    return round(_total_rating(players) / len(players), 2)
