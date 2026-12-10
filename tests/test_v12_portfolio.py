import pathlib,sys,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import weapon_portfolio as p

def v(a,b,c,score):
    return {"route":{"combined_score":score},"weapons":{"pieces":[dict(name=x,type=t) for x,t in zip((a,b,c),("Auto Rifle","Fusion Rifle","Machine Gun"))]}}
def g(rows,mode="PvE"):return {"mode":mode,"candidates":rows}
class Portfolio(unittest.TestCase):
    def test_near_peer_changes_front_pair_not_just_heavy(self):
        same=v("A","B","C",50);heavy=v("A","B","D",49);fresh=v("E","F","G",46)
        out=p.choice([g([same,heavy,fresh]),g([same,heavy,fresh])])
        self.assertEqual(p.foreground(out[0]["weapons"]),("a","b"))
        self.assertEqual(p.foreground(out[1]["weapons"]),("e","f"))
    def test_big_fit_gap_and_mode_boundary_keep_strong_pick(self):
        best=v("A","B","C",50);bad=v("D","E","F",24)
        r=p.choice([g([best,bad]),g([best,bad]),g([best,v("X","Y","Z",49)],"PvP")])
        self.assertEqual([r[i]["weapons"]["pieces"][0]["name"] for i in range(3)],["A","A","A"])
