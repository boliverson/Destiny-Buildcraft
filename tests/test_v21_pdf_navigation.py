"""Exercise the legacy PDF renderer and inspect native jump destinations (optional PyMuPDF)."""
import importlib.util
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

try:
    import fitz
except ImportError:
    fitz = None

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "render_report.py"
sys.path.insert(0, str(SCRIPT.parent))
import render_report as rr


@unittest.skipUnless(fitz and importlib.util.find_spec("reportlab"), "needs PDF test tools")
class PdfNavigation(unittest.TestCase):
    def render(self, builds, return_url=None, **sections):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        data=dict(title="Test guide", summary="Snapshot summary", start_here="Read the guide.",
                  builds=builds, **sections)
        rr.validate(data)
        rr.pdf_report(data, folder / "Destiny-Buildcraft.pdf",
                      return_url=rr.checked_return_url(return_url), vault_detail=True)
        doc = fitz.open(folder / "Destiny-Buildcraft.pdf")
        self.addCleanup(doc.close)
        return doc

    def destination(self, doc, page, label, header_only=False):
        hits = []
        for link in doc[page].get_links():
            if link["kind"] != fitz.LINK_GOTO:
                continue
            box = fitz.Rect(link["from"])
            if header_only and box.y1>55:
                continue
            box.y0 -= 1
            box.y1 += 1
            if label in [line.strip() for line in doc[page].get_textbox(box).splitlines()]:
                hits.append(link)
        self.assertEqual(len(hits), 1, label)
        return hits[0]

    def assert_near_target(self, doc, link, expected):
        page = doc[link["page"]]
        top = link["to"].y
        region = fitz.Rect(0, max(0, top - 10), page.rect.width, top + 100)
        self.assertIn(expected, page.get_textbox(region))

    def test_each_same_focus_variant_targets_its_own_card(self):
        base = {key: "Test instructions." for key, _ in rr.FIELDS}
        cards = [dict(base, mode="PvE", subclass="Solar", focus="Boss damage",
                      variant=variant, name=label)
                 for variant, label in (("a", "First variant"), ("b", "Second variant"))]
        doc = self.render(cards, benchmark_appendix={"summary": "Benchmarks.", "items": []},
                          vault_review={"scope": "Review only.", "items": []})
        targets = [self.destination(doc, 0, b["name"]) for b in cards]
        for b, dest in zip(cards, targets):
            self.assert_near_target(doc, dest, b["name"])
            self.assert_near_target(doc, dest, "Back to index")
        self.assertNotEqual((targets[0]["page"], targets[0]["to"]),
                            (targets[1]["page"], targets[1]["to"]))
        for label, heading in (("Recommended removals (vault review)", "Recommended removals"),
                               ("Weapon benchmarks", "Weapon benchmarks")):
            dest=self.destination(doc, 0, label)
            self.assert_near_target(doc, dest, heading)
            self.assert_near_target(doc, dest, "Back to index")
        for page in range(len(doc)):
            back=self.destination(doc, page, "Back to index", header_only=True)
            self.assertEqual(back["page"],0)
            self.assertAlmostEqual(back["to"].y,0)
            self.assertFalse(any(l["kind"]==fitz.LINK_URI for l in doc[page].get_links()))
        self.assertNotIn("Manual roll comparisons", doc[0].get_text())

    def test_vault_only_links_both_distinct_sections(self):
        doc = self.render([], vault_review={"scope": "Review only.", "items": [],
                          "compare_groups": [{"name": "Test item", "copies": 3, "unmarked": 2}]})
        for label, heading in (("Recommended removals (vault review)", "Recommended removals"),
                               ("Manual roll comparisons", "Manual roll comparisons")):
            self.assert_near_target(doc, self.destination(doc, 0, label), heading)
        self.assertNotIn("Jump to all build variants", doc[0].get_text())
        self.assertNotIn("Weapon benchmarks", doc[0].get_text())

    def test_optional_chat_link_is_a_visible_web_link_on_each_page(self):
        url="https://chatgpt.com/dots?id=example~dot&message_id=Sentinel_sample"
        doc=self.render([],return_url=url,vault_review={"scope":"Review only.","items":[]})
        for page in doc:
            external=[l for l in page.get_links() if l["kind"]==fitz.LINK_URI]
            self.assertEqual([l["uri"] for l in external],[url])
            self.assertLess(external[0]["from"].y1,55)
            self.assertIn("Return to chat",page.get_textbox(external[0]["from"]))
        for bad in ("https://chatgpt.com.example.org/dots?id=x&message_id=y",
                    "javascript:window.close()",url+"&message_id=z"):
            with self.assertRaises(ValueError):
                rr.checked_return_url(bad)
