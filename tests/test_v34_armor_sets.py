import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
from shortlist import ARMOR_SLOTS,STATS,armor_candidates

def fixture(low=0):
    rows=[]
    def add(name,slot,base,set_name=None,exotic=False):
        rows.append({"name":name,"slot":slot,"power":550,"tier":5,"exotic":exotic,
                     "availability":"exported","set_candidate":set_name,"base":{k:base for k in STATS}})
    add("Mask of Fealty","Helmet",20,None,True)
    for slot in ARMOR_SLOTS[1:]:
        add("Solid off-set "+slot,slot,20)
        add("Exodus "+slot,slot,20-low,"Exodus Down")
        if slot in ARMOR_SLOTS[-2:]:
            add("Twofold "+slot,slot,20-low,"Twofold Crown")
    return rows

class ArmorSetPolicy(unittest.TestCase):
    def run_rank(self, rows, mode, ammo="normal"):
        pool,missing=armor_candidates(rows,"Hunter","Stasis",mode,32,0,ammo,"Mask of Fealty")
        self.assertFalse(missing)
        return pool
    def test_good_second_pair_beats_off_sets_and_four_piece_is_compared(self):
        pool=self.run_rank(fixture(),"survival")
        self.assertEqual(pool[0]["set_pattern"],"2 + 2")
        self.assertTrue({"4-piece","2-piece + off-set","2 + 2"}<={r["set_pattern"] for r in pool})
        self.assertEqual({p["pieces"] for p in pool[0]["armor_sets"]["active"]},{2})
    def test_pvp_does_not_force_lower_stats_for_unverified_bonus(self):
        pool=self.run_rank(fixture(low=12),"control")
        self.assertEqual(pool[0]["set_pattern"],"No active set")
        self.assertTrue(any(r["set_pattern"]=="2 + 2" for r in pool))
        self.assertTrue(all(p["evaluation"]=="verify playlist" for r in pool for p in r["armor_sets"]["active"]))
