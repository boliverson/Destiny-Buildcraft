from datetime import date
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from test_vault_copy_review import row
from render_report import html_report
from vault_display import section_views
from vault_compare import detailed_label
from vault_decisions import make

class UnifiedDecisions(unittest.TestCase):
    def setUp(self):
        index=patch("vault_slots.index",return_value={"1234":[{"smallbore"},{"steady rounds"},
                    {"rangefinder","lone wolf"},{"target lock","opening shot"}]})
        index.start()
        self.addCleanup(index.stop)
        a=row(1,"Rangefinder","Target Lock",("Smallbore*","Steady Rounds*"),rng=42)
        b=row(2,"Lone Wolf","Opening Shot",("Smallbore*","Steady Rounds*"),rng=58)
        self.vault={"scope":"Review only.","items":[{"name":a["Name"],"kind":"weapon",
                  "candidate":detailed_label(a,"weapon"),"keep":detailed_label(b,"weapon"),
                  "reason":"You give up Rangefinder."}]}
        self.views=section_views({"vault_review":self.vault},{"weapon":[a,b]})
        self.index={"date":"2026-12-10","editions":{"1234":{"light_url":"https://www.light.gg/db/items/1234/test/",
                    "pairs":[{"perks":["Rangefinder","Target Lock"],"rank":6,"share":3},
                             {"perks":["Lone Wolf","Opening Shot"],"curated":True,"god":True}]}},
                    "wishlist_url":"https://github.com/48klocs/dim-wish-list-sources/blob/master/voltron.txt"}

    def test_clear_requires_fresh_evidence_and_leaves_keeper(self):
        [g]=make(self.vault,self.views,self.index,today=date(2026,12,10))
        self.assertEqual([r["copy"]["selected"] for r in g["clear"]],[["Rangefinder","Target Lock"]])
        self.assertEqual([r["copy"]["selected"] for r in g["keep"]],[["Lone Wolf","Opening Shot"]])
        self.assertEqual(g["clear"][0]["copy"]["power"],550)
        self.assertFalse(make(self.vault,self.views,self.index,today=date(2027,3,1))[0]["clear"])
        self.assertFalse(make(self.vault,self.views,None)[0]["clear"])
        self.views[0].update(selected_collision=True)
        self.assertFalse(make(self.vault,self.views,self.index,today=date(2026,12,10))[0]["clear"])

    def test_s_alternate_protects_b_selected(self):
        self.views[0]["candidate"]["all_options"].extend(["Lone Wolf","Opening Shot"])
        [g]=make(self.vault,self.views,self.index,today=date(2026,12,10))
        self.assertFalse(g["clear"])
        self.assertTrue(any(item["check"]["alternate"] for item in g["keep"]))

    def test_default_html_has_one_vault_section(self):
        with TemporaryDirectory() as td:
            p=Path(td)/"r.html"
            html_report({"title":"Test","summary":"Summary","start_here":"Start here","builds":[],
                         "vault_review":self.vault},p,self.views)
            page=p.read_text()
        self.assertIn('<h2>Vault decisions</h2>',page)
        self.assertNotIn('Recommended removals · Review only',page)
        self.assertNotIn('Manual roll comparisons · Not removal picks',page)
