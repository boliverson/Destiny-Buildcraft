"""Viewer-facing copy fingerprints. Export IDs stay internal for protective matching."""
import re

STATS=("Weapons","Health","Class","Grenade","Super","Melee")
def location(row):
    owner=(row.get("Owner") or "").strip()
    if owner.casefold()=="vault":return "Vault"
    character=re.fullmatch(r"(Hunter|Warlock|Titan)(?:\s*\(\d+\))?",owner,re.I)
    if character:
        return character[1].title()+" inventory"+(" (equipped)" if (row.get("Equipped") or "").lower()=="true" else "")
    # Missing Owner may be an export omission; do not infer Vault or expose a custom name.
    return "Equipped (character not exported)" if (row.get("Equipped") or "").lower()=="true" else "Location not exported"

def reader_label(row,kind,slot=None):
    w=lambda k: row.get(k) or "not exported"
    bits=[w("Name"),location(row),{"KineticSlot":"Kinetic slot","Power":"Heavy","Gauntlets":"Arms","Chest Armor":"Chest","Leg Armor":"Legs"}.get(slot,slot) or w("Category" if kind=="weapon" else "Type"),
          f'Power {w("Power")}',f'Tier {w("Tier")}',w("Archetype")]
    if kind=="armor":
        bits+= [f'Current energy {w("Energy Capacity")}',f'Tuning {w("Tuning Stat")}']
        for n,header in ((" (Base)","Base"),("","Shown")):
            values=[f"{k} {row[k+n]}" for k in STATS if row.get(k+n) not in ("",None)]
            if values:bits.append(header+": "+", ".join(values))
    else:
        bits+=[w("Element"),f'Masterwork {w("Masterwork Type")} · tier {w("Masterwork Tier")}']
        perks=[v.strip().rstrip("*") for k,v in row.items() if k and k.startswith("Perks ") and v and v.strip().endswith("*")]
        if perks:bits.append("Selected: "+", ".join(perks))
        values=[f"{k} {row[k]}" for k in ("Range","Stability","Handling","Reload","Mag","Draw Time","Charge Time") if row.get(k) not in ("",None,"0")]
        if values:bits.append(", ".join(values))
    return " · ".join(bits)
