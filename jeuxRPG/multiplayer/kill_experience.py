LIMIT = 50


def previous_kills(party, player, species):
    personal = party.get("narrative_state", {}).get(player, {})
    history = personal.get("history")
    if history is None:
        history = party.get("achievements", {}).get("counters", {}).get("kills", {})
    return min(
        LIMIT,
        sum(
            count
            for maps in history.get(species, {}).values()
            for count in maps.values()
        ),
    )


def consume(party, player, species):
    counts = party.setdefault("kill_experience", {}).setdefault(player, {})
    count = counts.get(species)
    if count is None:
        count = previous_kills(party, player, species)
    counts[species] = min(LIMIT, count + 1)
    return count < LIMIT


def award(party, mob, reward, credited):
    from .tutorial import pack, unpack

    if party.get("training") or not credited:
        return {}
    species = mob.get("mob_id", "goblin")
    amounts = {}
    for player, data in party["characters"].items():
        amount = reward if consume(party, player, species) else 0
        if amount:
            character = unpack(data)
            character.gain_exp(amount)
            party["characters"][player] = pack(character)
        amounts[player] = amount
    return amounts
