"""Exercise the actual hosted subprocess using only a synthetic capture and Manifest."""
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "refresh"))
import explore_memo
import service
from test_v43_bungie_inventory import fixture


class ExploreInventoryMemo(TestCase):
    def test_pve_subclass_reuses_normalized_inventory_without_changing_result(self):
        capture, definitions = fixture()
        for item in definitions.values():
            if item.get("itemType") in (2, 3):
                item.update(equippable=True, allowActions=True, nonTransferrable=False)
                item["inventory"]["tierType"] = 5
                item["displayProperties"]["icon"] = "/common/destiny2_content/icons/fixture.png"
        raw = json.dumps(capture).encode()
        key = (hashlib.sha256(raw).digest(), "Hunter", "pve")
        url = "https://www.bungie.net" + capture["manifest"]["itemPath"]
        with ExitStack() as x:
            folder = Path(x.enter_context(TemporaryDirectory()))
            x.enter_context(patch.dict(os.environ, {"BUILDCRAFT_PUBLIC_MANIFEST_CACHE": str(folder)}))
            memo = service.RecentExplore()
            x.enter_context(patch.object(service, "recent_explore", memo))
            def clean():
                if memo.expiry:
                    memo.expiry.cancel()
            x.callback(clean)
            manifest = folder / (hashlib.sha256(url.encode()).hexdigest() + ".json")
            manifest.write_text(json.dumps(definitions))
            def rank(subclass):
                return service.run_rank(raw, "Hunter", subclass, "pve", gear_links=True)
            expected = rank("Solar")
            self.assertTrue(expected["equipPreview"]["recipes"])
            self.assertTrue(expected["equipPreview"]["definitions"])
            self.assertTrue(expected["gearIcons"])
            with patch.object(memo, "get", return_value=None):
                rank("Void")
            saved = memo.get(key)
            self.assertIsNotNone(saved)
            prepared = json.loads(saved)["inventory"]
            self.assertEqual(set(prepared), {"rows", "provenance", "definitions"})
            self.assertTrue(explore_memo.prepared_inventory({"inventory": prepared}))
            # Even a path which must fail to parse cannot affect a memo hit.
            manifest.write_text("not valid JSON")
            for subset in folder.glob("*.subset"):
                subset.unlink()
            self.assertEqual(rank("Solar"), expected)
            self.assertIsNone(memo.get((b"different", "Hunter", "pve")))
            self.assertIsNone(memo.get((key[0], "Titan", "pve")))

    def test_stale_and_damaged_memos_fall_back_to_preparation(self):
        rows = {"weapon": [], "armor": []}
        def at(date):
            return {"inventory": {"rows": rows, "definitions": {},
                                  "provenance": {"captured_at": date.isoformat(), "handoff_eligible": True}}}
        now = datetime.now(timezone.utc)
        self.assertIsNotNone(explore_memo.prepared_inventory(at(now)))
        self.assertIsNone(explore_memo.prepared_inventory(at(now - timedelta(days=2))))
        self.assertIsNone(explore_memo.prepared_inventory(at(now + timedelta(minutes=6))))
        self.assertIsNone(explore_memo.prepared_inventory({"inventory": {"rows": rows}}))
        with TemporaryDirectory() as folder:
            path = Path(folder) / "memo"
            path.write_text("bad json")
            self.assertEqual(explore_memo.read(path), {})
            with patch.object(explore_memo, "MAX_MEMO", 60):
                explore_memo.write(path, {"inventory": "x" * 100, "pvp": {"test": []}})
                self.assertEqual(explore_memo.read(path), {"pvp": {"test": []}})
