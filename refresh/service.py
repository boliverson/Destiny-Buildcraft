"""Private v44 ranker WSGI service, behind an HTTPS reverse proxy."""
from diagnostics import RankProgress, log_rank_failure
from explore_memo import MAX_MEMO
from gear_pins import MESSAGES, TARGET_FOCUSES, from_header

import hashlib
import hmac
import json
import os
from pathlib import Path
import subprocess
import sys
from socketserver import ThreadingMixIn
from tempfile import TemporaryDirectory, gettempdir
import threading
from time import monotonic
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

HERE = Path(__file__).resolve().parent
MAX_INPUT = 12 * 1024 * 1024
MAX_RESULT = 6 * 1024 * 1024
MEMO_SECONDS = 180


class RecentExplore:
    """One short-lived private memo bound to exact capture, class and mode.

    The parent holds bytes only in RAM. The private per-request temp dir is
    removed after the child exits. The app's rank semaphore bounds concurrency.
    """
    def __init__(self):
        self.entry = None
        self.lock = threading.Lock()
        self.expiry = None

    def get(self, key):
        with self.lock:
            return self.entry[1] if self.entry and self.entry[0] == key and monotonic() < self.entry[2] else None

    def put(self, key, value):
        with self.lock:
            if self.expiry:
                self.expiry.cancel()
            entry = (key, value, monotonic() + MEMO_SECONDS)
            self.entry = entry
            def expire():
                with self.lock:
                    if self.entry is entry:
                        self.entry = None
                        self.expiry = None
            self.expiry = threading.Timer(MEMO_SECONDS, expire)
            self.expiry.daemon = True
            self.expiry.start()


recent_explore = RecentExplore()


def run_rank(snapshot, player, subclass, mode, *, weapon='', armor='', armor_class='', target_focus='', catalog=False, gear_links=False):
    env = os.environ.copy()
    env.setdefault("BUILDCRAFT_PUBLIC_MANIFEST_CACHE", str(Path(gettempdir()) / "buildcraft-public-manifest"))
    started = monotonic()
    with TemporaryDirectory(prefix="buildcraft-refresh-") as folder:
        capture = Path(folder) / "inventory.json"
        output = Path(folder) / "result.json"
        diagnostic = Path(folder) / "progress"
        memo_file = Path(folder) / "explore-memo.json"
        memo_key = None
        try:
            capture.write_bytes(snapshot)
            if not (catalog or weapon or armor) and player != "auto" and mode in ("pve", "pvp", "both"):
                memo_key = (hashlib.sha256(snapshot).digest(), player, mode)
                if (previous := recent_explore.get(memo_key)) is not None:
                    try:
                        memo_file.write_bytes(previous)
                    except OSError:
                        memo_key = None
            with output.open("wb") as stream:
                subprocess.run([sys.executable,str(HERE/"rank_report.py"),str(capture),player,subclass,mode,
                                "--weapon="+weapon,"--armor="+armor,"--armor-class="+armor_class,
                                "--target-focus="+target_focus,"--progress-file="+str(diagnostic)]+(["--catalog"] if catalog else [])+(["--gear-links"] if gear_links else [])+
                               (["--explore-memo="+str(memo_file)] if memo_key else []),
                               stdin=subprocess.DEVNULL, stdout=stream,stderr=subprocess.DEVNULL,
                               timeout=80,check=True,cwd=HERE.parent,env=env)
            RankProgress(diagnostic).write("read_result")
            if not 0 < output.stat().st_size <= MAX_RESULT:
                raise ValueError("Invalid report size.")
            result = json.loads(output.read_bytes())
            if memo_key:
                try:
                    if memo_file.stat().st_size <= MAX_MEMO:
                        recent_explore.put(memo_key, memo_file.read_bytes())
                except OSError:
                    pass
            return result
        except (subprocess.SubprocessError, OSError, ValueError, TypeError) as error:
            log_rank_failure(diagnostic,error,route="catalog" if catalog else "rank",
                             elapsed_ms=int(1000*(monotonic()-started)))
            raise


