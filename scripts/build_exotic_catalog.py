"""Build a portable public Exotic index from Bungie's English item component (offline input)."""
import argparse,json,pathlib
ARMOR={3448274439:"Helmet",3551918588:"Gauntlets",14239492:"Chest Armor",20886954:"Leg Armor",1585787867:"Class Item"}
WEAPON={1498876634:"KineticSlot",2465295065:"Energy",953998645:"Power"}
CLASS={0:"Titan",1:"Hunter",2:"Warlock"}
DAMAGE={1:"Kinetic",2:"Arc",3:"Solar",4:"Void",6:"Stasis",7:"Strand"}
AMMO={1:"primary",2:"special",3:"heavy"}
CLASS_ITEMS={"Relativism","Stoicism","Solipsism"}
def index(items,version):
    taken={}
    for h,r in items.items():
        category=r.get("itemType")
        if category not in (2,3) or not r.get("equippable") or not r.get("collectibleHash") or r.get("inventory",{}).get("tierType")!=6:continue
        name=r.get("displayProperties",{}).get("name")
        block=r.get("equippingBlock",{})
        bucket=block.get("equipmentSlotTypeHash")
        slot=(WEAPON if category==3 else ARMOR).get(bucket)
        if not name or not slot or category==3 and block.get("ammoType") not in AMMO or category==2 and r.get("classType") not in CLASS:continue
        sockets=r.get("sockets",{})
        perks=[]
        for socket in sockets.get("socketEntries",[]):
            plug=items.get(str(socket.get("singleInitialItemHash")),{})
            info=plug.get("displayProperties",{})
            if plug.get("itemTypeDisplayName")=="Intrinsic" and info.get("name") and info.get("description") and not (name in CLASS_ITEMS):
                perks.append({"name":info["name"],"effect":info["description"]})
        row={"name":name,"hash":str(h),"type":r.get("itemTypeDisplayName") or slot,"slot":slot,"intrinsics":perks[:2]}
        if category==3:
            row.update(ammo=AMMO[block["ammoType"]],element=DAMAGE.get(r.get("defaultDamageType")))
        else:row.update(cls=CLASS[r["classType"]])
        key=(category,row.get("cls"),name.casefold())
        previous=taken.get(key)
        # Prefer a filled intrinsic and newer collectible within a same-name set.
        if not previous or bool(perks)>=bool(previous["intrinsics"]):taken[key]=row
    return {"version":version,"source":"https://www.bungie.net/Platform/Destiny2/Manifest/",
            "items":sorted(taken.values(),key=lambda x:(x.get("cls",""),x["name"]))}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("items",type=pathlib.Path);p.add_argument("output",type=pathlib.Path);p.add_argument("--version",required=True)
    args=p.parse_args()
    obj=index(json.loads(args.items.read_text()),args.version)
    args.output.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n")
