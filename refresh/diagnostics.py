"""Bounded diagnostics for hosted ranking; never record request data or exceptions."""
from json import JSONDecodeError, dumps
from pathlib import Path
from subprocess import CalledProcessError, TimeoutExpired
from urllib.error import URLError

PHASES = frozenset({
    "worker_start", "read_capture", "public_manifest", "normalize_capture", "reuse_inventory",
    "find_pins", "rank_candidates", "build_cards", "validate_report",
    "equip_preview", "gear_art", "render_report", "serialize_result", "read_result",
})
KINDS = frozenset({
    "invalid_json", "invalid_data", "network", "io", "shape", "memory", "unexpected",
})


def error_kind(error):
    if isinstance(error, JSONDecodeError):
        return "invalid_json"
    if isinstance(error, URLError):
        return "network"
    if isinstance(error, MemoryError):
        return "memory"
    if isinstance(error, OSError):
        return "io"
    if isinstance(error, ValueError):
        return "invalid_data"
    if isinstance(error, (KeyError, TypeError, IndexError, AttributeError)):
        return "shape"
    return "unexpected"


class RankProgress:
    def __init__(self, path=None):
        self.path = Path(path) if path else None
        self.phase = "worker_start"

    def write(self, phase, error=None):
        if phase not in PHASES:
            return
        self.phase = phase
        if self.path:
            try:
                self.path.write_text(phase + (" " + error_kind(error) if error else ""), encoding="ascii")
            except OSError:
                pass


def log_rank_failure(path, error, *, route, elapsed_ms):
    try:
        with path.open("r", encoding="ascii") as f:
            status = f.read(129).split()
    except (OSError, UnicodeError):
        status = []
    phase = status[0] if status and status[0] in PHASES else "worker_start"
    if isinstance(error, TimeoutExpired):
        failure = "timeout"
    elif isinstance(error, CalledProcessError):
        if error.returncode < 0:
            # Distinguish a signal from a Python failure; do not assume OOM.
            failure = "worker_signal"
        elif len(status) == 2 and status[1] in KINDS:
            failure = status[1]
        else:
            failure = "worker_exit"
    else:
        failure = error_kind(error)
    event = {"route": route, "phase": phase, "failure": failure, "elapsedMs": elapsed_ms}
    if isinstance(error, CalledProcessError):
        event["exitCode"] = error.returncode
    print("buildcraft_rank_failure " + dumps(event, separators=(",", ":")), flush=True)
