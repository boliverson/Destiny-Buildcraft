import copy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from test_v44_refresh import fixture,WEAPON_ID
from rank_report import owned_gear_catalog
from manifest_subset import shared_public_subset
from service import app


class OwnedGear(unittest.TestCase):
    def test_catalog_groups_copies_without_private_ids(self):
        capture,items=fixture()
        items["301"]["displayProperties"]["icon"]="/common/destiny2_content/icons/fixture.jpg"
        clone=dict(capture["vault"][0],itemInstanceId="1999999999999919485")
        capture["vault"].append(clone)
        capture["components"]["instances"][clone["itemInstanceId"]]=copy.deepcopy(capture["components"]["instances"][WEAPON_ID])
        with TemporaryDirectory() as folder:
            capture_path=Path(folder)/"capture.json"; definitions=Path(folder)/"defs.json"
            capture_path.write_text(json.dumps(capture));definitions.write_text(json.dumps(items))
            listed=owned_gear_catalog(capture_path,definitions)
        match=[x for x in listed["items"] if x["name"]=="Fixture 301"]
        self.assertEqual(len(match),1)
        self.assertEqual(match[0]["copies"],2)
        self.assertEqual(match[0]["locations"],["Vault"])
        self.assertEqual(match[0]["elements"],["Void"])
        self.assertTrue(match[0]["icon"].endswith("fixture.jpg"))
        self.assertEqual({x["class"] for x in listed["items"] if x["kind"]=="armor"},{"Hunter"})
        self.assertNotIn(WEAPON_ID,json.dumps(listed))

    def test_shared_public_subset_reuses_definitions_not_capture(self):
        capture,items=fixture()
        table=json.dumps(items).encode()
        with TemporaryDirectory() as folder:
            directory=Path(folder)
            before=shared_public_subset(io.BytesIO(table),capture,directory)
            other=copy.deepcopy(capture)
            other["vault"][0]["itemInstanceId"]="1999999999999919485"
            warm=shared_public_subset(io.BytesIO(b""),other,directory)
            self.assertEqual(before,warm)
            self.assertNotIn(WEAPON_ID,next(directory.glob("*.subset")).read_text())
            other["manifest"]["version"]="next-version"
            with self.assertRaises(ValueError):
                shared_public_subset(io.BytesIO(b""),other,directory)

    def test_catalog_route_requires_ranker_authorization(self):
        calls=[]
        def runner(raw,*choices,**kwargs):
            calls.append((raw,kwargs));return {"items":[]}
        serve=app("x"*32,runner)
        params={"PATH_INFO":"/v44/owned-gear","REQUEST_METHOD":"POST","CONTENT_TYPE":"application/json",
                "CONTENT_LENGTH":"2","wsgi.input":io.BytesIO(b"{}")}
        statuses=[]
        serve(params,lambda status,headers:statuses.append(status))
        self.assertTrue(statuses[-1].startswith("401"))
        result=serve(dict(params,HTTP_AUTHORIZATION="Bearer "+"x"*32),lambda status,headers:statuses.append(status))
        self.assertTrue(statuses[-1].startswith("200"))
        self.assertEqual(json.loads(b"".join(result)),{"items":[]})
        self.assertEqual(calls,[(b"{}",{"catalog":True})])
