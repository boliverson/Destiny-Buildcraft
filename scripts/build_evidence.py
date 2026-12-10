"""Small, auditable evidence seed; not a global build popularity list."""
KEY_WEAPON = "One Thousand Voices"
WELL = "Well of Radiance"
DAWN = "Dawn Chorus"
ASSEMBLER = "Boots of the Assembler"
PHOENIX = "Phoenix Protocol"
PATCH = "https://www.bungie.net/7/en-us/News/Article/destiny_update_9_7_0"
CREATOR_GUIDES = (
    {"author":"Kharjo","url":"https://mobalytics.gg/destiny-2/profile/kharjo-aotnu5/builds/2fd0848a-4c8f-4430-afc0-5ad0a96dd84e","scope":"Well + One Thousand Voices + Dawn Chorus"},
    {"author":"Infamous Kaiser","url":"https://mobalytics.gg/destiny-2/profile/stone-shield-a25oka/builds/97482157-c467-47b7-8c0f-283b3ba80729","scope":"Well + One Thousand Voices + Dawn Chorus; compare encounter, not claimed damage"},
    {"author":"CoopGG","url":"https://mobalytics.gg/destiny-2/profile/coopgg-agudcg/builds/7c98c21a-9122-4689-a941-6ae8ab7937d8","scope":"One Thousand Voices + Dawn Chorus ignition core; not independent proof of Well superiority"},
)
def exotic_fit(cls, sub, focus, super_name, exotic, weapon_names, context):
    if (cls,sub,super_name)!=("Warlock","Solar",WELL) or focus in ("duels","control","mobility"):
        return 0
    uses_voices=KEY_WEAPON.casefold() in {n.casefold() for n in weapon_names}
    if exotic==DAWN and uses_voices:return 16
    if exotic==ASSEMBLER and not uses_voices and "fireteam" in context and focus=="survival":return 9
    if exotic==PHOENIX:
        return 6 if focus in ("survival","orbs") and "adds" in context else -12
    return 0

def seeds(armor, weapons, cls):
    if cls!="Warlock":return []
    a={x["name"] for x in armor}; w={x["name"].casefold() for x in weapons}
    if KEY_WEAPON.casefold() not in w:return []
    return [{"subclass":"Solar","focus":"dps","must_use_weapon":KEY_WEAPON,"must_use_super":WELL,
             "consider_exotic":DAWN if DAWN in a else None,
             "note":"Optional contender for a team boss phase. Compare DPS under matching conditions, then range, Heavy ammo, ease, and team utility; neither 1K nor Dawn Chorus is the default winner.",
             "creator_evidence":list(CREATOR_GUIDES),"mechanics_source":PATCH}]
