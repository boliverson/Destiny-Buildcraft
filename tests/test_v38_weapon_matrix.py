from pathlib import Path
import sys
from unittest import TestCase
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import weapon_matrix as m
import build_choices as bc

def w(name, exotic=False):
    return {"name":name,"availability":"exported","type":"Primary","exotic":exotic}
class Matrix(TestCase):
    def test_checked_mix_excludes_two_exotics(self):
        seed=(w("K"),w("E"),w("H"))
        banks={k:[seed[i],w("Alternate "+k, i!=2)] for i,k in enumerate(m.SLOTS)}
        choices=m.picks(seed,banks,{},lambda r:100,lambda r:True)
        self.assertEqual(len(choices),6)
        self.assertEqual([row for _,row in choices][0],seed)
        self.assertTrue(any(sum(p!=q for p,q in zip(row,seed))==2 for _,row in choices))
        self.assertTrue(all(sum(x["exotic"] for x in row)<=1 for _,row in choices))

    def test_reject_cross_subclass_and_unreachable_pair(self):
        def b(ks,es,name,slotkeys=None):
            return {"mode":"PvE","subclass":"Void","focus":"Orb generation","name":name,
                    "setup":"Same abilities","weapon_matrix_id":"picks",
                    "weapon_copies":[f"{ks} · roll · Kinetic weapon",f"{es} · roll · Energy weapon","H · roll · Heavy weapon"]}
        init=b("K","E","Default")|{"weapon_matrix_default":True}
        step=b("K2","E","First swap")
        duo=b("K2","E2","Both swaps")
        bc.validate([init,step,duo])
        with self.assertRaises(ValueError):bc.validate([init,duo])
        with self.assertRaises(ValueError):bc.validate([init,step|{"subclass":"Solar"}])

    def test_invalid_choice_cannot_leave_grid(self):
        seed=(w("K"),w("E"),w("H"))
        banks={slot:[x] for slot,x in zip(m.SLOTS,seed)}
        banks["Power"].append(w("Incompatible"))
        self.assertEqual(m.picks(seed,banks,{},lambda r:90,lambda r:r[2]["name"]=="H"),[(90,seed)])
