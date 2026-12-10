import base64
import copy
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from wsgiref.simple_server import make_server

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"refresh"))
from test_v43_bungie_inventory import fixture,WEAPON_ID
from rank_report import generate
import shortlist
from manifest_stream import selected_items
from manifest_cache import public_manifest
from public_art import thumbnails
from inventory import normalize_bungie
from service import app, QuietHandler, ResponsiveServer


class Refresh(unittest.TestCase):
    def test_real_ranker_and_renderer_on_synthetic_inventory(self):
        capture,items=fixture()
        for raw in items.values():
            if raw.get("itemType") in (2, 3):
                raw.update(equippable=True, allowActions=True, nonTransferrable=False)
                raw["inventory"]["tierType"] = 5
        with tempfile.TemporaryDirectory() as folder:
            p=pathlib.Path(folder)
            profile=p/"profile.json"; manifest=p/"manifest.json"
            profile.write_text(json.dumps(capture));manifest.write_text(json.dumps(items))
            result=generate(profile,"Hunter","Void","both",fixture_items=manifest)
        self.assertEqual(result["weapons"],3)
        self.assertEqual(result["armor"],5)
        self.assertGreaterEqual(result["builds"],6)
        self.assertIn("Fresh Bungie builds",result["html"])
        self.assertIn("PvE",result["html"]);self.assertIn("PvP",result["html"])
        self.assertIn("No clear recommendations",result["html"])
        self.assertNotIn(WEAPON_ID,result["html"])
        inputs=result["equipPreview"]
        self.assertEqual(len(inputs["recipes"]), result["builds"])
        self.assertEqual({row["slot"] for row in inputs["recipes"][0]},
                         {"Kinetic","Energy","Heavy","Helmet","Arms","Chest","Legs","Class item"})
        self.assertEqual(set(inputs["definitions"]), {"301","302","303","400","401","402","403","404"})
        self.assertEqual(result["html"].count("<!--equip-preview:"),result["builds"])
        self.assertNotIn("destinyitemmanager.com",result["html"])

    def test_exotic_weapon_is_compared_in_pve_and_pvp_without_requiring_one(self):
        capture, items = fixture()
        vault = capture["vault"]
        for item in items.values():
            if item.get("itemType") in (2, 3):
                item.update(equippable=True, allowActions=True, nonTransferrable=False)
                item["inventory"]["tierType"] = 5
        # More same-frame Legendaries than fit in the ordinary candidate slice.
        for n in range(810, 839):
            iid = str(1900000000000010000+n)
            items[str(n)] = copy.deepcopy(items["301"])
            items[str(n)]["displayProperties"]["name"] = f"Test Legendary {n}"
            vault.append(dict(vault[0], itemHash=n, itemInstanceId=iid))
            for component in capture["components"].values():
                if WEAPON_ID in component: component[iid] = copy.deepcopy(component[WEAPON_ID])
        exotic_iid = str(1900000000000010838)
        items["838"]["displayProperties"]["name"] = "Test Exotic Pulse"
        items["838"]["inventory"].update(tierTypeName="Exotic",tierType=6)
        capture["components"]["instances"][exotic_iid]["gearTier"] = 1
        capture["components"]["sockets"].pop(exotic_iid, None)
        capture["components"]["reusablePlugs"].pop(exotic_iid, None)
        capture["components"]["stats"].pop(exotic_iid, None)
        from inventory import normalize_bungie
        inv = normalize_bungie(capture, items)
        with tempfile.TemporaryDirectory() as folder:
            p = pathlib.Path(folder)
            profile, manifest = p/"profile.json", p/"manifest.json"
            profile.write_text(json.dumps(capture)); manifest.write_text(json.dumps(items))
            ranked = shortlist.rank([str(profile),"--class","Hunter","--subclass","Void","--mode","both",
                                     "--owned-exotics-only","--weapon-matrix"], inventory_override=inv)
            result = generate(profile,"Hunter","Void","both",fixture_items=manifest,include_art=False)
        for group in ranked["groups"]:
            default = group["recommendations"]["performance"]
            self.assertFalse(any(w["exotic"] for w in default["weapons"]["pieces"]))
            compare = group["weapon_rarity_peer"]
            self.assertIsNotNone(compare)
            self.assertEqual([w["name"] for w in compare["weapons"]["pieces"] if w["exotic"]],
                             ["Test Exotic Pulse"])
            self.assertEqual(len(compare["armor"]["pieces"]),5)
        self.assertIn("Why this weapon setup?",result["html"])
        self.assertIn("does not model this Exotic",result["html"])
        self.assertIn("does not have a curated rating",result["html"])
        self.assertIn("Try Test Exotic Pulse",result["html"])
        self.assertNotIn(exotic_iid,result["html"])
        self.assertTrue(result["equipPreview"]["definitions"]["838"]["exotic"])
        self.assertTrue(any(recipe and any(p["id"]==exotic_iid for p in recipe)
                            for recipe in result["equipPreview"]["recipes"]))

    def test_all_subclasses_use_one_inventory_and_return_filtered_cards(self):
        capture, items = fixture()
        with tempfile.TemporaryDirectory() as folder:
            p = pathlib.Path(folder)
            profile, manifest = p/"profile.json", p/"manifest.json"
            profile.write_text(json.dumps(capture)); manifest.write_text(json.dumps(items))
            result = generate(profile, "Hunter", "all", "both", fixture_items=manifest, include_art=False)
        self.assertEqual(result["subclasses"], ["Solar","Arc","Void","Stasis","Strand","Prismatic"])
        self.assertEqual((result["weapons"], result["armor"]), (3, 5))
        self.assertGreaterEqual(result["builds"], 36)
        for subclass in result["subclasses"]:
            self.assertIn(f'data-subclass="{subclass.lower()}"', result["html"])
        self.assertEqual(result["gearArt"], {"included": 0, "requested": 0})

    def test_streamed_manifest_matches_full_normalization(self):
        capture,items=fixture()
        items["999999"]={"displayProperties":{"name":"Unreferenced 文字"}, "unused":"x"*60}
        data=json.dumps(items,ensure_ascii=False).encode()
        selected=selected_items(io.BytesIO(data),capture,chunk_size=17)
        self.assertNotIn("999999",selected)
        self.assertEqual(normalize_bungie(capture,selected).rows,normalize_bungie(capture,items).rows)
        for bad in (data[:-1],data+b"!",b'{"301":{} ,}'):
            with self.assertRaises(ValueError): selected_items(io.BytesIO(bad),capture,chunk_size=17)
        with self.assertRaisesRegex(ValueError,"size limit"):
            selected_items(io.BytesIO(data),capture,limit=40)

    def test_manifest_cache_reuses_only_valid_public_version(self):
        capture, items = fixture()
        payload = json.dumps(items).encode()
        first_calls = []
        def fetch(url, timeout):
            first_calls.append(url)
            return io.BytesIO(payload if url.endswith("/1.json") else payload[:-1])
        with tempfile.TemporaryDirectory() as folder:
            cache = pathlib.Path(folder)
            f = "https://www.bungie.net/1.json"
            def read(url):
                with public_manifest(url, cache, fetch) as source:
                    return selected_items(source, capture)
            original = read(f)
            separate_capture = {"vault":[{"itemHash": 302}]}
            with public_manifest(f, cache, fetch) as source:
                different = selected_items(source, separate_capture)
            self.assertEqual(different, {"302": original["302"]})
            self.assertEqual(first_calls, [f])
            self.assertEqual(next(cache.glob("*.json")).read_bytes(), payload)
            changed = "https://www.bungie.net/2.json"
            with self.assertRaises(ValueError):
                read(changed)
            with self.assertRaises(ValueError):
                read(changed)
            self.assertEqual(first_calls, [f, changed, changed])
            self.assertEqual(len(list(cache.iterdir())), 1)
            with public_manifest(changed, cache, lambda *a, **kw: io.BytesIO(payload)) as source:
                self.assertEqual(selected_items(source, capture), original)
            self.assertEqual(len(list(cache.iterdir())), 1)
            self.assertEqual(next(cache.glob("*.json")).read_bytes(), payload)

    def test_health_is_available_during_rank_and_second_rank_does_not_overlap(self):
        started = threading.Event()
        release = threading.Event()
        token = "synthetic-secret".ljust(32, "-")
        results = []
        def runner(*_):
            started.set()
            if not release.wait(8):
                raise RuntimeError("Test failed to release rank")
            return {"finished": True}
        with make_server("127.0.0.1", 0, app(token, runner), server_class=ResponsiveServer,
                         handler_class=QuietHandler) as server:
            serving = threading.Thread(target=server.serve_forever, daemon=True)
            serving.start()
            origin = f"http://127.0.0.1:{server.server_port}"
            def rank():
                r = Request(origin+"/v44/rank", data=b"{}", headers={
                    "Content-Type":"application/json","Authorization":"Bearer "+token,
                    "X-Buildcraft-Class":"Hunter","X-Buildcraft-Subclass":"Void","X-Buildcraft-Mode":"both"})
                with urlopen(r, timeout=7) as response:
                    results.append(json.load(response))
            first = threading.Thread(target=rank, daemon=True)
            first.start()
            try:
                self.assertTrue(started.wait(4))
                with urlopen(origin+"/healthz", timeout=2) as response:
                    self.assertTrue(json.load(response)["concurrentHealthChecks"])
                    self.assertEqual(response.headers.get("X-Buildcraft-Ranker"), "1")
                with self.assertRaises(HTTPError) as rejected:
                    rank()
                self.assertEqual(rejected.exception.code, 503)
                self.assertFalse(results)
            finally:
                release.set()
                first.join(6)
                server.shutdown()
                serving.join(3)
            self.assertEqual(results, [{"finished": True}])

    def test_exact_manifest_weapon_and_armor_art_embeds_without_account_data(self):
        capture,items=fixture()
        icons={301:"/common/destiny2_content/icons/test_weapon.png",400:"/common/destiny2_content/icons/test_armor.png"}
        for item,path in icons.items():
            items[str(item)]["displayProperties"]["icon"]=path
        items["302"]["displayProperties"]["icon"]="https://elsewhere.invalid/help.svg"
        icon=base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jXfoAAAAASUVORK5CYII=")
        calls=[]
        def art(planned):
            self.assertEqual(planned,icons)
            calls.append(planned)
            return {item:icon for item in planned}
        with tempfile.TemporaryDirectory() as folder:
            source=pathlib.Path(folder)/"synthetic.json"
            defs=pathlib.Path(folder)/"items.json"
            source.write_text(json.dumps(capture));defs.write_text(json.dumps(items))
            got=generate(source,"Hunter","Void","both",fixture_items=defs,art_fetch=art)
            missing=generate(source,"Hunter","Void","both",fixture_items=defs,art_fetch=lambda _: {})
        self.assertEqual(len(calls),1)
        self.assertEqual(got["gearArt"], {"included": 2, "requested": 2})
        self.assertIn("art-301{background-image:url(data:image/png",got["html"])
        self.assertIn("art-400{background-image:url(data:image/png",got["html"])
        self.assertNotIn("/common/destiny2_content/icons/",got["html"])
        self.assertNotIn(WEAPON_ID,got["html"])
        self.assertEqual(got["builds"],missing["builds"])
        self.assertIn("Fixture 301",missing["html"])
        self.assertNotIn("data:image/png",missing["html"])
        class Fake:
            def open(self,url,timeout):
                self_url=url
                if self_url!="https://www.bungie.net"+icons[301]:
                    raise OSError("simulated offline icon")
                return io.BytesIO(icon)
        self.assertEqual(thumbnails(icons,opener=Fake()),{301:icon})

    def test_service_does_not_forward_secret_or_run_unauthorized_work(self):
        seen=[]
        def runner(*args):
            seen.append(args)
            return {"builds":6}
        service=app("test-"+"a"*32,runner)
        e={"PATH_INFO":"/v44/rank","REQUEST_METHOD":"POST","CONTENT_LENGTH":"2","CONTENT_TYPE":"application/json",
           "wsgi.input":io.BytesIO(b"{}"),"HTTP_X_BUILDCRAFT_CLASS":"Hunter","HTTP_X_BUILDCRAFT_SUBCLASS":"Void","HTTP_X_BUILDCRAFT_MODE":"both"}
        def call(**kwargs):
            out={}
            def started(status,headers):out.update(status=status,headers=dict(headers))
            out["body"]=b"".join(service(dict(e,**kwargs),started))
            return out
        self.assertEqual(call()["status"],"401 Unauthorized")
        self.assertFalse(seen)
        auth={"HTTP_AUTHORIZATION":"Bearer test-"+"a"*32}
        self.assertEqual(call(**auth,CONTENT_LENGTH="9999999999999")["status"],"413 Payload Too Large")
        self.assertEqual(call(**auth,HTTP_X_BUILDCRAFT_CLASS="invalid")["status"],"400 Bad Request")
        got=call(**auth)
        self.assertEqual(got["status"],"200 OK")
        self.assertEqual(got["headers"]["Cache-Control"],"no-store")
        self.assertEqual(seen,[(b"{}","Hunter","Void","both")])
        def timeout(*_):raise subprocess.TimeoutExpired("private-command",80)
        service=app("test-"+"a"*32,timeout)
        error=call(**auth,**{"wsgi.input":io.BytesIO(b"{}")})
        self.assertEqual(error["status"],"504 Gateway Timeout")
        self.assertNotIn(b"private-command",error["body"])
