"""Edition-specific evidence grades, not a reproduction of light.gg's Appraiser."""
import datetime
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from compile_roll_evidence import norm,WISH

METHOD=("Buildcraft grades the main trait pair, not the whole roll or the weapon's gear tier. "
        "S: curator-marked god-roll pair, or a recommended pair also in the community top three. "
        "A: curated recommendation or top-three popularity. B: published #4–8 popularity only. "
        "Unrated means no verified match, not a bad roll. Popularity does not measure damage or PvP performance. "
        "S/A copies and unrated copies are held out of the cleanup list; a promising alternate pair is a reason to check the copy, not proof the perks can be equipped together.")
LIGHT_GUIDE="https://www.light.gg/announcements/76/lightgg-patch-v21-notes-popularity-ranks-roll-appraiser-item-detail-page-updates-and-more/"
GRADE={"S":3,"A":2,"B":1,"Unrated":0}

def load(path):
    if path.stat().st_size>1_000_000:raise ValueError("Roll evidence is too large.")
    index=json.loads(path.read_text())
    if not isinstance(index,dict) or not isinstance(index.get("editions"),dict):
        raise ValueError("Invalid roll evidence.")
    datetime.date.fromisoformat(index.get("date",""))
    if index.get("wishlist_url")!=WISH:raise ValueError("Unknown wishlist source.")
    for h,item in index["editions"].items():
        if not re.fullmatch(r"[1-9][0-9]{0,9}",h) or int(h)>=2**32:raise ValueError("Invalid weapon edition.")
        url=urlsplit(item["light_url"])
        if (url.scheme,url.netloc)!=("https","www.light.gg") or not url.path.startswith(f"/db/items/{h}/"):
            raise ValueError("Invalid light.gg edition URL.")
        rows=item.get("pairs",[])
        if not isinstance(rows,list) or len(rows)>100:raise ValueError("Invalid evidence pairs.")
        for row in rows:
            perks=row.get("perks",[])
            if not isinstance(perks,list) or len(perks)!=2 or any(not isinstance(x,str) or not x or len(x)>100 for x in perks) or norm(perks[0])==norm(perks[1]):
                raise ValueError("Invalid evidence traits.")
            n=row.get("rank")
            if n is not None and (type(n) is not int or not 1<=n<=8 or type(row.get("share")) not in (int,float) or not 0<=row["share"]<=100):
                raise ValueError("Invalid popularity evidence.")
            if any(type(row[k]) is not bool for k in ("curated","god") if k in row):
                raise ValueError("Invalid curated evidence.")
            if row.get("god") and not row.get("curated"):raise ValueError("God-roll flag requires curated evidence.")
    return index

def grade(row):
    rank=row.get("rank",99)
    if row.get("god") or (row.get("curated") and rank<=3):return "S"
    if row.get("curated") or rank<=3:return "A"
    return "B" if rank<=8 else "Unrated"

def score(copy,index):
    if not copy:return {"grade":"Unrated","selected":None,"alternate":None,"hold":True,"url":None}
    edition=index["editions"].get(str(copy["hash"]),{})
    equipped={norm(p) for p in copy.get("all_selected",copy["selected"])}
    all_options=equipped|{norm(p) for p in copy.get("all_options",[])}
    selected=[];alternates=[]
    for pair in edition.get("pairs",[]):
        k={norm(x) for x in pair["perks"]}
        if k<=equipped:selected.append(pair)
        elif k<=all_options and GRADE[grade(pair)]>=2:alternates.append(pair)
    def order(p):return GRADE[grade(p)],-p.get("rank",99),p.get("share",0)
    # Multiple contradictory starred pairs are not one verified equipped roll.
    s=selected[0] if len(selected)==1 else None
    a=max(alternates,key=order,default=None)
    g=grade(s) if s else "Unrated"
    return {"grade":g,"selected":s,"alternate":a,"hold":g!="B" or a is not None,
            "url":edition.get("light_url")}

def detail(check):
    def desc(p):
        pieces=[" + ".join(p["perks"])]
        if p.get("rank"):pieces.append(f'light.gg #{p["rank"]} ({p["share"]:g}%)')
        if p.get("god"):pieces.append("curated god-roll pair")
        elif p.get("curated"):pieces.append("DIM wishlist pair")
        return " · ".join(pieces)
    lines=[]
    if check["selected"]:
        lines.append((f'Buildcraft {check["grade"]}',desc(check["selected"])))
    else:lines.append(("Unrated","No verified published match for the currently selected pair."))
    if check["alternate"]:
        lines.append(("Hold for alternate",f'{grade(check["alternate"])}: '+desc(check["alternate"])+". Both perks appear in the export; check both sockets in DIM."))
    return lines

def review_flags(vault,views,index):
    if not index:return {}
    out={}
    for i,row in enumerate(vault.get("items",[])):
        if row["kind"]!="weapon":continue
        v=views[i] if i<len(views) else None
        out[i]=[score(v[side] if v else None,index) for side in ("candidate","keep")]
    return out
