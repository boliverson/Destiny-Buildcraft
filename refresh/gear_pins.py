"""Small, validated build-around constraints shared by CLI and HTTP."""
from urllib.parse import unquote

MESSAGES = {
    "PIN_WEAPON_UNKNOWN": "No matching weapon in your inventory. Check the full in-game name.",
    "PIN_ARMOR_UNKNOWN": "No matching armor for this class. Check the full in-game name and class.",
    "PIN_GEAR_AMBIGUOUS": "That name matches gear in different slots. Choose a different piece.",
    "PIN_NO_BUILD": "No complete build fits those pieces for this subclass and mode.",
}

class PinUnavailable(ValueError):
    def __init__(self, code):
        super().__init__(MESSAGES[code])
        self.code = code

def validate(value):
    if not isinstance(value, str) or len(value) > 120 or not all(c.isprintable() for c in value):
        raise ValueError("Invalid gear name.")
    return value.strip()

def from_header(value):
    if not value.isascii() or len(value) > 4320:
        raise ValueError("Invalid gear name.")
    return validate(unquote(value, errors="strict"))

# Automatic Target ranks one mode at a time. An omitted goal keeps the legacy all-rounder.
TARGET_FOCUSES = {"pve": ("all","survival","dps","orbs"), "pvp": ("all","duels","control","mobility")}
