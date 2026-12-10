"""Cache just one public Bungie item Manifest across ranker subprocesses."""
from contextlib import contextmanager
import hashlib
import tempfile
from urllib.request import build_opener

from inventory import NoRedirect


@contextmanager
def public_manifest(url, directory, opener=None):
    # Caller validates the Bungie content URL. Neither the capture nor any
    # profile-derived field goes into this cache or the public URL.
    open_public = opener or build_opener(NoRedirect()).open
    cached = directory / (hashlib.sha256(url.encode()).hexdigest() + ".json")
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        hit = cached.open("rb") if cached.is_file() else None
    except OSError:
        with open_public(url, timeout=60) as source:
            yield source
        return
    if hit:
        with hit:
            yield hit
        return
    # The hosted ranker accepts one job at a time. A killed ranking child may
    # leave a partial download; no partial file can be used as a cache hit.
    try:
        for partial in directory.glob("download-*.partial"):
            partial.unlink(missing_ok=True)
        target = tempfile.NamedTemporaryFile(dir=directory, prefix="download-", suffix=".partial", delete=False)
    except OSError:
        with open_public(url, timeout=60) as source:
            yield source
        return
    temp = directory / target.name
    complete = writable = False
    try:
        with target, open_public(url, timeout=60) as source:
            writable = True
            class Tee:
                def read(self, count):
                    nonlocal complete, writable
                    chunk = source.read(count)
                    complete = not chunk
                    if writable:
                        try:
                            target.write(chunk)
                        except OSError:
                            writable = False
                    return chunk
            yield Tee()
        # Commit only after the streaming parser read EOF and accepted the
        # entire JSON object. Its existing size limit bounds bytes written.
        if complete and writable:
            try:
                temp.replace(cached)
                for old in directory.glob("*.json"):
                    if old != cached:
                        old.unlink(missing_ok=True)
            except OSError:
                pass
    finally:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass
