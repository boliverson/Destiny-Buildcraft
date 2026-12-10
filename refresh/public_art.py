"""Best-effort, time-bounded gear icons from public Bungie definitions."""
import concurrent.futures
import re
import time
from urllib.request import build_opener
from urllib.error import URLError

from inventory import NoRedirect
from item_art import gear_art

BUNGIE = "https://www.bungie.net"
ICON_PATH = re.compile(r"/common/destiny2_content/icons/[a-zA-Z0-9_/-]+\.(?:jpg|png)")
ICON_LIMIT = 32 * 1024


def requests_for(cards, by, definitions, limit=56):
    # Prefer the cards and defaults visible immediately over variants.
    primary = [b for b in cards if not b.get("variant") or b.get("weapon_matrix_default")]
    rest = [b for b in cards if b not in primary]
    requests = {}
    for card in [*primary, *rest]:
        for h, name in gear_art(card, by).values():
            display = definitions.get(str(h), {}).get("displayProperties", {})
            path = display.get("icon")
            if (display.get("name") == name and isinstance(path, str)
                    and ICON_PATH.fullmatch(path)):
                requests[h] = path
            if len(requests) >= limit:
                return requests
    return requests


def content_type(raw):
    if not isinstance(raw, bytes) or len(raw) > ICON_LIMIT:
        return None
    if len(raw) >= 24 and raw[:8] == b"\x89PNG\r\n\x1a\n" and raw[12:16] == b"IHDR":
        w = int.from_bytes(raw[16:20], "big")
        h = int.from_bytes(raw[20:24], "big")
        if 0 < max(w, h) <= 256 and min(w, h) > 0:
            return "image/png"
    if raw.startswith(b"\xff\xd8\xff") and raw.endswith(b"\xff\xd9"):
        return "image/jpeg"
    return None


def thumbnails(requests, *, budget=7.0, opener=None):
    if not requests or budget <= 0:
        return {}
    limit = time.monotonic() + budget
    opener = opener or build_opener(NoRedirect())

    def read(path):
        timeout = min(3.0, limit - time.monotonic())
        if timeout <= 0:
            return None
        try:
            with opener.open(BUNGIE + path, timeout=timeout) as src:
                raw = src.read(ICON_LIMIT + 1)
            return raw if content_type(raw) else None
        except (OSError, URLError, ValueError):
            return None

    paths = dict.fromkeys(requests.values())
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=12)
    images = {}
    work = {pool.submit(read, path):path for path in paths}
    try:
        done, _ = concurrent.futures.wait(work, timeout=max(0, limit-time.monotonic()))
        for f in done:
            try:
                raw = f.result()
                if raw is not None:
                    images[work[f]] = raw
            except Exception:
                # An image decoder/fetch cannot fail a build report.
                pass
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return {h:images[p] for h,p in requests.items() if p in images}
