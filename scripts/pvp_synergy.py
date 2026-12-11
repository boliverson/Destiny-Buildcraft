"""Curated PvP utility interactions; no PvE damage or invented TTK bonuses."""

RULES = {
    # https://www.bungie.net/en/Explore/Detail/DestinyInventoryItemDefinition/4284305243
    "Mechaneer's Tricksleeves": ("Sidearm", (4, 4, 6), "improves sidearm ready speed, reload, and airborne effectiveness"),
    # https://www.bungie.net/en/Explore/Detail/DestinyInventoryItemDefinition/3790373075
    "Peacekeepers": ("Submachine Gun", (5, 5, 6), "improves SMG handling, movement, and airborne effectiveness"),
}
FOCUSES = ("duels", "control", "mobility")


def matches(rule, weapon):
    return (weapon.get("availability") == "exported" and
            weapon["ammo"] != "heavy" and weapon["type"] == RULES[rule][0])


def fit(armor, weapons, focus):
    if focus not in FOCUSES:
        return 0, ""
    for piece in armor["pieces"]:
        name = piece["name"]
        if name not in RULES or piece.get("availability") != "exported" or not piece.get("exotic"):
            continue
        weapon = next((w for w in weapons["pieces"] if matches(name, w)), None)
        if weapon is not None:
            _, points, effect = RULES[name]
            return points[FOCUSES.index(focus)], f"{name} {effect} with {weapon['name']}."
    return 0, ""
