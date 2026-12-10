import pathlib,sys,unittest
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlparse
import json
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import dim_handoff as dim,render_report as rr
import test_v18_artifact_handoff as fixture

class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.direct=[]; self.text=""; self.in_text=False
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=="a" and attrs.get("class")=="dim-open":self.direct.append(attrs)
        if tag=="textarea" and attrs.get("class")=="dim-link":self.in_text=True
    def handle_endtag(self,tag):
        if tag=="textarea":self.in_text=False
    def handle_data(self,value):
        if self.in_text:self.text+=value

class DirectDim(unittest.TestCase):
    def test_direct_href_and_fallback_preserve_same_artifact(self):
        b,data=fixture.ArtifactHandoff().setup()
        b["dim_import"]=dim.prep(b,*dim.make_index(data))
        parser=Links();parser.feed(rr.try_panel(b))
        self.assertEqual(len(parser.direct),1)
        [attrs]=parser.direct
        self.assertEqual(urlparse(attrs["href"]).netloc,"app.destinyitemmanager.com")
        self.assertEqual(attrs["href"],dim.url(b["dim_import"]["payload"]))
        self.assertEqual(parser.text,attrs["href"])
        self.assertEqual(attrs["target"],"_blank")
        self.assertIn("noreferrer",attrs["rel"])
        payload=json.loads(parse_qs(urlparse(attrs["href"]).query)["loadout"][0])
        self.assertEqual(payload["equipped"][9]["hash"],3821685388)
        self.assertEqual(set(payload["equipped"][9]["socketOverrides"].values()),{3585856470,3585856469,2596646301,2596646296,2596646299,1319563991,1319563989})

    def test_no_direct_link_without_a_verified_gear_preview(self):
        b,_=fixture.ArtifactHandoff().setup()
        for opt in (None,dim.failure("Copy not found.")):
            b["dim_import"]=opt
            parser=Links();parser.feed(rr.try_panel(b))
            self.assertFalse(parser.direct)
