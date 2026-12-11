"""Bounded cache of public definitions; no inventory rows or exact copy IDs."""
import hashlib
import json
import tempfile
from manifest_stream import referenced_hashes, selected_items

MAX_SUBSET = 32 * 1024 * 1024
MAX_FILES = 3


def shared_public_subset(source, snapshot, directory):
    if not directory:
        return selected_items(source,snapshot)
    # The hash contains a public table version and normalized definition hashes,
    # not copy IDs, characters, stats, or private capture contents.
    manifest=snapshot["manifest"]
    refs=sorted(referenced_hashes(snapshot))
    signature=hashlib.sha256(json.dumps([manifest["itemPath"],manifest.get("version"),refs]).encode()).hexdigest()
    output=directory/("defs-"+signature+".subset")
    try:
        with output.open("rb") as buffer:
            raw=buffer.read(MAX_SUBSET+1)
            if len(raw)<=MAX_SUBSET:
                hit=json.loads(raw)
                if isinstance(hit,dict) and hit.keys()<=set(refs):
                    return hit
    except (OSError,ValueError):
        pass
    definitions=selected_items(source,snapshot)
    try:
        blob=json.dumps(definitions,separators=(",",":"),ensure_ascii=False).encode()
        if len(blob)<=MAX_SUBSET:
            temp=None
            try:
                with tempfile.NamedTemporaryFile(dir=directory,prefix="defs-",suffix=".tmp",delete=False) as stream:
                    temp=directory/stream.name.rsplit("/",1)[-1]
                    stream.write(blob)
                temp.replace(output)
                for old in sorted(directory.glob("defs-*.subset"),key=lambda f:f.stat().st_mtime,reverse=True)[MAX_FILES:]:
                    old.unlink(missing_ok=True)
            finally:
                if temp:temp.unlink(missing_ok=True)
    except OSError:
        pass
    return definitions
