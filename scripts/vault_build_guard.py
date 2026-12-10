"""Protect every weapon mentioned by completed build cards before displaying Clear.

The report remains player-facing. Full instance IDs are resolved locally from the same
snapshot and are not added to report JSON, labels, or the vault renderer.
"""
import collections
import re
from dataclasses import dataclass, field

from dim_handoff import instance
from gear_copy import reader_label

_HEADERS = re.compile(r"(?:^|;\s*)(?:Kinetic(?: slot)?|Energy|Heavy|Power)(?: weapon)?\s*:\s*", re.I)
_ID = re.compile(r"[1-9][0-9]{0,19}\Z")
_PUNCT = str.maketrans({"’": "'", "‘": "'", "–": "-", "—": "-"})
_LEGACY_DETAILS=re.compile(
    r"·\s*(?:vault|(?:hunter|warlock|titan) inventory(?: \(equipped\))?|location not exported)"
    r",\s*power (?:\d+|not exported),\s*tier (?:\d+|not exported),\s*mw [^;,]+"
)

def name_key(name):
    return (name or "").translate(_PUNCT).strip().casefold()

@dataclass
class Guard:
    complete: bool = True
    ids: set = field(default_factory=set)
    names: set = field(default_factory=set)
    unresolved: int = 0
    inventory: dict = field(default_factory=dict,repr=False)

    def protect(self, copy, name):
        """A missing instance ID is itself a reason not to clear."""
        return (not self.complete or not copy or not copy.get("_instance_id")
                or copy["_instance_id"] in self.ids or name_key(name) in self.names)

    def cited(self, copy, name):
        return bool(copy and (copy.get("_instance_id") in self.ids or name_key(name) in self.names))

    def lookalikes(self,copy,name):
        from vault_slots import lookalike_count
        from vault_display import weapon_view
        return lookalike_count(copy,(weapon_view(r) for r in self.inventory.get(name_key(name),[])))

def _as_id(ref):
    if isinstance(ref, dict):
        ref = ref.get("instance_id") or ref.get("id")
    return ref if isinstance(ref,str) and _ID.fullmatch(ref) else None

def build_guard(report, snapshot):
    guard=Guard()
    builds=report.get("builds", [])
    if not snapshot:
        return Guard(complete=not builds, unresolved=len(builds))
    by_id=collections.defaultdict(list)
    by_label=collections.defaultdict(list)
    rows=collections.defaultdict(list)
    for row in snapshot.get("weapon", []):
        n=name_key(row.get("Name"))
        if n:
            rows[n].append(row)
            by_label[reader_label(row,"weapon",row.get("Category"))].append(row)
            if iid:=instance(row):
                by_id[iid].append(row)
    guard.inventory=rows

    # Match names longest-first, so a name's shortened prefix cannot steal a
    # longer weapon name. The boundary permits known annotated label syntax only.
    def match_head(token, possible_names):
        token=name_key(token)
        for name in sorted(possible_names,key=len,reverse=True):
            if token==name or token==name+".":return name
            if not token.startswith(name+" "):continue
            tail=token[len(name):].strip()
            # Shipped cards use optional parenthesized perk cues followed by
            # a short copy description. Free text after a valid name can
            # hide a second proposed weapon, so do not accept it.
            description=re.match(r"\([^()]*\)",tail)
            if description:tail=tail[description.end():].strip()
            if tail in ("",".","[assumed access]","[assumed access].") or _LEGACY_DETAILS.fullmatch(tail.rstrip(".")):return name
        return None

    def collect(card, assumed=()):
        exact=set()
        claimed=set()
        unknown=False
        for ref in card.get("weapon_refs", []):
            iid=_as_id(ref)
            found=by_id.get(iid,[])
            # An optional definition hash must agree with the same snapshot.
            wanted=ref.get("hash") if isinstance(ref,dict) else None
            if len(found)==1 and (wanted is None or str(wanted)==str(found[0].get("Hash"))):
                exact.add(iid); claimed.add(name_key(found[0]["Name"]))
            else:unknown=True
        imported_assumed=set(assumed)
        for label in card.get("weapon_copies", []):
            if not isinstance(label,str):
                unknown=True; continue
            found=by_label.get(label,[])
            name=name_key(label.split(" · ",1)[0])
            if found:
                all_ids={instance(row) for row in found}
                if None in all_ids:guard.names.add(name)
                exact.update(iid for iid in all_ids if iid)
                claimed.add(name)
            elif name in rows:
                # A stale/abbreviated fingerprint still protects every
                # same-name copy, including another edition.
                guard.names.add(name); claimed.add(name)
            elif "assumed access" in label.casefold():
                imported_assumed.add(name); claimed.add(name)
            else:unknown=True
        guard.ids.update(exact)
        prose=card.get("weapons") or ""
        headers=list(_HEADERS.finditer(prose))
        if headers and not prose[:headers[0].start()].strip():
            for i,header in enumerate(headers):
                end=headers[i+1].start() if i+1<len(headers) else len(prose)
                name=match_head(prose[header.end():end],set(rows)|imported_assumed)
                if not name:unknown=True
                elif name not in claimed and name in rows:guard.names.add(name)
        elif not exact and not claimed:
            # Unstructured prose is accepted only as one exact weapon name or
            # a named fingerprint; arbitrary prose could omit a second swap.
            name=match_head(prose,set(rows)|imported_assumed) if prose else None
            if name and name_key(prose).rstrip(".")==name and name in rows:guard.names.add(name)
            else:unknown=True
        elif prose:
            name=match_head(prose,set(rows)|imported_assumed)
            if not name:unknown=True
            elif name not in claimed and name in rows:guard.names.add(name)
        if unknown:
            guard.complete=False
            guard.unresolved+=1
        return imported_assumed

    for build in builds:
        assumed=collect(build)
        for option in build.get("weapon_options",[]):
            collect(option,assumed)
    return guard
