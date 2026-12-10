import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"refresh"))
from test_v43_bungie_inventory import fixture,WEAPON_ID
from rank_report import generate
from manifest_stream import selected_items
from inventory import normalize_bungie
from service import app


class Refresh(unittest.TestCase):
    def test_real_ranker_and_renderer_on_synthetic_inventory(self):
        capture,items=fixture()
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
        self.assertNotIn("destinyitemmanager.com",result["html"])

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
