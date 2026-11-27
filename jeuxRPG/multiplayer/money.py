"""Currency amounts are integers in bronze; legacy `gold` keys keep their value."""

SILVER = 20
GOLD = 100 * SILVER


def coins(amount):
    if type(amount) is not int or amount < 0:
        raise ValueError("Le solde doit être un entier positif ou nul en bronze.")
    gold, rest = divmod(amount, GOLD)
    silver, bronze = divmod(rest, SILVER)
    return {"gold": gold, "silver": silver, "bronze": bronze}


def label(amount):
    parts = coins(amount)
    return (
        " · ".join(
            f"{parts[key]} {name}"
            for key, name in (
                ("gold", "or"),
                ("silver", "argent"),
                ("bronze", "bronze"),
            )
            if parts[key]
        )
        or "0 bronze"
    )
