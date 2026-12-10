"""Local shape benchmark: synthetic 1,000 weapons / 320 armor. No account or network."""
from copy import deepcopy
import json
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tests"))
from test_v43_bungie_inventory import fixture
from rank_report import generate

def main():
    snapshot,defs=fixture()
    c=snapshot["characters"][0]
    weapons=[snapshot["vault"][0],*c["inventory"]]
    armor=c["equipment"]
    for qty,rows,offset,variants in ((997,weapons,0,72),(315,armor,1000,40)):
        for i in range(qty):
            old=rows[i%len(rows)]
            row=deepcopy(old)
            row["bucketHash"]=138197802
            iid=str(1900000000010000000+offset+i)
            row["itemInstanceId"]=iid
            definition=10000+offset+(i%variants)
            row["itemHash"]=definition
            defs[str(definition)]=deepcopy(defs[str(old["itemHash"])])
            defs[str(definition)]["displayProperties"]["name"]="Benchmark "+str(definition)
            snapshot["vault"].append(row)
            for component in snapshot["components"].values():
                if old["itemInstanceId"] in component:
                    component[iid]=deepcopy(component[old["itemInstanceId"]])
            snapshot["components"]["instances"][iid]["primaryStat"]["value"]=380+i%70
    with TemporaryDirectory() as temp:
        s=Path(temp)/"capture.json";m=Path(temp)/"definitions.json"
        s.write_text(json.dumps(snapshot));m.write_text(json.dumps(defs))
        start=perf_counter()
        result=generate(s,"Hunter","Void","both",fixture_items=m)
        print(json.dumps({"weapons":result["weapons"],"armor":result["armor"],"setups":result["builds"],
                         "seconds":round(perf_counter()-start,2),"peakRssMiB":round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1)}))
if __name__=="__main__":
    main()
