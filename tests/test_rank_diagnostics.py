import contextlib
import hashlib
import os
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "refresh"))
from diagnostics import log_rank_failure
from service import app, run_rank
from test_v43_bungie_inventory import fixture


class RankDiagnostics(unittest.TestCase):
    def test_child_reports_safe_phase_and_error_kind(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            with self.assertRaises(subprocess.CalledProcessError):
                run_rank(b'{"private_capture_marker": invalid}', "auto", "auto", "pve",
                         weapon="Private pinned gear")
        raw = output.getvalue()
        self.assertNotIn("private_capture_marker", raw)
        self.assertNotIn("Private pinned gear", raw)
        event = json.loads(raw.split(" ", 1)[1])
        self.assertEqual((event["route"], event["phase"], event["failure"]),
                         ("rank", "read_capture", "invalid_json"))

    def test_timeout_and_signal_do_not_log_arguments_or_infer_oom(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "progress"
            path.write_text("rank_candidates")
            for error, kind in [
                (subprocess.TimeoutExpired(["private argument"], 80), "timeout"),
                (subprocess.CalledProcessError(-9, ["private argument"]), "worker_signal"),
            ]:
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    log_rank_failure(path, error, route="rank", elapsed_ms=1)
                self.assertNotIn("private argument", out.getvalue())
                event = json.loads(out.getvalue().split(" ", 1)[1])
                self.assertEqual((event["phase"], event["failure"]), ("rank_candidates", kind))

    def test_rejects_unapproved_text_in_diagnostic_file(self):
        def fake_child(argv, **_):
            path = Path(next(x.split("=", 1)[1] for x in argv if x.startswith("--progress-file=")))
            path.write_text("private_capture_marker private_exception_text")
            raise subprocess.CalledProcessError(1, argv)

        out = io.StringIO()
        with patch("service.subprocess.run", side_effect=fake_child), contextlib.redirect_stdout(out):
            with self.assertRaises(subprocess.CalledProcessError):
                run_rank(b"{}", "auto", "auto", "pve", weapon="Private pin")
        event = json.loads(out.getvalue().split(" ", 1)[1])
        self.assertEqual((event["phase"], event["failure"]), ("worker_start", "worker_exit"))
        self.assertNotIn("private_", out.getvalue())

    def test_target_endpoint_runs_real_child_and_returns_report(self):
        # Populate only the ranker's public-data cache. Use the real WSGI route,
        # subprocess command and report renderer with a synthetic inventory.
        capture, items = fixture()
        items["302"]["displayProperties"]["name"] = "Brigand's Law"
        items["302"]["itemTypeDisplayName"] = "Sidearm"
        items["302"]["defaultDamageType"] = 2
        items["302"]["displayProperties"]["icon"] = "/common/destiny2_content/icons/sidearm.jpg"
        url = "https://www.bungie.net" + capture["manifest"]["itemPath"]
        secret = "fixture-" + "x" * 32
        raw = json.dumps(capture).encode()
        result = {}
        with tempfile.TemporaryDirectory() as folder:
            cache = Path(folder)
            (cache / (hashlib.sha256(url.encode()).hexdigest() + ".json")).write_text(json.dumps(items))
            with patch.dict(os.environ, {"BUILDCRAFT_PUBLIC_MANIFEST_CACHE": folder}):
                body = b"".join(app(secret)({
                    "PATH_INFO": "/v44/rank", "REQUEST_METHOD": "POST",
                    "HTTP_AUTHORIZATION": "Bearer " + secret, "CONTENT_TYPE": "application/json",
                    "CONTENT_LENGTH": str(len(raw)), "wsgi.input": io.BytesIO(raw),
                    "HTTP_X_BUILDCRAFT_CLASS": "auto", "HTTP_X_BUILDCRAFT_SUBCLASS": "auto",
                    "HTTP_X_BUILDCRAFT_MODE": "pve", "HTTP_X_BUILDCRAFT_PIN_WEAPON": "Brigand%27s%20Law",
                    "HTTP_X_BUILDCRAFT_TARGET_FOCUS": "all",
                    "HTTP_X_BUILDCRAFT_GEAR_ART": "links",
                }, lambda status, _: result.update(status=status)))
        self.assertEqual(result["status"], "200 OK")
        report = json.loads(body)
        self.assertEqual(report["builds"], 1)
        self.assertEqual(report["pins"]["weapon"], "Brigand's Law")
        self.assertIn("Brigand", report["html"])
        self.assertEqual(report["gearIcons"], {"302": "/common/destiny2_content/icons/sidearm.jpg"})
        self.assertEqual(report["gearArt"]["included"], 0)
        self.assertNotIn("data:image/", report["html"])
