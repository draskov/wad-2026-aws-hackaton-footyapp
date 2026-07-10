from __future__ import annotations


def validate_match_plan_tool(session: dict) -> list[str]:
    validations: list[str] = []
    confirmed_count = len(session["confirmedPlayers"])
    venue = session["selectedVenue"]
    teams = session["teams"]

    if confirmed_count >= 10:
        validations.append(f"Player count valid: {confirmed_count} confirmed players.")
    else:
        validations.append("Player count invalid: at least 10 confirmed players are required.")

    if venue and venue["capacity"] >= confirmed_count:
        validations.append(f"Venue capacity valid: {venue['name']} supports {confirmed_count} players.")

    if venue and venue["pricePerPlayer"] <= session["budgetPerPlayer"]:
        validations.append(f"Budget valid: EUR {venue['pricePerPlayer']:.0f} per player is within target.")

    if teams and teams["ratingDifference"] <= 0.5:
        validations.append(f"Team balance valid: rating difference is {teams['ratingDifference']}.")

    injured = [player for player in session["confirmedPlayers"] if player.get("injuryFlag")]
    if not injured:
        validations.append("Player safety valid: injured players are excluded.")

    return validations
