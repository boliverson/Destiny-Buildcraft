"""Match public definition art without guessing editions or using account IDs."""
from dim_handoff import intended_gear, numeric


def gear_art(build, by):
    intended = intended_gear(build, by)
    matches = {}
    for kind in ("armor", "weapon"):
        for label in build.get(kind+"_copies", ()):
            for row, slot in by.get((kind, label), ()):
                name = row.get("Name")
                h = numeric(row.get("Hash"))
                if h and 0 < h < 2**32 and intended.get(slot, (None,))[0] == name:
                    matches.setdefault(slot, set()).add((h, name))
    return {slot: next(iter(values)) for slot, values in matches.items() if len(values) == 1}
