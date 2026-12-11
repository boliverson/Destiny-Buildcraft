"""Soft PvE front-slot role preferences, separate from measured damage."""
RANGES = {
    "Sidearm":"close", "Submachine Gun":"close", "Shotgun":"close", "Glaive":"close",
    "Auto Rifle":"mid", "Hand Cannon":"mid", "Fusion Rifle":"mid", "Trace Rifle":"mid",
    "Pulse Rifle":"long", "Scout Rifle":"long", "Combat Bow":"long", "Sniper Rifle":"long",
    "Linear Fusion Rifle":"long",
}
PVE = ("survival", "orbs", "dps")


def role(weapon):
    kind, ammo = weapon["type"], weapon["ammo"]
    frame = (weapon.get("archetype") or "").casefold()
    rocket_sidearm = kind == "Sidearm" and ammo == "special" and ("rocket" in frame or "micro-missile" in frame)
    return kind, ammo, "mid" if rocket_sidearm else RANGES.get(kind), rocket_sidearm


def adjustment(a, b):
    """Prefer complementary jobs without ruling out a strong same-type pair."""
    ta, aa, ra, rocket_a = a
    tb, ab, rb, rocket_b = b
    if ta == tb:
        if (rocket_a and ab == "primary") or (rocket_b and aa == "primary"):
            return 3  # Distinct ammo pools and jobs despite a shared type.
        return -10 if aa == ab else 0
    return 3 if ra and rb and ra != rb else 0


def pickup_fit(armor, weapons, focus, encounter, ammo="normal"):
    if (focus not in ("survival", "orbs") or ammo == "scarce" or "no_adds" in encounter
            or armor.get("recognized_sets", {}).get("Twofold Crown", 0) < 2
            or not any(w["ammo"] == "special" for w in weapons[:2])):
        return 0
    # Crook and Flail heals on ammo pickup. A Special weapon provides
    # another ammo pool to use; do not credit guaranteed bricks or healing.
    return 3


def explanation(armor, weapons, focus, encounter, ammo="normal"):
    a, b = weapons[:2]
    notes = []
    if a["type"] == b["type"]:
        if a["ammo"] == b["ammo"]:
            notes.append(f"{a['name']} and {b['name']} share a weapon type and ammo role. "
                         "This setup ranks for overall build fit, not broader weapon coverage.")
        elif {a["ammo"], b["ammo"]} == {"primary", "special"} and (role(a)[3] or role(b)[3]):
            primary, rocket = (b, a) if role(a)[3] else (a, b)
            notes.append(f"{primary['name']} is the repeatable Primary. "
                         f"{rocket['name']} is a rocket sidearm for burst damage when Special ammo is available.")
        else:
            notes.append(f"{a['name']} and {b['name']} share a weapon type, but use different ammo. "
                         "Different ammo pools let them serve different jobs.")
    if pickup_fit(armor, weapons, focus, encounter, ammo):
        notes.append("Twofold Crown’s Crook and Flail can heal on ammo pickup. "
                     "Special ammo is an extra pickup opportunity when bricks are available.")
    return " ".join(notes)