def app(secret, runner=run_rank):
    if not isinstance(secret,str) or len(secret)<32 or not secret.isascii():
        raise ValueError("Set a strong private ranking service token.")
    lock = threading.BoundedSemaphore(1)

    def serve(environ,start):
        def send(status,content):
            body=json.dumps(content,separators=(",",":")).encode()
            start(status,[("Content-Type","application/json"),("Cache-Control","no-store"),
                          ("X-Content-Type-Options","nosniff"),("X-Buildcraft-Ranker","1"),("Content-Length",str(len(body)))])
            return [body]
        route = (environ.get("PATH_INFO"), environ.get("REQUEST_METHOD"))
        if route == ("/healthz", "GET"):
            return send("200 OK", {"service": "buildcraft-ranker", "buildAroundGear": True, "balancedGearRanking": True, "ownedGearCatalog": True, "automaticTarget": True, "targetFocus": True, "targetElementReason": True, "rankFailureDiagnostics": True, "allSubclasses": True, "gearArtDiagnostics": True, "playtestGearLinks": True, "armorStatPreference": True, "publicManifestReuse": True, "exploreInventoryReuse": True, "concurrentHealthChecks": True})
        catalog=route==("/v44/owned-gear","POST")
        if not catalog and route != ("/v44/rank","POST"):
            return send("404 Not Found",{"error":"Unavailable."})
        auth=environ.get("HTTP_AUTHORIZATION","").encode("utf-8")
        if not hmac.compare_digest(auth,("Bearer "+secret).encode()):
            return send("401 Unauthorized",{"error":"Private ranking service."})
        if environ.get("CONTENT_TYPE","").split(";",1)[0]!="application/json":
            return send("415 Unsupported Media Type",{"error":"Expected a private Bungie capture."})
        if catalog:
            cls,sub,mode,pins="Hunter","Void","pve",{}
        else:
            cls=environ.get("HTTP_X_BUILDCRAFT_CLASS")
            sub=environ.get("HTTP_X_BUILDCRAFT_SUBCLASS")
            mode=environ.get("HTTP_X_BUILDCRAFT_MODE")
            automatic=(cls,sub)==("auto","auto") and mode in TARGET_FOCUSES
            if not automatic and (cls not in ("Hunter","Titan","Warlock") or sub not in ("Solar","Arc","Void","Stasis","Strand","Prismatic","all") or mode not in ("pve","pvp","both")):
                return send("400 Bad Request",{"error":"Choose a class, subclass and mode."})
            try:
                pins={kind:from_header(environ.get("HTTP_X_BUILDCRAFT_PIN_"+kind.upper(),"")) for kind in ("weapon","armor")}
            except ValueError:
                return send("400 Bad Request",{"error":"Invalid gear name."})
            armor_class=environ.get("HTTP_X_BUILDCRAFT_ARMOR_CLASS","")
            if armor_class and (not automatic or armor_class not in ("Hunter","Titan","Warlock") or not pins["armor"]):
                return send("400 Bad Request",{"error":"Choose valid owned armor."})
            target_focus=environ.get("HTTP_X_BUILDCRAFT_TARGET_FOCUS","")
            if target_focus and (not automatic or target_focus not in TARGET_FOCUSES[mode]):
                return send("400 Bad Request",{"error":"Choose a focus for this Target mode."})
            if target_focus:pins["target_focus"]=target_focus
            if automatic and not (pins.get("weapon") or pins.get("armor")):
                return send("400 Bad Request",{"error":"Choose at least one owned gear piece."})
            if armor_class:pins["armor_class"]=armor_class
            if any(pins.values()) and (sub=="all" or mode=="both"):
                return send("400 Bad Request",{"error":"Choose one subclass and either PvE or PvP."})
            if environ.get("HTTP_X_BUILDCRAFT_GEAR_ART")=="links":pins["gear_links"]=True
        length=environ.get("CONTENT_LENGTH","")
        n=int(length) if length.isascii() and length.isdigit() and len(length)<10 else -1
        if n<1 or n>MAX_INPUT:
            return send("413 Payload Too Large",{"error":"Inventory exceeds the refresh limit."})
        if not lock.acquire(blocking=False):
            return send("503 Service Unavailable",{"error":"The ranker is busy. Try again shortly."})
        try:
            raw=environ["wsgi.input"].read(n)
            if len(raw)!=n:
                return send("400 Bad Request",{"error":"The inventory capture was incomplete."})
            result=runner(raw,cls,sub,mode,catalog=True) if catalog else (runner(raw,cls,sub,mode,**pins) if any(pins.values()) else runner(raw,cls,sub,mode))
            code=result.get("pinError")
            if isinstance(code,str) and code in MESSAGES:
                return send("422 Unprocessable Entity",{"code":code,"error":MESSAGES[code]})
            return send("200 OK",result)
        except subprocess.TimeoutExpired:
            return send("504 Gateway Timeout",{"error":"Ranking timed out. Keep your previous build report and retry."})
        except (OSError,ValueError,TypeError,subprocess.CalledProcessError):
            return send("502 Bad Gateway",{"error":"Could not generate a complete report from this Bungie capture."})
        finally:
            lock.release()
    return serve


class ResponsiveServer(ThreadingMixIn, WSGIServer):
    # A ranking subprocess must not stop the parent from accepting health
    # checks or quickly rejecting a second ranking request.
    daemon_threads = True
    request_queue_size = 32

    def __init__(self, *args, **kwargs):
        self.connections = threading.BoundedSemaphore(8)
        super().__init__(*args, **kwargs)

    def process_request(self, request, address):
        if not self.connections.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.connections.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.connections.release()


class QuietHandler(WSGIRequestHandler):
    # Never log request headers, captures, report content, or instance IDs.
    def log_message(self,*args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(105)


if __name__=="__main__":
    # Put private TLS termination and request limits in front of this development server.
    application=app(os.environ.get("BUILDCRAFT_RANK_TOKEN"))
    with make_server(os.environ.get("BUILDCRAFT_RANK_BIND","127.0.0.1"),
                     int(os.environ.get("PORT","8080")),application,
                     server_class=ResponsiveServer, handler_class=QuietHandler) as server:
        server.serve_forever()
