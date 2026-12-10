#!/usr/bin/env python3
"""Render a curated Buildcraft JSON report to PDF and an offline HTML build browser."""
import argparse, base64, collections, datetime, html, io, json, pathlib, re, sys
from urllib.parse import parse_qs, urlsplit
from artifact_advisor import INDEX as ARTIFACT_INDEX
from subclass_advisor import CATALOG
import item_art, pvp_fit
from functools import lru_cache
import armor_mods, build_choices, dim_handoff, private_crucible, vault_display, vault_manual, vault_community, vault_decisions, vault_slots, vault_build_guard, weapon_perks
ARTIFACT_BOARD={a["name"]:{p["name"]:p["tier"] for p in a["perks"]} for a in ARTIFACT_INDEX["artifacts"]}

ELEMENTS=("Solar","Arc","Void","Stasis","Strand","Prismatic")
FOCUSES={"PvE":("Survivability","Boss damage","Orb generation"),"PvP":("Duels","Zone control","Mobility")}
SITUATIONS=("Solo","Fireteam","Ranged boss","Close range","Mixed lanes","Open lanes","Tight map","No adds","Add-heavy","Hard PvE","3v3","6v6","Zone control","Trials","Competitive")
FIELDS=(("setup","Subclass"),("armor","Armor"),("weapons","Weapons"),("mods","Stat priorities"),("rotation","How to play"),("tradeoff","Tradeoff"))
RECOMMENDATION_ROLES={"performance":"Best estimated fit", "variety":"Alternative playstyle",
                      "ready":"Confirmed-gear option", "experimental":"Experimental"}
COLORS={"Solar":"#a54726","Arc":"#166b95","Void":"#674b91","Stasis":"#3a5ca1","Strand":"#246748","Prismatic":"#983e75"}
esc=lambda x:html.escape(str(x),quote=True)

def validate(d):
    def require(s,where,size=2200):
        if not isinstance(s,str) or not s.strip() or len(s)>size:raise ValueError("Invalid "+where)
    require(d.get("title"),"title",110)
    require(d.get("summary"),"summary",1600)
    require(d.get("start_here"),"start_here",1300)
    if not isinstance(d.get("builds"),list) or len(d["builds"])>480 or not d["builds"] and d.get("vault_review") is None:raise ValueError("Provide 1 to 480 full setups, or a standalone vault review.")
    if d.get("dim_private") not in (None,True):raise ValueError("Invalid personal DIM handoff flag.")
    seen=set()
    for b in d["builds"]:
        if "dim_import" in b:
            if not d.get("dim_private"):raise ValueError("DIM copy references require a personal report.")
            dim_handoff.validate_import(b["dim_import"])
        k=b.get("mode"),b.get("subclass"),b.get("focus")
        m,e,f=k
        variant=b.get("variant")
        if variant is not None:require(variant,"build variant",100)
        if "weapon_matrix_id" in b:
            if not isinstance(b["weapon_matrix_id"],str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,72}",b["weapon_matrix_id"]):
                raise ValueError("Invalid weapon matrix family identifier.")
            if "matrix_replacement_note" in b:require(b["matrix_replacement_note"],"same-slot replacement note",360)
            if "dim_import" in b:
                allowed={dim_handoff.SLOT_LABELS[slot]:name for slot,(name,reason) in dim_handoff.intended_gear(b,{}).items()
                         if reason in ("collections","spirit_pair")}
                actual={x["slot"]:x["name"] for x in b["dim_import"]["readiness"]["gear"] if x["status"]!="staged"}
                if actual!=allowed or dim_handoff.gear_count(b["dim_import"]["payload"])!=8-len(allowed):
                    raise ValueError("Uncertain gear in matrix: only named Collections items may be omitted.")
        if "choice_label" in b or "choice_summary" in b:
            require(b.get("choice_label"),"choice label",55)
            require(b.get("choice_summary"),"choice summary",190)
        key=(*k,variant)
        if e not in ELEMENTS or f not in FOCUSES.get(m,()) or key in seen:raise ValueError(f"Invalid or repeated build: {k}")
        seen.add(key)
        require(b.get("name"),"build name",110)
        if "recommendation_role" in b and b["recommendation_role"] not in RECOMMENDATION_ROLES:
            raise ValueError("Unknown build recommendation role.")
        for field,label in FIELDS:require(b.get(field),field)
        if "armor_effects" in b:require(b["armor_effects"],"armor_effects",1500)
        for field,maximum in (("armor_copies",5),("weapon_copies",3)):
            if field in b:
                values=b[field]
                if not isinstance(values,list) or len(values)>maximum:raise ValueError(f"Expected at most {maximum} player-facing {field} labels.")
                for value in values: require(value,field,1000)
        sets=b.get("armor_sets")
        if sets is not None:
            if not isinstance(sets,dict) or not isinstance(sets.get("active"),list) or len(sets["active"])>6:
                raise ValueError("Expected an armor_sets object with an active list.")
            require(sets.get("note"),"set bonus audit note",500)
            if sets.get("pattern") not in (None,"4-piece","2 + 2","2-piece + off-set","No active set"):
                raise ValueError("Unknown armor-set layout.")
            seen_set=set()
            for pick in sets["active"]:
                for field in ("set","name","trigger","effect","evaluation"):require(pick.get(field),"set "+field,400)
                count, pieces=pick.get("equipped"),pick.get("pieces")
                key=(pick["set"],pieces)
                if type(count) is not int or type(pieces) is not int or pieces not in (2,4) or not pieces<=count<=5 or key in seen_set:
                    raise ValueError("Set bonus does not meet the piece threshold or is repeated.")
                seen_set.add(key)
            if sum(max(x["equipped"] for x in sets["active"] if x["set"]==name) for name in {x["set"] for x in sets["active"]})>5:
                raise ValueError("Set bonus audit counts more than five pieces.")
        choice=b.get("weapon_choice")
        if choice is not None:
            if m!="PvE" or not isinstance(choice,dict) or set(choice)!={"exotic","legendary","catalyst","verdict"}:
                raise ValueError("Weapon choice is a four-field PvE comparison.")
            for key,note in choice.items():require(note,"weapon choice "+key,650)
        perf=b.get("weapon_performance",[])
        if not isinstance(perf,list) or len(perf)>6:raise ValueError("Use up to six benchmark entries per build.")
        for row in perf:
            require(row.get("label"),"benchmark label",140)
            require(row.get("result"),"benchmark result",700)
            if row.get("mode")!=m:raise ValueError("Do not mix PvE damage and Crucible TTK.")
        fit=b.get("subclass_fit")
        if fit is not None:
            tree=CATALOG["classes"].get(fit.get("class"),{}).get(e,{})
            if not tree:raise ValueError("Unknown class/subclass in subclass_fit.")
            require(fit.get("availability"),"ability availability",350)
            require(fit.get("why"),"subclass synergy",600)
            require(fit.get("swap_note"),"subclass swap note",450)
            if fit.get("super") not in {x["name"] for x in tree["supers"]}:raise ValueError("Super does not belong to this subclass.")
            if fit.get("grenade") not in {x["name"] for x in tree["grenades"]}:raise ValueError("Grenade does not belong to this subclass.")
            aspects=fit.get("aspects")
            aspect_slots={x["name"]:x["slots"] for x in tree["aspects"]}
            if not isinstance(aspects,list) or len(aspects)!=2 or len(set(aspects))!=2 or any(x not in aspect_slots for x in aspects):raise ValueError("Use two different Aspects legal for this subclass.")
            frags=fit.get("fragments")
            allowed={x["name"] for x in tree["fragments"]}
            capacity=sum(aspect_slots[x] for x in aspects)
            if fit.get("fragment_slots")!=capacity or not isinstance(frags,list) or len(frags)>capacity:raise ValueError("Illegal Fragment slot count.")
            seen_fragments=set()
            for pick in frags:
                name=pick.get("name")
                if name not in allowed or name in seen_fragments:raise ValueError("Illegal or repeated Fragment.")
                seen_fragments.add(name)
                require(pick.get("effect"),"Fragment effect",360)
            swap=fit.get("swap")
            if swap:
                if swap.get("replace") not in seen_fragments or swap.get("name") not in allowed-seen_fragments:raise ValueError("Illegal Fragment swap.")
                require(swap.get("effect"),"Fragment swap effect",360)
        if "armor_mods" in b:armor_mods.validate(b["armor_mods"])
        a=b.get("artifact")
        if a is not None:
            for key in ("status","fallback"):require(a.get(key),"artifact "+key,850)
            if a["status"] not in ("recommended","conditional","disabled","unknown"):raise ValueError("Unrecognized artifact status.")
            picks=a.get("picks",[])
            if not isinstance(picks,list) or len(picks)>7:raise ValueError("Use at most seven artifact perks.")
            if a["status"] in ("disabled","unknown") and picks:raise ValueError("Do not make artifact selections when disabled or unknown.")
            if a["status"] in ("recommended","conditional"):
                require(a.get("name"),"artifact name",150)
                if len(picks)!=7:raise ValueError("An enabled Artifact plan needs exactly seven legal perks. Rerank with the current Artifact advisor.")
            if b["mode"]=="PvP" and any(x in b.get("situations",[]) for x in ("Trials","Competitive")) and picks:raise ValueError("Artifacts are disabled in Trials and Competitive.")
            for o in picks:
                if o.get("tier") not in (1,2,3):raise ValueError("Artifact perk tier must be 1, 2 or 3.")
                require(o.get("name"),"artifact perk name",150)
                require(o.get("effect"),"artifact perk effect",360)
            if picks:
                board=ARTIFACT_BOARD.get(a.get("name"),{})
                if any(board.get(o["name"])!=o["tier"] for o in picks):raise ValueError("A perk does not belong to the named artifact at that tier.")
            if len({o["name"].casefold() for o in picks})!=len(picks) or sum(o["tier"]>=2 for o in picks)>5 or sum(o["tier"]==3 for o in picks)>2:raise ValueError("Illegal artifact perk selection.")
        options=b.get("weapon_options",[])
        if not isinstance(options,list) or len(options)>4:raise ValueError("Use at most four weapon alternatives per build.")
        for option in options:
            for f in ("label","weapons","tradeoff"):require(option.get(f),"weapon option "+f,800)
        if "pvp_map" in b or "pvp_why" in b:
            if b["mode"]!="PvP" or b.get("pvp_map") not in pvp_fit.LABEL.values():
                raise ValueError("PvP fit needs a known PvP map style.")
            require(b.get("pvp_why"),"PvP fit reason",450)
        t=b.get("situations",[])
        if not isinstance(t,list) or any(x not in SITUATIONS for x in t):raise ValueError("Unrecognized situation tag.")
    build_choices.validate(d["builds"])
    bench=d.get("benchmark_appendix")
    if bench is not None:
        require(bench.get("summary"),"benchmark scope",1200)
        rows=bench.get("items")
        if not isinstance(rows,list) or len(rows)>30:raise ValueError("Use up to 30 benchmark entries.")
        for row in rows:
            require(row.get("label"),"benchmark label",150)
            require(row.get("result"),"benchmark result",700)
            if row.get("mode") not in FOCUSES:raise ValueError("Unknown benchmark mode.")
    vault=d.get("vault_review")
    if vault is not None:
        require(vault.get("scope"),"vault scope",800)
        counts=vault.get("coverage")
        if counts is not None:
            if not isinstance(counts,dict) or set(counts)!=set(VAULT_COUNTS) or any(
                    type(n) is not int or not 0<=n<=100_000 for n in counts.values()):
                raise ValueError("Invalid vault review coverage counts.")
        rows=vault.get("items")
        if not isinstance(rows,list) or len(rows)>30:raise ValueError("Use up to 30 copy-specific review candidates.")
        for row in rows:
            for k in ("name","candidate","keep","reason"):require(row.get(k),"vault "+k,1300)
            for k in ("confidence","build_status"):
                if k in row:require(row[k],"vault "+k,210)
            if row.get("kind") not in ("weapon","armor"):raise ValueError("Unknown vault item type.")
        groups=vault.get("compare_groups",[])
        if not isinstance(groups,list) or len(groups)>8:raise ValueError("Invalid manual roll groups.")
        for group in groups:
            require(group.get("name"),"manual group name",150)
            for k in ("copies","unmarked"):
                if type(group.get(k)) is not int or not 0<=group[k]<=100000:raise ValueError("Invalid manual group size.")
            if "rolls" not in group:continue
            if any(type(group.get(k)) is not int or not 2<=group[k]<=100000 for k in ("edition_count","distinct_count")):
                raise ValueError("Invalid manual edition size.")
            rolls=group["rolls"]
            if not isinstance(rolls,list) or not 2<=len(rolls)<=3:raise ValueError("Expected two or three manual example rolls.")
            def texts(values):
                if not isinstance(values,list) or len(values)>24:raise ValueError("Invalid manual roll cues.")
                for t in values:require(t,"manual roll cue",160)
            for roll in rolls:
                if type(roll.get("lookalikes")) is not bool:raise ValueError("Invalid copy collision flag.")
                for k in ("other_options","only_here","extra_cues"):texts(roll.get(k))
                copy=roll.get("copy",{})
                for k in ("selected","fitted","stats"):texts(copy.get(k))
                for k in ("element","type","frame","masterwork"):
                    if not isinstance(copy.get(k),str) or len(copy[k])>160:raise ValueError("Invalid copy detail.")
                for k in ("power","tier","hash"):
                    if k not in copy or (copy[k] is not None and (type(copy[k]) is not int or not 0<=copy[k]<2**32)):
                        raise ValueError("Invalid copy numeric cue.")
                roles=roll.get("roles")
                if not isinstance(roles,list) or len(roles)>3:raise ValueError("Invalid manual perk leads.")
                alternate=roll.get("alternate")
                if alternate is not None:
                    if not isinstance(alternate,dict):raise ValueError("Invalid alternate roll lead.")
                    roles=[*roles,alternate]
                for role in roles:
                    if role.get("role") not in vault_manual.ROLES:raise ValueError("Unknown manual role.")
                    texts(role.get("cues"))
    access=d.get("exotic_access")
    if access is not None:
        if access.get("policy") not in ("assume_access","export_only"):raise ValueError("Unknown Exotic policy.")
        for name in access.get("excluded",[]):require(name,"excluded Exotic",150)
    observed=d.get("observed_rotation_evidence")
    if observed is not None:
        require(observed.get("scope"),"observed rotation scope",1000)
        require(observed.get("sheet"),"rotation source tab",100)
        if not isinstance(observed.get("rows"),list) or len(observed["rows"])>20:raise ValueError("Use up to 20 observed rotations.")
        for row in observed["rows"]:
            for k in ("name","target","fit"):require(row.get(k),"observed "+k,600)
            for k in ("dps10","dps20"):
                n=row.get(k)
                if n is not None and (type(n) not in (float,int) or not 0<n<1e9):raise ValueError("Invalid observed-window DPS.")
    for x in d.get("sources",[]):
        require(x.get("name"),"source name",130)
        u=urlsplit(x.get("url",""))
        if u.scheme!="https" or not u.hostname or u.username or u.password:raise ValueError("Sources must use ordinary HTTPS links.")

def set_lines(b):
    sets=b.get("armor_sets")
    if sets is not None:
        for x in sets["active"]:
            yield f'{x["set"]} ({x["equipped"]} pieces, {x["pieces"]}-piece {x["name"]}): {x["trigger"]} → {x["effect"]}. {x["evaluation"]}'
        yield sets["note"]

def access_line(d):
    a=d.get("exotic_access")
    if a is None:return ""
    label=("Assumed Exotic access for items not in DIM. Check unlocks and Collections eligibility; Catalyst and rolled stats are not assumed."
           if a["policy"]=="assume_access" else "Inventory-confirmed Exotics only.")
    return label+" Excluded: "+(", ".join(a.get("excluded",[])) or "None")+"."

def observation_text(row):
    fmt=lambda n: f"{n:,.1f}" if n is not None else "not reported"
    gears=", ".join(f"{n} ({'assumed access' if availability=='assumed' else 'in DIM'})" for n,availability in row.get("availability",{}).items())
    requirements="; ".join(str(row[k]).replace("\n",", ") for k in ("artifact","team_or_other") if row.get(k) not in (None,"N/A","/"))
    return (f'{row["target"]}: 10s DPS {fmt(row.get("dps10"))}, 20s DPS {fmt(row.get("dps20"))}. '
            + (f'Gear: {gears}. ' if gears else "") + (f'Test conditions: {requirements}. ' if requirements else "") + row["fit"])

def socket_text(plan):
    for slot in armor_mods.SLOTS:
        row=plan[slot]
        parts=[f"{name} ({armor_mods.MODS[name]['cost']})" for name in row["mods"]]
        if row.get("stat_mod"):
            stat=row["stat_mod"]
            parts.append(f"{stat} ({armor_mods.MODS[stat]['cost']}, stat socket)")
        used=armor_mods.budget(row)
        cap=row.get("capacity")
        energy=f"{used}/{cap} energy" if cap is not None else f"{used} energy; check your cap"
        if row.get("energy_policy")=="target" and row.get("current_capacity")!=cap:
            current=row.get("current_capacity")
            energy+=f" target; {current} now" if current is not None else " target; current cap unknown"
        yield slot, "; ".join(parts) or "No mod needed", energy, row.get("note","")

def display_order(b):
    return tuple(FOCUSES).index(b["mode"]),ELEMENTS.index(b["subclass"]),FOCUSES[b["mode"]].index(b["focus"])

CSS="""
:root{color-scheme:light;--base:#f4f7fa;--paper:#fff;--ink:#122536;--muted:#42566a;--line:#d3dfe8;--accent:#115c64}*{box-sizing:border-box}html{scroll-padding-top:1rem}body{margin:0;background:var(--base);color:var(--ink);font:16px/1.52 system-ui,sans-serif}main{max-width:70rem;margin:auto;padding:1.15rem}.hero{padding:clamp(1.2rem,4vw,2.35rem);background:#112a3a;color:#fff;border-radius:1rem}.hero h1{margin:.28rem 0 .65rem;line-height:1.12;font-size:clamp(2rem,6vw,3.6rem);max-width:25ch}.hero p{margin:0;max-width:68ch;color:#dbe6ee}.kicker{font-size:.8rem;letter-spacing:.12em;text-transform:uppercase;font-weight:700;color:#a7e0da}.start,.filter,.build,.sources{background:var(--paper);border:1px solid var(--line);border-radius:.85rem;padding:1rem}.start{margin-top:1rem}.start h2,.filter h2,.sources h2{margin:0 0 .4rem}.start p{margin:0}.filter{margin:1rem 0;display:grid;gap:.7rem}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(10.5rem,1fr));gap:.7rem}.filter label{display:grid;gap:.3rem;font-size:.9rem;font-weight:650}select,input,button{font:inherit;color:var(--ink);min-height:44px;border:1px solid #aec4d1;border-radius:.5rem;background:#fff;padding:.4rem .55rem;min-width:0}button{cursor:pointer}.actions{display:flex;gap:.5rem;flex-wrap:wrap}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,23rem),1fr));gap:1rem;align-items:start}.build{min-width:0;border-top:.3rem solid var(--stripe)}.tags{display:flex;gap:.35rem;flex-wrap:wrap;margin:.15rem 0 .5rem}.tag{border-radius:25px;background:#e9f2f6;padding:.12rem .5rem;font-size:.8rem;font-weight:650}.build h2{margin:.2rem 0;line-height:1.2}.build dl{margin:.65rem 0 0}.build dt{font-size:.83rem;font-weight:750;margin:.55rem 0 .08rem;color:#36516a}.build dd{margin:0;overflow-wrap:anywhere}.muted{color:var(--muted)}[hidden]{display:none!important}a{color:var(--accent)}.sources{margin:1rem 0}.sources ul{margin:.2rem 0;padding-left:1.2rem}:focus-visible{outline:3px solid #227477;outline-offset:2px}@media print{.filter,button{display:none!important}body{background:white;color:black}.hero{background:white;color:black;border:1px solid #9eadb0}.hero p,.kicker{color:#222}.cards{display:block}.build{break-inside:avoid;margin:.6rem 0}[hidden]{display:block!important}#empty{display:none!important}}
"""
CSS+="""
.dim-try{margin:.7rem 0 .3rem;padding:.7rem;border-radius:.6rem;background:#eef7f7;overflow-wrap:anywhere}
.dim-open{display:inline-flex;align-items:center;min-height:44px;padding:.35rem .75rem;background:#115c64;color:white;border-radius:.5rem;text-decoration:none;font-weight:700}
.dim-fallback summary{cursor:pointer;padding:.38rem 0;color:var(--accent);font-weight:600}
.dim-preview-note{font-size:.9rem;color:var(--muted)}
.dim-link{width:100%;font:inherit;min-height:5rem;resize:vertical;margin:.4rem 0}
.dim-try p{margin:.35rem 0}.dim-actions{align-items:center}
@media print{.dim-try,.dim-private{display:none!important}}
"""
CSS+="""
.report-nav{position:sticky;top:0;z-index:1;display:flex;gap:.55rem;padding:.45rem 0;
  background:var(--base);margin:0 0 .75rem}.report-nav a{display:inline-flex;align-items:center;
  min-height:44px;padding:.35rem .9rem;border-radius:.55rem;background:#e0eef0;font-weight:720}
#builds,#vault-decisions{scroll-margin-top:4.2rem}.build-more,.evidence-more,.hero-more{margin-top:.6rem}
details>summary{cursor:pointer} .build-more>summary,.evidence-more>summary,.filter-wrap>summary,.hero-more>summary{
  padding:.55rem 0;font-weight:700;min-height:44px}.role-badge{background:#dcefed;color:#124b51}
.build-headline{font-size:.91rem;margin:.45rem 0}.setup-status{font-size:.88rem;color:var(--muted)}
.dim-checklist ul{margin:.25rem 0;padding-left:1.15rem}.dim-checklist li{margin:.14rem 0}
.decision-reason{font-size:.87rem;color:var(--muted);margin-bottom:.4rem}.vault-totals{margin:.45rem 0}
.vault-controls{display:flex;align-items:center;gap:.55rem;margin:.7rem 0}
.vault-controls button[aria-pressed="true"]{background:#17665f;color:white;border-color:#56beaf}
.vault-pair{display:grid;grid-template-columns:1fr;gap:.55rem}
@media(min-width:760px){.vault-pair:has(>div:nth-child(2):not([hidden])):not(:has(>div[hidden])){grid-template-columns:1fr 1fr}}
.filter-wrap{margin:1rem 0}.filter-wrap .filter{margin:.1rem 0}
.gear-tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(8rem,1fr));gap:.5rem;margin:.6rem 0}
.gear-tile{border-radius:.6rem;background:#eaf1f6;padding:.55rem .65rem;min-width:0;overflow-wrap:anywhere}
.gear-tile small{display:block;color:var(--muted);margin-bottom:.15rem}.gear-tile .eligibility{margin-top:.23rem}
.dim-meter{display:block;width:100%;height:.65rem;margin:.3rem 0 .6rem;accent-color:#168279}
.decision-evidence{font-size:.87rem;color:var(--muted);margin:.3rem 0}.decision-evidence summary{min-height:30px;color:var(--accent)}
.report-nav a[aria-current="location"]{font-weight:800;text-decoration:none}
@media(max-width:560px){main{padding:.68rem}.hero h1{font-size:1.65rem}.hero p{font-size:.9rem}
 .build h2{font-size:1.24rem}.build .tags{margin-bottom:.35rem}.grid{grid-template-columns:1fr 1fr}}
@media print{.report-nav,.filter-wrap{display:none!important}}
@media screen{
 :root{color-scheme:dark;--base:#101a25;--paper:#172633;--ink:#edf6fc;--muted:#b6c8d8;--line:#33495c;--accent:#81e0d7}
 .hero{background:#132736}.report-nav a,.gear-tile{background:#233849}
 .report-nav a[aria-current="location"]{background:#196960;color:white}
 .tag{background:#233e50;color:#eaf6fa}.role-badge{background:#154e50;color:#c6faf2}
 .dim-try{background:#203949}.dim-open,.crucible-roll{background:#17665f}
 .dim-meter{accent-color:#58d0c1}.build dt{color:#b3d0e1}
 .gear-tile .eligibility{color:#f5ce91} select,input,button{background:#1b2c3b;border-color:#527085}
 .crucible{background:#1c3445;border-color:var(--line)}
 #vault-decisions .vault-card{background:#162632;border-color:var(--line)}
 #vault-decisions .vault-candidate{background:#403023}
 #vault-decisions .vault-keeper{background:#203a3c}
}
"""

CSS+="""
.gear-tiles{grid-template-columns:repeat(2,minmax(0,1fr));align-items:start}
.gear-tile{border:1px solid var(--line);padding:.55rem .63rem}
.gear-tile h3{font-size:1rem;margin:0 0 .45rem}
.gear-tile dl{margin:0}
.gear-tile dt{margin:.18rem 0 0;font-size:.72rem;color:var(--muted)}
.gear-tile dd{font-size:.87rem;line-height:1.24;margin:0}
.gear-row+.gear-row{border-top:1px solid var(--line);margin-top:.36rem;padding-top:.34rem}
.gear-tile small.gear-note{margin:.2rem 0 0;font-size:.72rem}
.build-more{border:1px solid var(--line);border-radius:.55rem;padding:0 .65rem}
.build-more[open]{padding-bottom:.65rem}
#vault-decisions .roll-list{list-style:none;padding:0;margin:0}
#vault-decisions .roll-entry{margin:0;padding:.25rem .2rem .4rem}
#vault-decisions .roll-entry+.roll-entry{border-top:1px solid var(--line);padding-top:.85rem;margin-top:.45rem}
.roll-line{display:flex;justify-content:space-between;align-items:baseline;gap:.45rem;flex-wrap:wrap}
.roll-action{color:#116044}
.vault-candidate .roll-action{color:#834415}
.perk-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.4rem .65rem;margin:.55rem 0}
.perk-grid div{min-width:0;overflow-wrap:anywhere}
.perk-grid dt{font-size:.74rem;color:var(--muted)}
.perk-grid dd{margin:0;font-weight:640;line-height:1.24}
.decision-warning{border-left:3px solid #c68445;padding:.25rem .5rem;margin:.5rem 0;font-weight:720;font-size:.86rem}
@media screen{.roll-action{color:#9beac2}.vault-candidate .roll-action,.gear-tile .gear-note{color:#ffda9d}}
@media(max-width:335px){.gear-tiles{grid-template-columns:1fr}}
"""

CSS+="""
.choice-family{min-width:0}
.choice-shell{border:1px solid var(--line);border-radius:.85rem;padding:.8rem;background:var(--paper);margin-bottom:.55rem}
.choice-shell h2{font-size:1.05rem;margin:0 0 .25rem}
.choice-links{display:grid;gap:.42rem;margin-top:.55rem}
.choice-link{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:.08rem .55rem;align-items:center;
  min-height:54px;padding:.45rem .55rem;border:1px solid var(--line);border-radius:.55rem;text-decoration:none;color:var(--ink)}
.choice-link small{grid-column:1/-1;color:var(--muted);line-height:1.28;overflow-wrap:anywhere}
.choice-link span{font-size:.73rem;color:var(--accent);white-space:nowrap}
.choice-link[aria-current="true"]{border-color:var(--accent);box-shadow:inset 3px 0 var(--accent)}
.choice-link[aria-current="true"] strong::before{content:"✓ ";color:var(--accent)}
.choice-tip{margin:.2rem 0;font-size:.83rem;color:var(--muted)}
.choice-family .build{scroll-margin-top:4.6rem}
@media print{.choice-shell{display:none!important}}
.weapon-card{border:1px solid var(--line);border-top:.3rem solid var(--stripe);border-radius:.85rem;padding:.85rem;background:var(--paper)}
.weapon-card .choice-shell{border:0;border-radius:0;padding:0;margin:0;background:none}
.weapon-card .build{border:0;padding:0;background:none}
.weapon-card .build[hidden]{display:none!important}
.weapon-card .build h2{font-size:1.02rem}
.gun-picker{padding:0;margin:.65rem 0 .6rem;min-width:0;border:0}
.gun-picker legend{font-weight:730;font-size:.86rem;margin-bottom:.35rem}
.gun-option{display:grid;grid-template-columns:1.3rem minmax(0,1fr);align-items:center;column-gap:.6rem;
  min-height:53px;border:1px solid var(--line);border-radius:.6rem;padding:.4rem .55rem;cursor:pointer;margin-top:.35rem}
.gun-option.has-art{grid-template-columns:1.15rem 2.75rem minmax(0,1fr)}
.item-art{display:block;width:2.75rem;height:2.75rem;border-radius:.45rem;border:1px solid var(--line);object-fit:cover;background:var(--base)}
.gear-row.has-art{display:grid;grid-template-columns:1.8rem minmax(0,1fr);column-gap:.38rem;align-items:start}
.gear-row .item-art{width:1.8rem;height:1.8rem;grid-row:span 2;align-self:center}
.gun-option:has(:checked){border-color:var(--accent);box-shadow:inset 3px 0 var(--accent)}
.gun-option input{min-height:0;height:1rem;width:1rem;margin:0;accent-color:#188277}
.gun-option small{display:block;font-size:.8rem;color:var(--muted);line-height:1.3;overflow-wrap:anywhere}
.gun-default{color:var(--accent);font-size:.68rem;font-weight:700;margin-left:.4rem}
.quick-row{display:flex;gap:.5rem;justify-content:space-between;align-items:center;flex-wrap:wrap;margin:.2rem 0}
.quick-ready{font-size:.83rem;font-weight:670;color:var(--muted)}
.quick-handoff .dim-open{justify-content:center}
.build-compact summary{font-weight:700}
.pvp-why{font-size:.86rem;color:var(--muted);margin:.35rem 0}
.pvp-why p{margin:.25rem 0 .6rem}
.setup-warning{font-size:.86rem;margin:.35rem 0}
.matrix-columns{display:grid;grid-template-columns:1fr;gap:.3rem}
.matrix-columns fieldset{margin:.22rem 0;min-width:0;border:0;padding:0}
.matrix-columns legend{font-size:.83rem;font-weight:750;margin:0 0 .15rem}
.matrix-options{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.3rem}
.matrix-options .gun-option{overflow-wrap:anywhere;min-height:46px;font-size:.82rem;line-height:1.2;margin:0;column-gap:.25rem;padding:.27rem .35rem}
.matrix-options .gun-option.has-art{grid-template-columns:1rem 1.8rem minmax(0,1fr)}
.matrix-options .item-art{width:1.8rem;height:1.8rem}
.matrix-options small{font-size:.68rem;margin-top:.1rem}
.matrix-options .not-compatible{opacity:.54;cursor:not-allowed}
.matrix-reset{font-size:.8rem;margin:.38rem 0 .06rem;padding:.14rem .46rem;min-height:38px}
.matrix-status{font-size:.8rem;color:var(--muted)}
.matrix-replacement{font-size:.84rem;color:var(--muted);margin:.35rem 0}
.matrix-status:empty{display:none}
@media(max-width:430px){.quick-handoff .dim-open{width:100%}}
@media print{.weapon-card .build[hidden]{display:block!important}}
"""

JS="""
const $=id=>document.getElementById(id);
const cards=[...document.querySelectorAll('.build')];
const choiceGroups=[...document.querySelectorAll('[data-choice-family]')].map(group=>({
  group, links:[...group.querySelectorAll('[data-choice-target]')],
  radios:[...group.querySelectorAll('input[data-weapon-target]')],
  matrix:[...group.querySelectorAll('input[data-matrix-slot]')],
  cards:[...group.querySelectorAll('.build')], selected:null
}));
const tuple=c=>JSON.parse(c.dataset.matrixSelection);
const at=(active,input,available)=>active && available.find(c=>tuple(c).every((v,j)=>v===(j===Number(input.dataset.matrixSlot)?input.value:tuple(active)[j])));
const inputs=['mode','subclass','focus','situation','query'];
function normalize(text){return text.toLocaleLowerCase().trim()}
function filter(){
  const [mode,sub,focus,situation,q]=inputs.map(id=>normalize($(id).value));
  const matches=c=>{
    const tags=c.dataset.situations.split('|');
    return (!mode||mode===c.dataset.mode)&&(!sub||sub===c.dataset.subclass)&&(!focus||focus===c.dataset.focus)&&(!situation||tags.includes(situation))&&(!q||normalize((c.dataset.choiceLabel||'')+' '+(c.dataset.choiceSummary||'')+' '+c.textContent).includes(q));
  };
  let shown=0;
  for(const c of cards){
    const visible=matches(c);
    c.hidden=!visible;if(visible&&!c.dataset.choiceLabel)shown++;
  }
  for(const f of choiceGroups){
    const available=f.cards.filter(matches);
    const active=available.find(c=>c.id===f.selected)||available[0];
    f.group.hidden=!active;
    if(active)shown++;
    for(const c of f.cards)c.hidden=c!==active;
    for(const radio of f.radios){
      radio.closest('label').hidden=!available.some(c=>c.id===radio.dataset.weaponTarget);
      radio.checked=active?.id===radio.dataset.weaponTarget;
    }
    for(const radio of f.matrix){
      const selectable=at(active,radio,available);
      radio.disabled=!selectable;
      radio.checked=!!active && tuple(active)[Number(radio.dataset.matrixSlot)]===radio.value;
      radio.closest('label').classList.toggle('not-compatible',!selectable);
      radio.closest('label').title=selectable?'':'Not with these other picks. Change a slot or reset.';
    }
    for(const link of f.links){
      link.hidden=!available.some(c=>c.id===link.dataset.choiceTarget);
      if(active?.id===link.dataset.choiceTarget)link.setAttribute('aria-current','true');
      else link.removeAttribute('aria-current');
    }
  }
  const total=cards.filter(c=>!c.dataset.choiceLabel).length+choiceGroups.length;
  $('summary').textContent=shown+' of '+total+' builds';
  const incompatible=mode&&focus&&cards.some(c=>c.dataset.focus===focus)&&!cards.some(c=>c.dataset.mode===mode&&c.dataset.focus===focus);
  $('empty').textContent=incompatible
    ? 'No builds match: that goal is not available in the selected mode. Try All goals or change modes.'
    : 'No builds match. Try clearing a filter.';
  $('empty').hidden=shown!==0;
}
for(const f of choiceGroups){
  const jump=f.cards.find(c=>'#'+c.id===location.hash);
  if(jump)f.selected=jump.id;
  if(f.radios.length){
    f.group.querySelector('.gun-picker').hidden=false;
    for(const radio of f.radios)radio.addEventListener('change',()=>{
      if(radio.checked){f.selected=radio.dataset.weaponTarget;filter()}
    });
  }
  if(f.matrix.length){
    const panel=f.group.querySelector('.matrix-picker');
    panel.hidden=false;
    const defaultCard=f.cards.find(c=>c.dataset.matrixDefault==='true');
    panel.querySelector('.matrix-reset').addEventListener('click',()=>{
      if($('query').value)$('query').value='';
      f.selected=defaultCard.id;filter();
    });
    for(const input of f.matrix)input.addEventListener('change',()=>{
      const active=f.cards.find(c=>!c.hidden);
      const target=at(active,input,f.cards);
      if(!target){filter();return;}
      // A search across alternate weapon names must not override a user's
      // explicit selection after they have found the build.
      if($('query').value)$('query').value='';
      f.selected=target.id;filter();
      panel.querySelector('.matrix-status').textContent='Setup updated.';
    });
  }
  for(const link of f.links)link.addEventListener('click',event=>{
    if(event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
    event.preventDefault();f.selected=link.dataset.choiceTarget;filter();
    f.group.querySelector('[data-choice-status]').textContent=
      (link.querySelector('strong').textContent)+' selected. Its setup is below.';
  });
}
for(const id of inputs)$(id).addEventListener(id==='query'?'input':'change',filter);
$('reset').addEventListener('click',()=>{for(const id of inputs)$(id).value='';filter()});
filter();
for(const link of document.querySelectorAll('.report-nav a'))link.addEventListener('click',()=>{
  for(const other of document.querySelectorAll('.report-nav a')){
    if(other===link)other.setAttribute('aria-current','location');else other.removeAttribute('aria-current');
  }
});
for(const button of document.querySelectorAll('[data-vault-filter]')){
  button.disabled=false;
  button.addEventListener('click',()=>{
    const chosen=button.dataset.vaultFilter;
    for(const peer of document.querySelectorAll('[data-vault-filter]'))peer.setAttribute('aria-pressed',String(peer===button));
    for(const weapon of document.querySelectorAll('[data-vault-weapon]')){
      let shown=false;
      for(const bucket of weapon.querySelectorAll('[data-vault-decision]')){
        bucket.hidden=chosen!=='all'&&chosen!==bucket.dataset.vaultDecision;
        if(!bucket.hidden)shown=true;
      }
      weapon.hidden=!shown;
    }
  });
}
let printDetails=[];
if(typeof window!=='undefined' && window.addEventListener){
  window.addEventListener('beforeprint',()=>{
    printDetails=[...document.querySelectorAll('details.build-more, details.evidence-more')].filter(d=>!d.open);
    for(const d of printDetails)d.open=true;
  });
  window.addEventListener('afterprint',()=>{for(const d of printDetails)d.open=false;printDetails=[]});
}
for (const block of document.querySelectorAll('.dim-try')){
  const open=block.querySelector('.dim-open');
  const panel=block.querySelector('.dim-fallback');
  if(!open||!panel)continue;
  const field=panel.querySelector('.dim-link');
  const download=panel.querySelector('.dim-download');
  const status=panel.querySelector('.dim-status');
  download.href='data:text/plain;charset=utf-8,'+encodeURIComponent(open.href);
  panel.querySelector('.dim-copy').addEventListener('click',async()=>{
    try{
      await navigator.clipboard.writeText(field.value);
      status.textContent='Copied. Paste into DIM → Loadouts → Import Loadout.';
    }catch{
      field.focus();field.select();field.setSelectionRange(0,field.value.length);
      status.textContent='Copy the selected link manually, or download the text file.';
    }
  });
}
"""
def dim_actions(v):
    ready=v.get("readiness")
    if ready:return ready.get("actions",[])
    return v.get("missing",[])

def dim_status(v):
    ready=v.get("readiness")
    if not ready:return ""
    labels={"included":"included","partial":"partly included","manual":"manual",
            "not_requested":"not requested"}
    return " · ".join(f'{label}: {labels[ready[k]]}' for k,label in (
        ("subclass","Subclass"),("armor_mods","Armor mods"),("artifact","Artifact"),("weapon_perks","Weapon perks")) if ready.get(k) in labels)

def perk_steps(v):
    result=[]
    for w in v.get("weapon_plans",[]):
        for r in w["rows"]:
            if r["status"] in ("staged","manual"):
                verb="Sent to DIM" if r["status"]=="staged" else "Manual"
                result.append(f'{verb} · {w["name"]} · {weapon_perks.dim_line(r)}')
    return result

def perk_lines(v):
    for w in v.get("weapon_plans",[]):
        yield w["name"]," · ".join(f'{r["socket"]}: {r["recommended"]}' for r in w["rows"])

def gear_groups(build):
    """Use named slots, never list order; an unstaged recommendation stays visible."""
    staged={r["slot"]:r for r in build.get("dim_import",{}).get("readiness",{}).get("gear",[])}
    intended=dim_handoff.intended_gear(build,{})
    groups=[]
    for title,slots in (("Weapons",dim_handoff.WEAPONS),("Armor",dim_handoff.ARMOR)):
        rows=[]
        for slot in slots:
            label=dim_handoff.SLOT_LABELS[slot]
            handoff=staged.get(label,{})
            name,reason=intended.get(slot,("",""))
            name=handoff.get("name") or name
            note=""
            if handoff.get("status")=="missing":
                reason=handoff.get("reason") or reason
                note={"collections":"Check Collections","spirit_pair":"Check Spirit pair"}.get(reason,"Not staged")
            elif not handoff and reason in ("collections","spirit_pair"):
                note="Access unverified"
            rows.append((label,name or "Not specified",note))
        groups.append((title,rows))
    return groups

def gear_tiles(build,art=None):
    art=art or {}
    panels=[]
    for title,rows in gear_groups(build):
        items=[]
        for label,name,note in rows:
            extra=f'<small class="gear-note">{esc(note)}</small>' if note else ''
            icon=art.get(label,"")
            cls="gear-row has-art" if icon else "gear-row"
            items.append(f'<div class="{cls}">{icon}<dt>{esc(label)}</dt><dd><strong>{esc(name)}</strong>{extra}</dd></div>')
        panels.append(f'<section class="gear-tile"><h3>{esc(title)}</h3><dl>{"".join(items)}</dl></section>')
    return '<div class="gear-tiles">'+''.join(panels)+'</div>'

def try_panel(b):
    v=b.get("dim_import")
    if not v:return ""
    notes=''.join('<li>'+esc(n)+'</li>' for n in dict.fromkeys(v["notices"]+v.get("missing",[])))
    missing=dim_actions(v)
    checklist=('<div class="dim-checklist"><strong>Finish setup in DIM or in game</strong><ul>'+
               ''.join('<li>'+esc(n)+'</li>' for n in missing)+'</ul></div>') if missing else ''
    if v["payload"] is None:
        if v.get("readiness",{}).get("weapon_perks") in ("current","staged"):
            return '<section class="dim-try"><strong>DIM preview unavailable</strong><details><summary>Why</summary><ul>'+notes+'</ul>'+checklist+'</details></section>'
        return '<section class="dim-try"><strong>Try It Out unavailable</strong><ul>'+notes+'</ul>'+checklist+'</section>'
    payload=v["payload"]
    # Same canonical link as the PDF. Normal navigation, not JS or clipboard.
    link=esc(dim_handoff.url(payload))
    name=re.sub(r"[^A-Za-z0-9_-]+","-",b["name"]).strip("-")[:55] or "Buildcraft"
    if dim_handoff.has_artifact(payload):
        artifact=esc(b.get("artifact",{}).get("name","Artifact"))
        notice=f'{artifact} and all seven perks are included in the preview.'
    elif b.get("mode")=="PvE" and b.get("artifact",{}).get("status") in ("conditional","recommended"):
        notice="Set the Artifact and perks from the card manually."
    else:
        notice="Opens a preview. Nothing equips until you confirm in DIM."
    count=dim_handoff.gear_count(payload)
    if v.get("readiness",{}).get("weapon_perks") in ("current","staged"):
        changes=perk_steps(v)
        perks=(f'<li>{len(changes)} verified weapon perk changes sent to DIM.</li>' if changes else '<li>Uses current weapon perks.</li>')
        if changes:perks+=''.join('<li>'+esc(x)+'</li>' for x in changes)
        flag='<div class="setup-warning"><strong>Partial preview</strong> · See DIM details.</div>' if count<8 else ''
        dim_detail=(''.join('<li>'+esc(x)+'</li>' for x in missing)+
                    ('<li>Artifact and seven picks sent.</li>' if dim_handoff.has_artifact(payload) else ''))
        return (f'<section class="dim-try quick-handoff">{flag}<div class="quick-row"><strong class="quick-ready">{count}/8 gear ready</strong>'
                f'<a class="dim-open" href="{link}" target="_blank" rel="noopener noreferrer">Try It Out in DIM</a></div>'
                f'<details class="dim-fallback"><summary>DIM details</summary><ul>{perks}{dim_detail}</ul>'
                f'<label>Private DIM link<textarea class="dim-link" readonly spellcheck="false">{link}</textarea></label>'
                '<div class="actions dim-actions"><button type="button" class="dim-copy">Copy link</button>'
                f'<a download="{name}-DIM-import.txt" class="dim-download">Download link</a></div><p class="dim-status" role="status"></p></details></section>')
    status=dim_status(v)
    changes=perk_steps(v)
    manual_count=sum(x.startswith("Manual") for x in changes)
    perk_heading="Weapon perk changes"+(f" · {manual_count} manual" if manual_count else " · sent to DIM")
    perk_html=('<details class="build-more"><summary>'+esc(perk_heading)+'</summary><ul>'+''.join('<li>'+esc(x)+'</li>' for x in changes)+'</ul></details>') if changes else ''
    lines=''.join(f'<li><strong>{esc(name)}:</strong> {esc(line)}</li>' for name,line in perk_lines(v))
    perk_detail=('<details class="build-more"><summary>Recommended weapon perks</summary><ul>'+lines+
                 '</ul><p>Estimated for this build. DIM still checks the live weapon when you apply.</p></details>') if lines else ''
    status_html=f'<p class="setup-status">{esc(status)}</p>' if status else ''
    return (f'<section class="dim-try"><strong>DIM readiness: {count}/8 gear pieces ready</strong>'
            f'<progress class="dim-meter" max="8" value="{count}" aria-label="Verified gear pieces ready out of eight"></progress>'
            f'<p class="dim-preview-note">{notice}</p>'
            f'{checklist}'
            f'<a class="dim-open" href="{link}" target="_blank" rel="noopener noreferrer">Try It Out in DIM</a>'
            f'{status_html}{perk_html}'
            '<details class="dim-fallback"><summary>Import options and setup notes</summary>'
            f'<ul>{notes}</ul><p>If the button doesn’t open DIM, paste this link into <strong>DIM → Loadouts → Import Loadout</strong>.</p>'
            f'<label>Private DIM import link<textarea class="dim-link" readonly spellcheck="false">{link}</textarea></label>'
            '<div class="actions dim-actions"><button type="button" class="dim-copy">Copy link</button>'
            f'<a download="{name}-DIM-import.txt" class="dim-download">Download import text</a></div><p class="dim-status" role="status" aria-live="polite"></p></details>{perk_detail}</section>')

VAULT_COUNTS=("exported_weapons","vault_weapons","build_protected","other_protected",
              "audited_weapons","paired_weapons","qualified_weapons","shown_weapons")

def vault_coverage(vault,community=False):
    c=vault.get("coverage")
    if not c:return []
    return [
        f'Snapshot: {c["exported_weapons"]:,} weapons exported; {c["vault_weapons"]:,} were in the Vault. The rest were outside the Vault.',
        f'{c["build_protected"]:,} vault guns protected for builds and {c["other_protected"]:,} held back by other safeguards (such as locks, tags, recorded investment, or rarity).',
        f'Of {c["audited_weapons"]:,} other vault guns, {c["qualified_weapons"]:,} made the exact-copy review list after matching keepers and checking that copies were distinguishable. '+
        (f'{c["shown_weapons"]:,} went into the community check below.' if community else
         f'{c["shown_weapons"]:,} shown here. Unlisted means this pass did not recommend a specific copy to review.'),
    ]

def manual_group_note(group):
    return (f'{group["copies"]} in the vault; {group["unmarked"]} queued for comparison. '+
            (f'Showing {len(group["rolls"])} of {group["distinct_count"]} distinguishable roll examples from one edition ({group["edition_count"]} copies).'
             if group.get("rolls") else 'No sufficiently distinguishable same-edition examples from this export. Compare in DIM.'))

def manual_roll_notes(roll):
    copy=roll["copy"]
    notes=[]
    if roll["roles"]:
        notes.append(("Try first for","; ".join(r["role"]+" ("+", ".join(r["cues"])+")" for r in roll["roles"])))
    elif roll.get("alternate"):
        a=roll["alternate"]
        notes.append(("Alternative to test",a["role"]+" ("+", ".join(a["cues"])+")"))
    else:notes.append(("Compare for","A different mix of perks or handling."))
    notes.append(("Selected traits",", ".join(copy["selected"]) or "Not identified in export"))
    if roll["lookalikes"]:
        notes.append(("Also match"," + ".join(roll["extra_cues"]) or "Match the other sockets and stats. If still unclear, inspect the full perk choices in DIM."))
    if copy["fitted"]:notes.append(("Other selected sockets",", ".join(copy["fitted"])))
    if copy["masterwork"]:notes.append(("Masterwork",copy["masterwork"]))
    if copy["stats"]:notes.append(("Stats"," · ".join(copy["stats"][:6])))
    if roll["other_options"]:notes.append(("Other trait options",", ".join(roll["other_options"])))
    if roll["only_here"]:notes.append(("Not on the other displayed rolls",", ".join(roll["only_here"])))
    return notes

def decision_title(item):
    v=item["copy"]
    return "Power "+str(v["power"]) if v and v["power"] is not None else "Power not verified"

def decision_perks(item):
    v=item["copy"]
    return tuple((label,name or "Not verified") for label,name in
                 zip(vault_slots.label_names(v),vault_slots.resolve(v)))

def decision_notes(item):
    reason=re.sub(r"Buildcraft [SA]-grade selected trait pair\.", "Community-supported selected trait pair.",item.get("reason") or "")
    n=item.get("lookalikes",0)
    warning=f'{n} identical-looking copies. Keep {"both" if n==2 else "all"} for now.' if n>1 else ""
    return reason,warning

def decision_lines(item):
    cues=[f"{label}: {name}" for label,name in decision_perks(item)]
    return [" · ".join(cues[:2])," · ".join(cues[2:]),*(x for x in decision_notes(item) if x)]

def vault_roll_html(item,bucket):
    perks=''.join(f'<div><dt>{esc(label)}</dt><dd>{esc(name)}</dd></div>' for label,name in decision_perks(item))
    reason,warning=decision_notes(item)
    why=f'<p class="decision-reason">{esc(reason)}</p>' if reason else ''
    caution=f'<p class="decision-warning">{esc(warning)}</p>' if warning else ''
    action="Review to clear" if bucket=="clear" else "Keep"
    return (f'<li class="roll-entry"><div class="roll-line"><strong class="roll-action">{action}</strong>'
            f'<strong>{esc(decision_title(item))}</strong></div><dl class="perk-grid">{perks}</dl>'
            f'{why}{caution}{decision_evidence(item)}</li>')

def decision_summary(cards):
    clear=sum(len(g["clear"]) for g in cards)
    return f"{clear} {'Clear candidate' if clear==1 else 'Clear candidates'} · {len(cards)} {'weapon' if len(cards)==1 else 'weapons'} with decisions"

def evidence_freshness(index,now=None):
    if not index:return "Community evidence not supplied; no Clear candidates."
    day=datetime.date.fromisoformat(index["date"])
    age=((now or datetime.date.today())-day).days
    if age>45:return f"Community evidence is stale ({index['date']}); no Clear candidates."
    if age< -2:return f"Community evidence date is unverified ({index['date']}); no Clear candidates."
    return f"Community evidence: {index['date']} · fresh for this check."

def vault_totals(vault):
    c=vault.get("coverage")
    if not c:return ""
    outside=c["exported_weapons"]-c["vault_weapons"]
    guarded=c["build_protected"]+c["other_protected"]
    return (f'{c["exported_weapons"]:,} exported: {c["vault_weapons"]:,} in Vault, {outside:,} outside. '
            f'Of the vault weapons, {guarded:,} protected before comparison; '
            f'{c["audited_weapons"]:,} eligible for comparison, {c["shown_weapons"]:,} shortlisted for copy review.')

def grade_caption(item):
    c=item.get("check") or {}
    grade=c.get("grade")
    if grade in ("S","A","B"):return f"Buildcraft {grade}"
    return ""

def decision_evidence(item):
    stamp=grade_caption(item)
    check=item.get("check") or {}
    stats=(item.get("copy") or {}).get("stats",[]) if item.get("lookalikes",0)>1 else []
    if not stamp and not stats:return ""
    link=f'<a href="{esc(check["url"])}">light.gg weapon edition</a>' if stamp and check.get("url") else ""
    bits=(f'<div>{esc(stamp)}{(" · "+link) if link else ""}</div>' if stamp else "")
    if stats:bits+=f'<div>Exported cues for this displayed copy: {esc(" · ".join(stats))}. Keep lookalikes pending inspection.</div>'
    return f'<details class="decision-evidence"><summary>Evidence</summary>{bits}</details>'
def expanded_flags(vault,views,roll_index,protection):
    flags=vault_community.review_flags(vault,views,roll_index)
    if protection is None:return flags
    for i,row in enumerate(vault.get("items",[])):
        if row.get("kind")!="weapon":continue
        vis=views[i] if i<len(views) else None
        cand=vis["candidate"] if vis else None
        if not protection.protect(cand,row["name"]) and not (cand or {}).get("_snapshot_guarded"):
            continue
        first,other=flags.get(i,[vault_community.score(None,{}),None])
        flags[i]=[{**first,"hold":True,"protection_hold":True},other]
    return flags

def html_report(d,path,vault_views=(),vault_icons=None,roll_index=None,vault_detail=False,protection=None,*,hosted=False,art_by=None):
    if d.get("vault_review") is not None and protection is None:
        protection=vault_build_guard.build_guard(d,None)
    ordered=sorted(d["builds"],key=display_order)
    art_css={}
    @lru_cache(maxsize=1024)
    def thumbnail(h):
        img=vault_display.icon_bytes(vault_icons,h,max_size=88)
        if not img:return ""
        art_css[h]=f'.art-{h}{{background-image:url(data:image/jpeg;base64,{base64.b64encode(img).decode("ascii")});background-size:cover;background-position:center}}'
        return f'<span class="item-art art-{h}" aria-hidden="true"></span>'
    card_art=[{slot:thumbnail(h) for slot,(h,_) in item_art.gear_art(b,art_by).items()}
         if art_by and vault_icons else {} for b in ordered]
    family=build_choices.families(ordered)
    def baseline(b):
        return (b["focus"],b.get("pvp_map"),tuple(v.split(" · ",1)[0] for v in build_choices.slot_copies(b).values()))
    sharing=collections.defaultdict(set)
    for b in ordered:
        if b.get("pvp_map") and b.get("recommendation_role")=="performance":
            sharing[baseline(b)].add(b["subclass"])
    def pvp_caption(b):
        if not b.get("pvp_map"):return "",""
        common=len(sharing[baseline(b)])
        shared=f' · Default shared by {common} subclasses' if common>1 and b.get("recommendation_role")=="performance" else ""
        return (f'<details class="pvp-why"><summary>Why this pick?</summary><p>{esc(b["pvp_why"])}</p></details>',
                f'<span class="tag">{esc(b["pvp_map"]+shared)}</span>')
    group_indexes={i for indexes in family.values() if len(indexes)>1 for i in indexes}
    radio_indexes={i for indexes in family.values() if build_choices.weapon_slot(ordered,indexes) or ordered[indexes[0]].get("weapon_matrix_id") for i in indexes}
    def select(key,name,values):
        opts='<option value="">All '+esc(name.lower())+'</option>'+''.join(f'<option>{esc(x)}</option>' for x in values)
        return f'<label for="{key}">{esc(name)}<select id="{key}">{opts}</select></label>'
    filters=select("mode","Modes",[x for x in FOCUSES if any(b["mode"]==x for b in ordered)])+select("subclass","Subclasses",[x for x in ELEMENTS if any(b["subclass"]==x for b in ordered)])+select("focus","Goals",[x for fs in FOCUSES.values() for x in fs if any(b["focus"]==x for b in ordered)])+select("situation","Situations",[x for x in SITUATIONS if any(x in b.get("situations",[]) for b in ordered)])
    elements={}
    for i,b in enumerate(ordered):
        tags=list(dict.fromkeys([b["mode"],b["subclass"],b["focus"],*b.get("situations",[])]))
        role=RECOMMENDATION_ROLES.get(b.get("recommendation_role"))
        if b.get("pvp_map") and b.get("recommendation_role")=="performance":role="Estimated trial pick"
        why,where=pvp_caption(b)
        tags=[t for t in tags if t!=b.get("pvp_map")]
        badges=where+(f'<span class="tag role-badge">{esc(role)}</span>' if role else '')+''.join(f'<span class="tag">{esc(t)}</span>' for t in tags)
        sections={"artifact":""}
        for k,label in FIELDS:
            fields=[]
            label='Mods &amp; stats' if k=='mods' and not b.get('armor_mods') else label
            fields.append(f'<dt>{label}</dt><dd>{esc(b[k])}</dd>')
            if k=="setup" and b.get("subclass_fit"):
                f=b["subclass_fit"]; swap=f.get("swap")
                lines=''.join(f'<li><strong>{esc(x["name"])}:</strong> {esc(x["effect"])}</li>' for x in f["fragments"])
                note=f'Swap {esc(swap["replace"])} for <strong>{esc(swap["name"])}</strong>: {esc(swap["effect"])} ' if swap else ''
                fields.append(f'<dt>Fragments · {len(f["fragments"])}/{f["fragment_slots"]} slots</dt><dd>{esc(f["why"])}<ul style="margin:.12rem 0;padding-left:1.2rem">{lines}</ul><p>{note}{esc(f["swap_note"])}</p><span class="muted">{esc(f["availability"])}</span></dd>')
            if k=="mods" and b.get("armor_mods"):
                rows="".join(f'<li><strong>{esc(slot)} ({esc(energy)}):</strong> {esc(mods)}'+
                             (f'<br><span class="muted">{esc(note)}</span>' if note else '')+'</li>'
                             for slot,mods,energy,note in socket_text(b["armor_mods"]))
                fields.append('<dt>Armor mods by slot</dt><dd><ul style="margin:.12rem 0;padding-left:1.2rem">'+rows+'</ul><span class="muted">Standard costs; verify unlocks and free sockets.</span></dd>')
            if k=="mods" and b.get("artifact"):
                art=b["artifact"]
                picks=''.join(f'<li><strong>T{x["tier"]} {esc(x["name"])}:</strong> {esc(x["effect"])}</li>' for x in art.get("picks",[]))
                label=art.get("name") or "No Artifact"
                slot_note=" · 7/7 planned" if len(art.get("picks",[]))==7 else ""
                sections["artifact"]=f'<dt>Artifact</dt><dd><strong>{esc(label)}</strong> · {esc(art["status"])}{slot_note}'+(f'<ul style="margin:.12rem 0;padding-left:1.2rem">{picks}</ul>' if picks else ' ')+f'<span class="muted">Fallback: {esc(art["fallback"])}</span></dd>'
            if k=="armor" and "armor_sets" in b:
                fields.append('<dt>Armor set bonuses</dt><dd><ul>'+''.join('<li>'+esc(line)+'</li>' for line in set_lines(b))+'</ul></dd>')
            copies=b.get(k+"_copies")
            if copies:
                fields.append('<dt>Find these '+k+' copies</dt><dd><ul>'+''.join('<li>'+esc(line)+'</li>' for line in copies)+'</ul></dd>')
            if k=="armor" and b.get("armor_effects"):fields.append(f'<dt>Armor perk triggers</dt><dd>{esc(b["armor_effects"])}</dd>')
            if k=="weapons" and b.get("weapon_choice"):
                q=b["weapon_choice"]
                rows=''.join(f'<li><strong>{esc(label)}:</strong> {esc(q[key])}</li>' for key,label in (("exotic","Exotic"),("legendary","Legendary"),("catalyst","Catalyst"),("verdict","Why this wins here")))
                fields.append(f'<dt>Exotic vs. Legendary</dt><dd><ul>{rows}</ul></dd>')
            if k=="weapons" and b.get("weapon_performance"):
                rows=''.join(f'<li><strong>{esc(x["label"])}:</strong> {esc(x["result"])}</li>' for x in b["weapon_performance"])
                fields.append(f'<dt>Weapon performance</dt><dd><ul>{rows}</ul></dd>')
            if k=="weapons" and b.get("weapon_options"):
                lines=''.join('<li><strong>'+esc(x["label"])+':</strong> '+esc(x["weapons"])+' <span class="muted">'+esc(x["tradeoff"])+'</span></li>' for x in b["weapon_options"])
                fields.append('<dt>Weapon alternatives</dt><dd><ul style="margin:.15rem 0;padding-left:1.2rem">'+lines+'</ul></dd>')
            sections[k]=''.join(fields)
        drawers=''.join(f'<details class="build-more"><summary>{label}</summary><dl>'+''.join(sections[k] for k in keys)+'</dl></details>'
                        for label,keys in (("Subclass, abilities and fragments",("setup",)),
                                           ("Armor sets, mods and stat targets",("armor","mods")),
                                           ("Artifact and perk picks",("artifact",)),
                                           ("Weapon rolls and alternatives",("weapons",)),
                                           ("Rotation and tradeoffs",("rotation","tradeoff"))) if any(sections[k] for k in keys))
        attrs=' '.join(f'data-{k}="{esc(b[k].lower())}"' for k in ("mode","subclass","focus"))
        situ=esc('|'.join(k.lower() for k in b.get("situations",[])))
        headline=gear_tiles(b,{dim_handoff.SLOT_LABELS[slot]:icon for slot,icon in card_art[i].items()})
        choice=(f' data-choice-label="{esc(b.get("choice_label","Recommended setup"))}" data-choice-summary="{esc(b.get("choice_summary",""))}"' if i in group_indexes else '')
        if b.get("weapon_matrix_id"):
            choice+=f' data-matrix-selection="{esc(json.dumps(build_choices.tuple_for(b),ensure_ascii=True))}"'
            if b.get("weapon_matrix_default"):choice+=' data-matrix-default="true"'
        if i in radio_indexes:
            body=(try_panel(b)+why+f'<details class="build-more build-compact" open><summary>Build details</summary>{headline}{drawers}</details>')
            title=f'<noscript><h2>{esc(b["name"])}</h2></noscript>'
        else:
            body=try_panel(b)+why+f'<details class="build-more build-compact" open><summary>Build details</summary>{headline}{drawers}</details>'
            title=f'<div class="tags">{badges}</div><h2>{esc(b["name"])}</h2>'
        initially_hidden=" hidden" if b.get("weapon_matrix_id") and not b.get("weapon_matrix_default") else ""
        elements[i]=f'<article class="build" id="setup-{i}"{initially_hidden}{choice} {attrs} data-situations="{situ}" style="--stripe:{COLORS[b["subclass"]]}">{title}{body}</article>'
    cards_html=[]
    for root,indexes in family.items():
        if len(indexes)==1:
            cards_html.append(elements[root]);continue
        first=ordered[root]
        if first.get("weapon_matrix_id"):
            m,e,f=build_choices.scenario(first)
            _,where=pvp_caption(first)
            controls=[]
            for j,slot in enumerate(dim_handoff.WEAPONS):
                options={}
                for i in indexes:
                    name=build_choices.tuple_for(ordered[i])[j]
                    options.setdefault(name,i)
                choices=[]
                for name,i in options.items():
                    picture=card_art[i].get(slot,"")
                    role=ordered[i].get("matrix_weapon_notes",{}).get(slot,"")
                    note=f'<small>{esc(role)}</small>' if role else ''
                    checked=" checked" if i==root else ""
                    cls="gun-option has-art" if picture else "gun-option"
                    choices.append(f'<label class="{cls}"><input type="radio" name="weapon-{root}-{j}" data-matrix-slot="{j}" value="{esc(name)}"{checked}>'
                                   f'{picture}<span><strong>{esc(name)}</strong>{note}</span></label>')
                fixed='<span class="choice-tip"> · fixed for this build</span>' if len(options)==1 else ''
                controls.append(f'<fieldset><legend>{build_choices.RADIO_SLOTS[slot]}{fixed}</legend><div class="matrix-options">{"".join(choices)}</div></fieldset>')
            heading=first["name"] if first.get("variant") else f
            replacement=f'<p class="matrix-replacement">{esc(first["matrix_replacement_note"])}</p>' if first.get("matrix_replacement_note") else ""
            cards_html.append(f'<section class="choice-family weapon-card" data-choice-family style="--stripe:{COLORS[e]}">'
                              f'<header class="choice-shell"><div class="tags"><span class="tag">{esc(m)}</span><span class="tag">{esc(e)}</span>{where}</div><h2>{esc(heading)}</h2>{replacement}'
                              f'<div class="matrix-picker" hidden><div class="matrix-columns">{"".join(controls)}</div>'
                              '<button type="button" class="matrix-reset">Reset weapons</button><span class="matrix-status" role="status"></span>'
                              '<p class="choice-tip">Dimmed options don’t fit the current combination.</p></div>'
                              '<noscript><p class="choice-tip">Default loadout. Open with JavaScript to switch weapons.</p></noscript></header>'
                              f'{"".join(elements[i] for i in indexes)}</section>')
            continue
        if slot:=build_choices.weapon_slot(ordered,indexes):
            m,e,f=build_choices.scenario(ordered[root])
            pattern=ordered[root].get("armor_sets",{}).get("pattern")
            _,where=pvp_caption(ordered[root])
            set_tag=f'<span class="tag">{esc(pattern)} armor</span>' if pattern else ''
            picks=[]
            for i in indexes:
                b=ordered[i];gun=build_choices.slot_copies(b)[slot].split(" · ",1)[0]
                default='<span class="gun-default">DEFAULT</span>' if i==root else ''
                checked=' checked' if i==root else ''
                icon=card_art[i].get(slot,"")
                cls="gun-option has-art" if icon else "gun-option"
                picks.append(f'<label class="{cls}"><input type="radio" name="weapon-{root}" data-weapon-target="setup-{i}"{checked}>{icon}'
                             f'<span><strong>{esc(gun)}</strong>{default}<small>{esc(b["choice_summary"])}</small></span></label>')
            cards_html.append(f'<section class="choice-family weapon-card" data-choice-family style="--stripe:{COLORS[e]}">'
                              f'<header class="choice-shell"><div class="tags"><span class="tag">{esc(m)}</span><span class="tag">{esc(e)}</span>{set_tag}{where}</div><h2>{esc(f)}</h2>'
                              f'<fieldset class="gun-picker" hidden><legend>Choose your {esc(build_choices.RADIO_SLOTS[slot])} weapon</legend>{"".join(picks)}</fieldset>'
                              f'<noscript><p class="choice-tip">Choose the DIM link for your weapon.</p></noscript></header>{"".join(elements[i] for i in indexes)}</section>')
            continue
        links=[]
        for i in indexes:
            b=ordered[i]
            v=b.get("dim_import")
            status=(f'{dim_handoff.gear_count(v["payload"])}/8 ready' if v and v["payload"] else "Manual setup") if d.get("dim_private") else ""
            label=b.get("choice_label","Recommended setup")
            detail=b.get("choice_summary","Original recommendation for this goal.")
            links.append(f'<a class="choice-link" href="#setup-{i}" data-choice-target="setup-{i}"><strong>{esc(label)}</strong><span>{esc(status)}</span><small>{esc(detail)}</small></a>')
        m,e,f=build_choices.scenario(ordered[root])
        tip="Choose a setup to see the gear and its DIM preview." if d.get("dim_private") else "Choose a setup to see the gear and how to play it."
        cards_html.append(f'<section class="choice-family" data-choice-family><header class="choice-shell"><h2>{esc(e)} · {esc(f)}</h2><p class="choice-tip">{esc(m)} · {tip}</p><nav class="choice-links" aria-label="Choose a {esc(e)} setup">{"".join(links)}</nav><p class="choice-tip" data-choice-status role="status" aria-live="polite"></p><noscript><p>Tap a choice to jump to its full card.</p></noscript></header>{"".join(elements[i] for i in indexes)}</section>')
    sources=''.join(f'<li><a rel="noreferrer" href="{esc(s["url"])}">{esc(s["name"])}</a></li>' for s in d.get("sources",[]))
    bench_html=''
    if d.get("benchmark_appendix") is not None:
        a=d["benchmark_appendix"]
        rows=''.join(f'<li><strong>{esc(x["mode"])} · {esc(x["label"])}</strong>: {esc(x["result"])}</li>' for x in a["items"])
        bench_html=f'<section class="sources"><h2>Weapon benchmarks</h2><p>{esc(a["summary"])}</p><ul>{rows}</ul></section>'
    observed=d.get("observed_rotation_evidence")
    if observed and observed["rows"]:
        rows=''.join(f'<li><strong>{esc(x["name"])}:</strong> {esc(observation_text(x))}</li>' for x in observed["rows"])
        bench_html+=f'<section class="sources"><h2>Observed rotations (not normalized)</h2><p>{esc(observed["scope"])}</p><ul>{rows}</ul></section>'
    access=access_line(d)
    access_html=f'<p>{esc(access)}</p>' if access else ''
    privacy = "This report contains your exact DIM links. Keep it private." if hosted else "This file contains your exact DIM links. Open it in a browser and keep it private."
    if d.get("private_inventory") and not d.get("dim_private"):
        privacy = "This report contains your private inventory recommendations. Keep it private."
    private_html=f'<p class="dim-private">{privacy}</p>' if d.get("dim_private") or d.get("private_inventory") else ''
    inventory_info=d.get("inventory_source") if d.get("private_inventory") else None
    if inventory_info:
        notes="".join(f"<li>{esc(note)}</li>" for note in inventory_info["notes"])
        private_html+=f'<details><summary>Bungie inventory · {esc(inventory_info["captured_at"])}</summary><ul>{notes}</ul></details>'
    environment_note = "This app stages DIM previews only. It never moves or equips gear." if hosted else "This file works offline. DIM and source links need internet."
    if inventory_info and not d.get("dim_private"):
        environment_note = "These recommendations use the captured Bungie inventory. Set up builds in Destiny."
    vault_html=''
    if d.get("vault_review") is not None and inventory_info:
        matched=len(protection.ids) if protection else 0
        vault_html=('<section class="sources" id="vault-decisions"><h2>Vault decisions</h2>'
                    f'<p>{esc(d["vault_review"]["scope"])}</p><p>{matched} exact weapon copies matched to report builds.</p></section>')
    elif d.get("vault_review") is not None and not vault_detail:
        cards=vault_decisions.make(d["vault_review"],vault_views,roll_index,protection=protection)
        jumps=[]; rows=[]
        for i,g in enumerate(cards):
            if g["clear"]:jumps.append(f'<a href="#vault-decision-{i}">{esc(g["name"])}</a>')
            v=g["copy"]
            icon=vault_display.icon_bytes(vault_icons,v["hash"]) if v else None
            thumbnail=f'<img width="56" height="56" alt="{esc(g["name"])}" src="data:image/jpeg;base64,{base64.b64encode(icon).decode("ascii")}">' if icon else ''
            title=f'<header>{thumbnail}<div><strong>{esc(g["name"])}</strong><div>{esc(vault_display.weapon_class(v) if v else "")}</div></div></header>'
            sections=[]
            for bucket,cls in (("clear","vault-candidate"),("keep","vault-keeper")):
                if not g[bucket]:continue
                details=''.join(vault_roll_html(item,bucket) for item in g[bucket])
                sections.append(f'<div class="{cls}" data-vault-decision="{bucket}"><ul class="roll-list">{details}</ul></div>')
            rows.append(f'<section class="vault-card" id="vault-decision-{i}" data-vault-weapon>'+title+'<div class="vault-pair">'+''.join(sections)+'</div></section>')
        menu='<p>Clear picks: '+' · '.join(jumps)+'</p>' if jumps else ''
        freshness=evidence_freshness(roll_index)
        short="Community evidence is current for this check." if "· fresh" in freshness else freshness
        audit=f'<p class="vault-totals">{esc(vault_totals(d["vault_review"]))}</p><p>{esc(short)}</p>'
        if not protection.complete:audit+='<p>Final build copies could not all be verified. No Clear candidates.</p>'
        audit+=f'<details class="evidence-more"><summary>How evidence is used</summary><p>{esc(freshness)}</p><p>{esc(vault_community.METHOD)}</p><a href="{esc(vault_community.LIGHT_GUIDE)}">light.gg methodology</a>'
        if roll_index:
            audit+=f' · <a href="{esc(roll_index["wishlist_url"])}">DIM curated wishlist</a>'
        audit+='</details>'
        controls='<div class="vault-controls" role="group" aria-label="Filter vault decisions">'+''.join(
            f'<button type="button" data-vault-filter="{tag}" aria-pressed="{str(tag=="all").lower()}" disabled>{tag.title()}</button>'
            for tag in ("all","keep","clear"))+'</div>'
        vault_html=f'<section class="sources" id="vault-decisions"><h2>Vault decisions</h2><p><b>{esc(decision_summary(cards))}</b></p>{audit}<p>{esc(vault_decisions.GUIDE)}</p>{menu}{controls}'+''.join(rows)+'</section>'
    elif d.get("vault_review") is not None:
        v=d["vault_review"]
        flags=expanded_flags(v,vault_views,roll_index,protection)
        def grade_html(check):
            if not check:return ""
            detail=''.join(f'<div><b>{esc(k)}:</b> {esc(t)}</div>' for k,t in vault_community.detail(check))
            link=(f'<a href="{esc(check["url"])}">light.gg edition</a>' if check["url"] else '')
            return '<div class="roll-grade">'+detail+link+'</div>'
        def quick(view,title,cls,check=None):
            power=view["power"] if view["power"] is not None else "Not exported"
            traits=", ".join(view["selected"]) or "Not identified in export"
            details=''.join(f'<div><b>{esc(k)}:</b> {esc(value)}</div>' for k,value in vault_display.secondary(view))
            return (f'<div class="{cls}"><b>{title}</b><div><strong>Power {esc(power)}</strong></div>'
                    f'<div><b>Selected traits:</b> {esc(traits)}</div>{grade_html(check)}{details}</div>')
        rows=[]
        held_rows=[]
        for i,x in enumerate(v["items"]):
            pair=flags.get(i,[None,None])
            hold=bool(pair[0] and pair[0]["hold"])
            visual=vault_views[i] if i<len(vault_views) else None
            icon=vault_display.icon_bytes(vault_icons,visual["candidate"]["hash"]) if visual else None
            thumb=(f'<img width="56" height="56" alt="{esc(x["name"])} official item icon" src="data:image/jpeg;base64,{base64.b64encode(icon).decode("ascii")}">' if icon else '')
            if visual:
                details=quick(visual["candidate"],"HOLD THIS COPY" if hold else "COPY TO REVIEW","vault-candidate",pair[0])+quick(visual["keep"],"OTHER COPY FOR COMPARISON" if hold else "KEEP THIS COPY","vault-keeper",pair[1])
                if visual["collision"]:
                    extra=visual["extra_cues"]
                    warning=('<b>Also match:</b> '+esc(" + ".join(extra))+' (Power and traits are shared.)') if extra else esc(vault_display.COLLISION)
                    details='<p class="vault-warning">'+warning+'</p>'+details
                details+=f'<details><summary>Full roll comparison</summary><p><b>Review:</b> {esc(x["candidate"])}</p><p><b>Keep:</b> {esc(x["keep"])}</p></details>'
            else:
                details=f'<div class="vault-candidate"><b>{"Hold" if hold else "Copy to review"}:</b> {esc(x["candidate"])}{grade_html(pair[0])}</div><div class="vault-keeper"><b>Other copy:</b> {esc(x["keep"])}{grade_html(pair[1])}</div>'
            classification=f'<div><b>{esc(vault_display.weapon_class(visual["candidate"]))}</b></div>' if visual else ''
            reason=("Held by final copy or build-use protection. " if (pair[0] or {}).get("protection_hold") else
                    "Held back by the community check above. " if hold else "")+x["reason"]
            (held_rows if hold else rows).append(f'<li class="vault-card"><header>{thumb}<div><strong>{esc(x["name"])}</strong>{classification}<div>{esc(x.get("confidence",""))}</div></div></header>{details}<p>{esc(x.get("build_status",""))} {esc(reason)}</p></li>')
        rows=''.join(rows)
        comparisons=[]
        jump_list=[]
        for i,g in enumerate(v.get("compare_groups",[])):
            jump_list.append(f'<li><a href="#vault-rolls-{i}">{esc(g["name"])}</a></li>')
            rolls=[]
            if g.get("rolls"):
                first=g["rolls"][0]["copy"]
                img=vault_display.icon_bytes(vault_icons,first["hash"])
                thumb=(f'<img width="54" height="54" alt="{esc(g["name"])}" src="data:image/jpeg;base64,{base64.b64encode(img).decode("ascii")}">' if img else "")
                edition=f'<div>{thumb} <b>{esc(vault_display.weapon_class(first))}</b></div>'
                for j,r in enumerate(g["rolls"]):
                    notes=''.join(f'<div><b>{esc(k)}:</b> {esc(t)}</div>' for k,t in manual_roll_notes(r))
                    power=r["copy"]["power"]
                    grade=grade_html(vault_community.score(r["copy"],roll_index)) if roll_index else ""
                    rolls.append(f'<div class="vault-keeper"><b>Roll {chr(65+j)} · Power {esc(power if power is not None else "unknown")}</b>{grade}{notes}</div>')
            else:edition=''
            comparisons.append(f'<section class="vault-card" id="vault-rolls-{i}"><h4>{esc(g["name"])}</h4>{edition}<p>{esc(manual_group_note(g))}</p><div class="manual-vault-grid">'+''.join(rolls)+'</div></section>')
        compare=('<section id="vault-compare"><h3>Manual roll comparisons · Not removal picks</h3><p>'+esc(vault_manual.METHOD)+'</p><ul>'+''.join(jump_list)+'</ul>'+''.join(comparisons)+'</section>') if comparisons else ''
        coverage=''.join(f'<p>{esc(line)}</p>' for line in vault_coverage(v,roll_index is not None))
        method=(f'<p><b>Community evidence checked {esc(roll_index["date"])}</b>. {esc(vault_community.METHOD)}</p><p><a href="{esc(vault_community.LIGHT_GUIDE)}">light.gg methodology</a> · <a href="{esc(roll_index["wishlist_url"])}">DIM wishlist source</a></p>' if roll_index else '')
        holds=(f'<h3>Hold: {len(held_rows)} checked copies</h3><p>These are not removal picks.</p><ol>'+''.join(held_rows)+'</ol>') if held_rows else ''
        vault_html=f'<section class="sources" id="vault-decisions"><h2>Expanded vault audit · Not a Clear list</h2>{coverage}{method}<p>Use the default Vault decisions checklist for vetted Clear candidates. This view preserves earlier comparisons, including protected copies.</p><p>{esc(v["scope"])}</p>'+ (f'<ol>{rows}</ol>' if rows else '<p>No copy met the strict cleanup rules.</p>')+holds+compare+'</section>'
    no_builds=' hidden' if not ordered else ''
    vault_css=""".vault-card{margin:1rem 0;padding:.85rem;background:white;border:1px solid #d4e0e8;border-radius:.65rem}.vault-card header{display:flex;gap:.65rem;align-items:center}.vault-card header img{border-radius:.3rem}.vault-candidate,.vault-keeper{padding:.6rem;margin:.5rem 0;border-radius:.35rem}.vault-candidate,.vault-warning{background:#fff3e0}.vault-keeper{background:#e9f4f3}.vault-warning{padding:.45rem}.manual-vault-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,17rem),1fr));gap:.65rem}.manual-vault-grid>div{background:#eef3f8}"""
    links=('<a href="#builds" aria-current="location">Builds</a>' if ordered else '')+('<a href="#vault-decisions">Vault decisions</a>' if vault_html else '')
    nav=f'<nav class="report-nav" aria-label="Report sections">{links}</nav>' if links else ""
    rank_line='<p class="muted">Best estimated fit is a scenario-specific heuristic, not measured DPS. Variety is shown as a separate option.</p>' if any(b.get("recommendation_role") for b in ordered) else ""
    path.write_text(f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="referrer" content="no-referrer"><meta name="robots" content="noindex, nofollow"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>{esc(d["title"])}</title><style>{private_crucible.STYLE}{CSS}{vault_css}{"".join(art_css.values())}</style></head><body><main>
{nav}<header class="hero"><div class="kicker">Destiny Buildcraft</div><h1>{esc(d["title"])}</h1><details class="hero-more"><summary>Report scope</summary><p>{esc(d["summary"])}</p>{access_html}</details>{private_html}</header>
<section id="builds" aria-label="Builds">
{private_crucible.panel(private_crucible.pool(d))}
<section class="start"><h2>Start here</h2><p>{esc(d["start_here"])}</p>{rank_line}</section>
<details class="filter-wrap" aria-label="Filter builds"{no_builds}><summary>Find a build · Filters</summary><div class="filter"><p class="muted">Builds must match every selected filter. They don’t change Vault decisions.</p><div class="grid">{filters}<label for="query">Search gear or abilities<input id="query" type="search" placeholder="e.g. Motif-41"></label></div><div class="actions"><button id="reset">Reset filters</button></div><div id="summary" role="status" aria-live="polite">Open in a browser with JavaScript if filters are inactive.</div></div></details>
<p id="empty" hidden style="{'display:none' if not ordered else ''}">No builds match. Try a different mode or clear a filter.</p><div class="cards">{''.join(cards_html)}</div></section>
{vault_html}<details class="sources evidence-more"><summary>Sources and benchmarks</summary><ul>{sources}</ul><p class="muted">{environment_note}</p>{bench_html}</details></main><script>{JS}
{private_crucible.JS}</script></body></html>''',encoding='utf-8')

def checked_return_url(value):
    if value is None:
        return None
    u=urlsplit(value)
    params=parse_qs(u.query,keep_blank_values=True)
    if (len(value)>768 or not value.isascii() or re.search(r'[\s<>"\x00-\x1f\x7f]',value)
        or (u.scheme,u.netloc,u.path,u.fragment)!=("https","chatgpt.com","/dots","")
        or set(params)!={"id","message_id"}
        or any(len(v)!=1 or not re.fullmatch(r'[A-Za-z0-9_~-]+',v[0]) for v in params.values())):
        raise ValueError("Use a verified private ChatGPT Dot message link for Return to chat.")
    return value

def pdf_report(d,path,fresh_roll_guide=None,return_url=None,vault_views=(),vault_icons=None,roll_index=None,vault_detail=False,protection=None):
    from reportlab.lib.colors import HexColor
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,PageBreak,KeepTogether,Table,TableStyle,Image
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    return_url=checked_return_url(return_url)
    regular="Helvetica"; bold="Helvetica-Bold"
    fonts=[pathlib.Path('/usr/share/fonts/truetype/lato'),pathlib.Path('/usr/local/share/fonts')]
    for f in fonts:
        if (f/'Lato-Regular.ttf').is_file() and (f/'Lato-Bold.ttf').is_file():
            pdfmetrics.registerFont(TTFont('BuildBody',str(f/'Lato-Regular.ttf')))
            pdfmetrics.registerFont(TTFont('BuildBold',str(f/'Lato-Bold.ttf')))
            regular,bold='BuildBody','BuildBold';break
    pdfmetrics.registerFontFamily(regular,normal=regular,bold=bold)
    def style(name,size,lead=None,color='#172d3e',strong=False):
        return ParagraphStyle(name,fontName=bold if strong else regular,fontSize=size,leading=lead or size*1.27,textColor=HexColor(color),spaceAfter=7)
    body=style('body',11.1);small=style('small',10.6);heading=style('heading',23,26,strong=True);over=style('over',31,34,strong=True);eyebrow=style('eyebrow',10,13,'#19686b',True)
    def txt(t):
        return esc(t.replace('—','-').replace('–','-').replace('‑','-').replace('→',' to '))
    def jump(anchor,label):
        return f'<link href="#{anchor}" color="#19686b"><u>{txt(label)}</u></link>'
    def target(anchor,label):
        return f'<a name="{anchor}"/>{txt(label)}'
    def panel(content,width,fill="#eef5f7",border="#ccdce3",padding=10):
        table=Table([[content]],colWidths=[width],hAlign="LEFT")
        table.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,-1),HexColor(fill)),
            ("BOX",(0,0),(-1,-1),.7,HexColor(border)),
            ("LEFTPADDING",(0,0),(-1,-1),padding),("RIGHTPADDING",(0,0),(-1,-1),padding),
            ("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),6)]))
        return table
    def gear_pdf(build,width):
        columns=[]
        gear_text=style("gear-text",10.6,12.5)
        gear_text.spaceAfter=4
        for title,rows in gear_groups(build):
            column=[Paragraph(txt(title),eyebrow)]
            for label,name,note in rows:
                subline=f'<br/><font color="#834415">{txt(note)}</font>' if note else ''
                column.append(Paragraph(f'<font color="#425c70">{txt(label)}</font><br/><b>{txt(name)}</b>{subline}',gear_text))
            columns.append(column)
        t=Table([columns],colWidths=[width/2]*2,hAlign="LEFT")
        t.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),
                                ("LEFTPADDING",(0,0),(-1,-1),0),
                                ("RIGHTPADDING",(0,0),(-1,-1),9),
                                ("TOPPADDING",(0,0),(-1,-1),0),
                                ("BOTTOMPADDING",(0,0),(-1,-1),0)]))
        return t
    back=jump("index","Back to index")
    def section_back():
        return Paragraph(back,small)
    count_groups=collections.Counter((b["mode"],b["subclass"]) for b in d["builds"])
    W,H=432, (1090 if max(count_groups.values(),default=1)==1 else 1420)
    doc=SimpleDocTemplate(str(path),pagesize=(W,H),rightMargin=25,leftMargin=25,topMargin=60,bottomMargin=42,title=d["title"],author="Destiny Buildcraft")
    groups=collections.defaultdict(list)
    for b in sorted(d["builds"],key=display_order):groups[b["mode"],b["subclass"]].append(b)
    card_ids={id(b):i for i,b in enumerate(d["builds"])}
    choice_lookup={i:(root,indexes) for root,indexes in build_choices.families(d["builds"]).items() if len(indexes)>1 for i in indexes}
    observed=d.get("observed_rotation_evidence")
    vault=d.get("vault_review")
    if vault is not None and protection is None:
        protection=vault_build_guard.build_guard(d,None)
    flags=expanded_flags(vault or {},vault_views,roll_index,protection) if vault_detail else {}
    held_indices={i for i,(c,_) in flags.items() if c["hold"]}
    vault_shortcuts=[]
    shortcuts=[]
    if vault is not None and not vault_detail:
        vault_shortcuts.append('<b>'+jump("vault-decisions","Vault decisions: Keep or Clear")+'</b>')
    elif vault is not None:
        vault_shortcuts.append('<b>'+jump("vault-cleanup","Recommended removals (vault review)")+'</b>')
        if held_indices:
            vault_shortcuts.append(jump("vault-holds","Held back by safety checks"))
        if vault.get("compare_groups"):
            vault_shortcuts.append(jump("vault-compare","Manual roll comparisons"))
    if d.get("benchmark_appendix") is not None:
        shortcuts.append(jump("weapon-benchmarks","Weapon benchmarks"))
    if observed and observed["rows"]:
        shortcuts.append(jump("observed-rotations","Observed rotations"))
    if d.get("sources"):
        shortcuts.append(jump("sources","Sources"))
    story=[Paragraph("DESTINY BUILDCRAFT  /  REPORT",eyebrow),Paragraph(txt(d["title"]),over)]
    if d["builds"]:
        story.append(Paragraph('<b>'+jump("build-index","Jump to all build variants")+'</b>',body))
    if vault_shortcuts:
        story.append(Paragraph('  ·  '.join(vault_shortcuts),body))
    if shortcuts:
        story.append(Paragraph('  ·  '.join(shortcuts),body))
    story.append(Paragraph(txt(d["summary"]),body))
    entries=private_crucible.pool(d)
    rolled=private_crucible.pick(entries)
    if rolled:
        payload=rolled.get("preview") or rolled["payload"] or rolled.get("partialPreview")
        if payload:
            preview=esc(dim_handoff.url(payload))
            action=f'<link href="{preview}" color="#19686b"><u><b>Open the random pick in DIM</b></u></link>'
        else:
            action=f'<link href="#crucible-card-{rolled["card"]}" color="#19686b"><u><b>Jump to the random pick</b></u></link>'
        line=f'{action} · {txt(rolled["label"])}'
        if rolled.get("partialPreview"):
            line+=' · '+jump(f'crucible-card-{rolled["card"]}',"Setup checklist")
        family_count=len({x.get("family",("single",i)) for i,x in enumerate(entries)})
        scope=(f'from {family_count} builds and their {len(entries)} setups' if family_count!=len(entries) else f'from all {len(entries)} suggested builds')
        note=(f'One fixed pick rolled when this PDF was made, {scope}. '+
              ('Review and equip in DIM.' if payload else 'This draw has no verified full DIM preview. Set it up manually from its build card.'))
        if rolled.get('after'):note+=' '+rolled['after']
        story.extend([Paragraph('Private Crucible',heading),Paragraph(line,body),Paragraph(txt(note),small)])
        if fresh_roll_guide:story.append(Paragraph(txt(fresh_roll_guide),small))
    story.extend([Paragraph('Start here',heading),Paragraph(txt(d["start_here"]),body)])
    if access_line(d):story.append(Paragraph(txt(access_line(d)),small))
    if d.get("dim_private") or return_url:
        detail=(' Try It Out opens a preview on DIM containing your exact gear references. Review the loadout in DIM before equipping.' if d.get("dim_private") else '')
        story.append(Paragraph('<b>Personal report:</b> Do not share this PDF or its links.'+detail,small))
    if groups:
        intro=[Spacer(1,6),Paragraph(target("build-index","Jump to a build variant"),heading)]
        index_row=style('index-row',11.1,15.4)
        index_row.leftIndent=12
        for n,((m,e),builds) in enumerate(groups.items()):
            group_link=Paragraph('<b>'+jump(f"group-{n}",f"{m} · {e}")+'</b>',body)
            rows=[Paragraph(jump(f'crucible-card-{card_ids[id(b)]}',b["name"])+
                            (' · '+txt(b["focus"]) if b["focus"].casefold() not in b["name"].casefold() else ''),
                            index_row) for b in builds]
            hold=len(rows) if len(rows)<=8 else 1
            story.extend([KeepTogether([*intro,group_link,*rows[:hold]]),*rows[hold:],Spacer(1,7)])
            intro=[]
    for n,((m,e),builds) in enumerate(groups.items()):
        story += [PageBreak() if len(d["builds"])>1 else Spacer(1,14),Paragraph(target(f"group-{n}",f"{m.upper()}  /  DESTINY BUILDCRAFT"),eyebrow),Paragraph(txt(e),over),section_back(),Spacer(1,7)]
        for i,b in enumerate(builds):
            tag=style('tag',9.2,11.8,COLORS[e],True);title=style('card-title',15,18,strong=True)
            label=b["focus"].upper()+("  /  "+", ".join(b.get("situations",[])) if b.get("situations") else "")
            if pattern:=b.get("armor_sets",{}).get("pattern"):label+=" · "+pattern+" armor"
            if role:=RECOMMENDATION_ROLES.get(b.get("recommendation_role")):
                label=role+" · "+label
            card_width=W-62
            card_id=card_ids[id(b)]
            cardhead=[Paragraph(target(f'crucible-card-{card_id}',label),tag),Paragraph(txt(b["name"]),title),section_back(),gear_pdf(b,card_width-20),Spacer(1,5)]
            siblings=choice_lookup.get(card_id)
            if siblings:
                root,indexes=siblings
                options=[]
                pick_slot=build_choices.weapon_slot(d["builds"],indexes)
                for j in indexes:
                    o=d["builds"][j];name=txt(o.get("choice_label","Recommended setup"))
                    ov=o.get("dim_import")
                    if pick_slot:
                        gun=build_choices.slot_copies(o)[pick_slot].split(" · ",1)[0]
                        name=txt(gun)+(' <font color="#19686b"><b>DEFAULT</b></font>' if j==root else '')
                        link=esc(dim_handoff.url(ov["payload"])) if ov and ov["payload"] else ''
                        action=f'<link href="{link}" color="#19686b"><u><b>Open in DIM</b></u></link>' if link else jump(f"crucible-card-{j}","View setup")
                        if link and dim_handoff.gear_count(ov["payload"])<8:action+=" (partial)"
                        options.append(Paragraph(f'<b>{name}</b> · {action}<br/>{txt(o["choice_summary"])}',small))
                        continue
                    line=f'<b>{name} (this card)</b>' if j==card_id else jump(f"crucible-card-{j}",o.get("choice_label","Recommended setup"))
                    if card_id==root and o.get("choice_summary"):line+=" · "+txt(o["choice_summary"])
                    if card_id==root and ov:
                        line+=f' · {dim_handoff.gear_count(ov["payload"])}/8 ready' if ov["payload"] else ' · Manual setup'
                    options.append(Paragraph(line,small))
                label=f'Choose your {build_choices.RADIO_SLOTS[pick_slot]} weapon' if pick_slot else 'Choose a setup'
                cardhead[3:3]=[Paragraph(f'<b>{label}</b>',small),*options,Spacer(1,4)]
            v=b.get("dim_import")
            quick=bool(v and v.get("readiness",{}).get("weapon_perks") in ("current","staged"))
            if v:
                count=dim_handoff.gear_count(v["payload"])
                cardhead.append(Paragraph(f'<b>DIM gear readiness: {count}/8</b> · Preview, not an equip.',body))
                meter=Table([[""]*8],colWidths=[(card_width-32)/8]*8,rowHeights=[4],hAlign="LEFT")
                meter.setStyle(TableStyle([("BACKGROUND",(i,0),(i,0),HexColor("#199287" if i<count else "#d6e4ea")) for i in range(8)]))
                cardhead.extend([meter,Spacer(1,5)])
                if not quick and (actions:=dim_actions(v)):
                    cardhead.append(Paragraph('<b>Finish setup</b>',small))
                    cardhead.extend(Paragraph(txt(line),small) for line in actions)
                if v["payload"] is not None and not (siblings and pick_slot):
                    button=esc(dim_handoff.url(v["payload"]))
                    cta=Paragraph(f'<link href="{button}" color="#ffffff"><b>Try It Out in DIM</b></link>',
                                  style("dim-action",11,13,"#ffffff",True))
                    cardhead.append(panel(cta,142,"#17665f","#17665f"))
                if not quick and (status:=dim_status(v)):
                    cardhead.append(Paragraph(txt(status),small))
                if not quick and (steps:=perk_steps(v)):
                    cardhead.append(Paragraph('<b>Weapon perk changes</b>',small))
                    cardhead.extend(Paragraph(txt(line),small) for line in steps)
            summary=panel(cardhead,card_width,"#f2f7fa","#bccfd9")
            detail_cue=Paragraph("BUILD DETAILS",eyebrow)
            detail_cue.keepWithNext=True
            details=[]
            if quick:
                staged=perk_steps(v)
                details.append(Paragraph('<b>Weapon perks:</b> '+("Verified changes sent to DIM." if staged else "Uses current perks."),small))
                details.extend(Paragraph(txt(line),small) for line in staged)
                if actions:=dim_actions(v):
                    details.append(Paragraph('<b>DIM setup notes</b>',small))
                    details.extend(Paragraph(txt(line),small) for line in actions)
            elif v and v.get("weapon_plans"):
                details.append(Paragraph('<b>Recommended weapon perks</b> (estimated for this build)',body))
                details.extend(Paragraph(f'<b>{txt(name)}:</b> {txt(line)}',small) for name,line in perk_lines(v))
            if v and v.get("readiness"):
                details.extend(Paragraph(txt(line),small) for line in v.get("missing",[]) if line not in dim_actions(v))
            if v and not quick:details.extend(Paragraph(txt(line),small) for line in v["notices"])
            for k,field in FIELDS:
                field='Mods &amp; stats' if k=='mods' and not b.get('armor_mods') else field
                details.append(Paragraph(f'<font color="#19686b"><b>{field}:</b></font> '+txt(b[k]),body))
                if k=="setup" and b.get("subclass_fit"):
                    f=b["subclass_fit"]; swap=f.get("swap")
                    details.append(Paragraph(f'<b>Fragments ({len(f["fragments"])}/{f["fragment_slots"]} slots):</b> '+txt(f["why"]),body))
                    for x in f["fragments"]:details.append(Paragraph('<b>'+txt(x["name"])+':</b> '+txt(x["effect"]),small))
                    note=f'Swap {swap["replace"]} for {swap["name"]}: {swap["effect"]} ' if swap else ''
                    details.append(Paragraph('<b>Situation swap:</b> '+txt(note+f["swap_note"]),small))
                    details.append(Paragraph(txt(f["availability"]),small))
                if k=="mods" and b.get("armor_mods"):
                    checklist=[Paragraph('<b>Armor mods by slot</b> (standard costs)',body)]
                    for slot,mods,energy,note in socket_text(b["armor_mods"]):
                        checklist.append(Paragraph('<b>'+txt(slot)+':</b> '+txt(mods+' · '+energy)+(('<br/>'+txt(note)) if note else ''),small))
                    checklist.append(Paragraph('Verify unlocks and free sockets on the actual armor.',small))
                    details.append(KeepTogether(checklist))
                if k=="mods" and b.get("artifact"):
                    a=b["artifact"]
                    details.append(Paragraph('<b>Artifact:</b> '+txt(a.get("name") or "None")+' · '+txt(a["status"])+(' · 7/7 planned' if len(a.get("picks",[]))==7 else ''),body))
                    for x in a.get("picks",[]):details.append(Paragraph(f'<b>T{x["tier"]} {txt(x["name"])}:</b> '+txt(x["effect"]),small))
                    details.append(Paragraph('<b>Artifact-free fallback:</b> '+txt(a["fallback"]),small))
                if k=="armor" and "armor_sets" in b:
                    details.append(Paragraph('<b>Armor set bonuses</b>',body))
                    details.extend(Paragraph(txt(line),small) for line in set_lines(b))
                copies=b.get(k+"_copies")
                if copies:
                    details.append(Paragraph('<b>Find these '+k+' copies</b>',body))
                    details.extend(Paragraph(txt(line),small) for line in copies)
                if k=="armor" and b.get("armor_effects"):details.append(Paragraph('<b>Armor perk triggers:</b> '+txt(b["armor_effects"]),body))
                if k=="weapons" and b.get("weapon_choice"):
                    details.append(Paragraph('<b>Exotic vs. Legendary</b>',body))
                    for key,label in (("exotic","Exotic"),("legendary","Legendary"),("catalyst","Catalyst"),("verdict","Why this wins here")):
                        details.append(Paragraph('<b>'+label+':</b> '+txt(b["weapon_choice"][key]),small))
                if k=="weapons" and b.get("weapon_performance"):
                    details.append(Paragraph('<b>Weapon performance:</b>',body))
                    for x in b["weapon_performance"]:
                        details.append(Paragraph('<b>'+txt(x["label"])+':</b> '+txt(x["result"]),small))
                if k=="weapons":
                    for o in b.get("weapon_options",[]):
                        details.append(Paragraph('<b>'+txt(o["label"])+':</b> '+txt(o["weapons"])+' '+txt(o["tradeoff"]),small))

            story.extend([summary,Spacer(1,8),detail_cue,*details])
            if i+1<len(builds):story.append(Spacer(1,14))
    if d.get("sources"):
        story += [PageBreak() if len(d['builds'])>1 else Spacer(1,10),Paragraph('DESTINY BUILDCRAFT',eyebrow),Paragraph(target("sources","Sources"),over),section_back()]
        story.extend(Paragraph(f'<link href="{esc(x["url"])}" color="#19686b"><u>{txt(x["name"])}</u></link>',body) for x in d["sources"])
        if roll_index:
            story.append(Paragraph(txt(evidence_freshness(roll_index)),small))
            story.append(Paragraph(f'<link href="{esc(vault_community.LIGHT_GUIDE)}" color="#19686b"><u>light.gg methodology</u></link> · '
                                   f'<link href="{esc(roll_index["wishlist_url"])}" color="#19686b"><u>DIM curated wishlist</u></link>',small))
    if d.get("benchmark_appendix") is not None:
        a=d["benchmark_appendix"]
        story += [PageBreak(),Paragraph('DESTINY BUILDCRAFT',eyebrow),Paragraph(target("weapon-benchmarks","Weapon benchmarks"),over),section_back(),Paragraph(txt(a["summary"]),body)]
        for x in a["items"]:
            story.append(Paragraph('<b>'+txt(x["mode"]+' · '+x["label"])+':</b> '+txt(x["result"]),small))
    if observed and observed["rows"]:
        story += [PageBreak(),Paragraph(target("observed-rotations","Observed rotations (not normalized)"),over),section_back(),Paragraph(txt(observed["scope"]),body)]
        for x in observed["rows"]:story.append(Paragraph('<b>'+txt(x["name"])+':</b> '+txt(observation_text(x)),small))
    if vault is not None and not vault_detail:
        cards=vault_decisions.make(vault,vault_views,roll_index,protection=protection)
        story.extend([PageBreak(),Paragraph("DESTINY BUILDCRAFT / VAULT",eyebrow),
                      Paragraph(target("vault-decisions","Vault decisions"),over),section_back(),
                      Paragraph('<b>'+txt(decision_summary(cards))+'</b>',body),Paragraph(txt(vault_decisions.GUIDE),small)])
        if totals:=vault_totals(vault):story.append(Paragraph(txt(totals),small))
        freshness=evidence_freshness(roll_index)
        story.append(Paragraph(txt("Community evidence is current for this check; see Sources for the date." if "· fresh" in freshness else freshness),small))
        if not protection.complete:story.append(Paragraph("Final build copies could not all be verified. No Clear candidates.",small))
        chosen=[jump(f"vault-decision-{i}",g["name"]) for i,g in enumerate(cards) if g["clear"]]
        if chosen:story.append(Paragraph('<b>Clear picks:</b> '+' · '.join(chosen),body))
        card_width=W-62
        for i,g in enumerate(cards):
            v=g["copy"]
            contents=[Paragraph(target(f"vault-decision-{i}",g["name"]),heading)]
            if v:contents.append(Paragraph(txt(vault_display.weapon_class(v)),small))
            icon=vault_display.icon_bytes(vault_icons,v["hash"]) if v else None
            if icon:
                banner=Table([[Image(io.BytesIO(icon),width=44,height=44,kind="proportional"),contents]],
                             colWidths=[52,card_width-52],hAlign="LEFT")
                banner.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LEFTPADDING",(0,0),(0,0),0)]))
                card=[banner,Spacer(1,5)]
            else:card=contents
            # Keep each roll intact, but let long weapon groups break between rolls.
            first=True
            for bucket,fill,border,color,label in (
                ("clear","#fff6e8","#e2c89e","#834415","REVIEW TO CLEAR"),
                ("keep","#edf7f2","#bfdccc","#15624b","KEEP"),
            ):
                for item in g[bucket]:
                    decision=Table([[Paragraph(label,style("roll-action",10,12,color,True)),
                                     Paragraph('<b>'+txt(decision_title(item))+'</b>',small)]],
                                   colWidths=[(card_width-20)/2]*2,hAlign="LEFT")
                    decision.setStyle(TableStyle([("LEFTPADDING",(0,0),(-1,-1),0),
                                                  ("TOPPADDING",(0,0),(-1,-1),0),
                                                  ("VALIGN",(0,0),(-1,-1),"TOP")]))
                    cells=[Paragraph(f'<font color="#425c70">{txt(key)}</font><br/><b>{txt(val)}</b>',small)
                           for key,val in decision_perks(item)]
                    perk_grid=Table([cells[:2],cells[2:]],colWidths=[(card_width-20)/2]*2,hAlign="LEFT")
                    perk_grid.setStyle(TableStyle([("LEFTPADDING",(0,0),(-1,-1),0),
                                                   ("TOPPADDING",(0,0),(-1,-1),0),
                                                   ("VALIGN",(0,0),(-1,-1),"TOP")]))
                    entries=[decision,perk_grid]
                    reason,warning=decision_notes(item)
                    if reason:entries.append(Paragraph(txt(reason),small))
                    if warning:entries.append(Paragraph('<b>'+txt(warning)+'</b>',small))
                    context=card if first else [Paragraph('<b>'+txt(g["name"])+'</b>',small)]
                    story.extend([KeepTogether(context+[panel(entries,card_width,fill,border)]),Spacer(1,7)])
                    first=False
            story.append(Spacer(1,6))

    elif vault is not None:
        v=vault
        story += [PageBreak(),Paragraph('DESTINY BUILDCRAFT  /  NOT A CLEAR LIST',eyebrow),Paragraph(target("vault-cleanup","Recommended removals audit"),over),section_back(),Paragraph("This historical comparison view includes protected copies. Only the default Vault decisions checklist vets Clear candidates.",body),Paragraph(txt(v["scope"]),body)]
        story.extend(Paragraph(txt(line),body) for line in vault_coverage(v,roll_index is not None))
        if roll_index:
            story.append(Paragraph(f'<b>{len(flags)-len(held_indices)} still for review · {len(held_indices)} held back</b> (weapons only). '+txt(vault_community.METHOD),body))
            sources=(f'<link href="{esc(vault_community.LIGHT_GUIDE)}" color="#19686b"><u>light.gg methodology</u></link> · '+
                     f'<link href="{esc(roll_index["wishlist_url"])}" color="#19686b"><u>DIM wishlist source</u></link>')
            story.append(Paragraph('Evidence checked '+txt(roll_index["date"])+' · '+sources,small))
            if held_indices:story.append(Paragraph(jump("vault-holds","Jump to copies held back"),body))
        if any(vault_views):
            story.append(Paragraph("Match Power and selected traits first. If more than one copy matches, use the other selected sockets, masterwork and stats. The Bungie thumbnail identifies the weapon, not the roll.",body))
        card_width=W-62
        def grade_pdf(check):
            if not check:return []
            parts=[Paragraph('<b>'+txt(k)+':</b> '+txt(t),small) for k,t in vault_community.detail(check)]
            if check["url"]:
                parts.append(Paragraph(f'<link href="{esc(check["url"])}" color="#19686b"><u>light.gg edition</u></link>',small))
            return parts
        def vault_pane(view,caption,fill,check=None):
            power=view["power"] if view["power"] is not None else "Not exported"
            traits=", ".join(view["selected"]) or "Not identified in export"
            detail=[Paragraph(caption,eyebrow),
                    Paragraph(f'<b>Power {txt(str(power))}</b>',style("power",17,19)),
                    Paragraph('<b>Selected traits:</b> '+txt(traits),body)]
            detail.extend(grade_pdf(check))
            detail.extend(Paragraph('<b>'+txt(k)+':</b> '+txt(value),small) for k,value in vault_display.secondary(view))
            t=Table([[detail]],colWidths=[card_width],hAlign="LEFT")
            t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),HexColor(fill)),
                                   ("LEFTPADDING",(0,0),(-1,-1),9),("TOPPADDING",(0,0),(-1,-1),7)]))
            return t
        order=sorted(range(len(v["items"])),key=lambda i:i in held_indices)
        for i in order:
            x=v["items"][i]
            hold=i in held_indices
            pair=flags.get(i,[None,None])
            if held_indices and i==min(held_indices):
                story.extend([PageBreak(),Paragraph(target("vault-holds","Held back by safety checks"),over),
                              section_back(),Paragraph("These are not removal picks. Final build-use protection, a strong selected or possible alternate pair, or unverified evidence can keep a copy here.",body)])
            visual=vault_views[i] if i<len(vault_views) else None
            if not visual:
                text=[Paragraph('<b>'+txt(x["name"])+'</b> · '+txt(x["kind"] + (f' / {x["confidence"]}' if x.get("confidence") else '')),body),
                  *([Paragraph(txt(x["build_status"]),small)] if x.get("build_status") else []),
                  Paragraph(('<b>Hold:</b> ' if hold else '<b>Review:</b> ')+txt(x["candidate"]),small),
                  *grade_pdf(pair[0]),
                  Paragraph('<b>Keep:</b> '+txt(x["keep"]),small),Paragraph(txt(x["reason"]),small),Spacer(1,8)]
            else:
                icon=vault_display.icon_bytes(vault_icons,visual["candidate"]["hash"])
                name=[Paragraph(txt(x["name"]),heading),
                      Paragraph('<b>'+txt(vault_display.weapon_class(visual["candidate"]))+'</b>',body),
                      Paragraph(txt(x.get("confidence") or "Inspect first"),small)]
                if icon:
                    banner=Table([[Image(io.BytesIO(icon),width=47,height=47,kind="proportional"),name]],colWidths=[55,card_width-55],hAlign="LEFT")
                    banner.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LEFTPADDING",(0,0),(0,0),0)]))
                    text=[banner,Spacer(1,5)]
                else:text=name
                if visual["collision"]:
                    extra=visual["extra_cues"]
                    warning=('<b>Also match:</b> '+txt(" + ".join(extra))+' (Power and traits are shared.)') if extra else txt(vault_display.COLLISION)
                    text.append(Paragraph(warning,small))
                text.extend([vault_pane(visual["candidate"],"HOLD THIS COPY" if hold else "COPY TO REVIEW","#fff3e0",pair[0]),Spacer(1,5),
                             vault_pane(visual["keep"],"OTHER COPY FOR COMPARISON" if hold else "KEEP THIS COPY","#e9f4f3",pair[1]),Spacer(1,5)])
                if x.get("build_status"):text.append(Paragraph(txt(x["build_status"]),small))
                if (pair[0] or {}).get("protection_hold"):
                    text.append(Paragraph("Held by final copy or build-use protection.",small))
                text.append(Paragraph(('<b>Why originally flagged:</b> ' if hold else '<b>Why compare these:</b> ')+txt(x["reason"]),small))
                for caption,field in (("Review copy alternate trait options","candidate"),("Keep copy alternate trait options","keep")):
                    m=re.search(r'Other traits: (.*?)\. Fitted:',x[field])
                    if m and m[1]!="none exported":text.append(Paragraph('<b>'+caption+':</b> '+txt(m[1]),small))
                text.append(Spacer(1,17))
            story.append(KeepTogether(text))
        if not v["items"]:story.append(Paragraph('No copy met the strict cleanup rules.',body))
        if v.get("compare_groups"):
            story.extend([PageBreak(),Paragraph(target("vault-compare","Manual roll comparisons"),over),
                          section_back(),Paragraph("<b>Not removal picks.</b> "+txt(vault_manual.METHOD),body)])
            for i,g in enumerate(v["compare_groups"]):
                story.append(Paragraph(jump(f"vault-rolls-{i}",g["name"])+f' · {g["unmarked"]} queued',body))
            for i,g in enumerate(v["compare_groups"]):
                heading_items=[Paragraph(target(f'vault-rolls-{i}',g["name"]),heading),
                               Paragraph(jump("vault-compare","Back to manual comparison list")+' · '+back,small)]
                if g.get("rolls"):
                    first=g["rolls"][0]["copy"]
                    classification=Paragraph('<b>'+txt(vault_display.weapon_class(first))+'</b>',body)
                    icon=vault_display.icon_bytes(vault_icons,first["hash"])
                    if icon:
                        banner=Table([[Image(io.BytesIO(icon),width=44,height=44,kind="proportional"),classification]],colWidths=[52,card_width-52],hAlign="LEFT")
                        banner.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LEFTPADDING",(0,0),(0,0),0)]))
                        heading_items.append(banner)
                    else:heading_items.append(classification)
                heading_items.append(Paragraph(txt(manual_group_note(g)),body))
                if g.get("rolls"):
                    story.extend([PageBreak(),KeepTogether(heading_items)])
                    for j,r in enumerate(g["rolls"]):
                        power=r["copy"]["power"]
                        title=f'Roll {chr(65+j)} · Power '+str(power if power is not None else "unknown")
                        contents=[Paragraph(txt(title),style("roll-heading",15,18,strong=True))]
                        if roll_index:contents.extend(grade_pdf(vault_community.score(r["copy"],roll_index)))
                        contents.extend(Paragraph('<b>'+txt(k)+':</b> '+txt(t),small) for k,t in manual_roll_notes(r))
                        pane=Table([[contents]],colWidths=[card_width],hAlign="LEFT")
                        pane.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),HexColor("#eef3f8")),
                                                  ("TOPPADDING",(0,0),(-1,-1),8),("LEFTPADDING",(0,0),(-1,-1),9)]))
                        story.extend([KeepTogether([pane]),Spacer(1,10)])
                else:story.append(KeepTogether(heading_items))

    def page_chrome(c,dx):
        if dx.page==1:
            c.bookmarkHorizontalAbsolute("index",H)
        def button(label,x,width,url=None):
            y=H-45
            c.setFillColor(HexColor('#e9f4f3'))
            c.roundRect(x,y,width,29,7,fill=1,stroke=0)
            c.setFillColor(HexColor('#145d60'));c.setFont(bold,11)
            c.drawCentredString(x+width/2,y+10,label)
            rect=(x,y,x+width,y+29)
            if url:
                c.linkURL(url,rect,relative=0,thickness=0)
            else:
                c.linkRect("Back to index","index",rect,relative=0,thickness=0)
        button("Back to index",25,112)
        if return_url:
            button("Return to chat",W-137,112,return_url)
        c.setStrokeColor(HexColor('#d4e0e8'));c.line(25,31,W-25,31)
        c.setFillColor(HexColor('#466074'));c.setFont(regular,9);c.drawString(25,17,'DESTINY BUILDCRAFT');c.drawRightString(W-25,17,str(dx.page))
    doc.build(story,onFirstPage=page_chrome,onLaterPages=page_chrome)

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("report",type=pathlib.Path);a.add_argument("--out-dir",type=pathlib.Path,required=True)
    a.add_argument("--stem",default="Destiny-Buildcraft",help="Download filename stem (HTML only).")
    a.add_argument("--format",choices=["web","html"],default="html",
                   help="web: private hosting entry point; html: downloadable standalone report (default).")
    a.add_argument("--bungie-source",type=pathlib.Path,
                   help="Use the same private Buildcraft Bungie snapshot used to rank the builds.")
    a.add_argument("--bungie-dim-preview",action="store_true",
                   help="Enable optional DIM previews for a matching Bungie shortlist with the same option.")
    a.add_argument("--bungie-items",type=pathlib.Path,help="Offline English item Manifest JSON for --bungie-source.")
    a.add_argument("--dim-source",action="append",default=[],type=pathlib.Path,
                   help="Add personal Try It Out previews using the exact DIM export used to build the report. Repeat for CSVs. Omit to make a shareable report.")
    a.add_argument("--weapon-sockets",type=pathlib.Path,
                   help="Optional matching Bungie GetProfile JSON with currently enabled socket plugs. Only used with --dim-source.")
    a.add_argument("--vault-source",action="append",default=[],type=pathlib.Path,
                   help="Same DIM export for visible vault fingerprints only; this does not add DIM loadout links.")
    a.add_argument("--vault-icon-dir",type=pathlib.Path,
                   help="Local official build and vault item thumbnails generated by fetch_vault_icons.py.")
    a.add_argument("--roll-evidence",type=pathlib.Path,
                   help="Dated, edition-verified community trait-pair evidence. Enables protected holds in vault review.")
    a.add_argument("--vault-detail",action="store_true",
                   help="Opt into expanded audit detail instead of the default Keep/Clear checklist.")
    args=a.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}',args.stem):a.error("Use a simple filename stem.")
    if (args.bungie_items or args.bungie_dim_preview) and not args.bungie_source:
        a.error("Bungie options require --bungie-source.")
    if args.bungie_source and (args.dim_source or args.vault_source or args.weapon_sockets):
        a.error("Use one inventory source per report.")
    if args.weapon_sockets and not args.dim_source:a.error("--weapon-sockets requires the matching --dim-source.")
    try:
        roll_index=vault_community.load(args.roll_evidence) if args.roll_evidence else None
        with args.report.open("rb") as f: raw=f.read(6_000_001)
        if len(raw)>6_000_000:raise ValueError("Report exceeds the 6 MB size limit.")
        d=json.loads(raw)
        d.pop("dim_private",None)
        d.pop("private_inventory",None)
        for b in d.get("builds",[]):b.pop("dim_import",None)
        validate(d)
        visuals=[]; snapshot=None; protection=None
        if args.bungie_source:
            from inventory import load_inventory
            inventory=load_inventory([args.bungie_source],args.bungie_items)
            if not inventory.provenance:
                a.error("--bungie-source requires a Buildcraft Bungie snapshot JSON.")
            snapshot=inventory.rows
            ranked_source=d.get("inventory_source") or {}
            expected=ranked_source.get("snapshot_digest")
            if expected is not None and expected!=inventory.provenance["snapshot_digest"]:
                a.error("The report and Bungie snapshot come from different captures.")
            d["inventory_source"]=inventory.provenance
            d["private_inventory"]=True
            if args.bungie_dim_preview:
                if not (expected and ranked_source.get("dim_preview") and ranked_source.get("handoff_eligible")
                        and inventory.provenance["handoff_eligible"]):
                    a.error("DIM preview requires the same fresh Bungie capture and the preview flag at ranking time.")
                dim_handoff.enrich(d,snapshot,inventory.sockets,push_only=True)
                # Ambiguous matrix cards can still render as manual setups.
                for b in d["builds"]:
                    if b.get("weapon_matrix_id") and dim_handoff.gear_count(b["dim_import"]["payload"])<8:
                        del b["dim_import"]
                validate(d)
        if args.dim_source or args.vault_source:
            from inventory import input_data
            snapshot=input_data(args.dim_source or args.vault_source)
        if args.dim_source:
            live=weapon_perks.read_profile_sockets(args.weapon_sockets) if args.weapon_sockets else None
            dim_handoff.enrich(d,snapshot,live,push_only=True)
            validate(d)
            payloads=[b.get("dim_import",{}).get("payload") for b in d["builds"]]
            ready=sum(p is not None for p in payloads)
            partial=sum(p is not None and dim_handoff.gear_count(p)<8 for p in payloads)
            print(f"DIM previews: {ready}/{len(d['builds'])}, including {partial} with partial gear.",file=sys.stderr)
        if d.get("vault_review") is not None:
            vault_snapshot=input_data(args.vault_source) if args.dim_source and args.vault_source else snapshot
            if vault_snapshot is not None:visuals=vault_display.section_views(d,vault_snapshot)
            protection=vault_build_guard.build_guard(d,vault_snapshot if snapshot==vault_snapshot else None)
            if args.bungie_source:
                protection.complete=False
                d["vault_review"].update(count=0,items=[],compare_groups=[],scope=(
                    "Bungie snapshot. Keep exact copies used in builds and alternatives. Clear decisions are withheld."
                ))
    except (OSError,ValueError,TypeError,AttributeError) as exc:a.error(str(exc))
    args.out_dir.mkdir(parents=True,exist_ok=True)
    hosted=args.format=="web"
    p=args.out_dir/("index.html" if hosted else args.stem+".html")
    art_by=dim_handoff.make_index(snapshot)[0] if args.vault_icon_dir and snapshot is not None else None
    html_report(d,p,visuals,args.vault_icon_dir,roll_index,args.vault_detail,protection,hosted=hosted,art_by=art_by)
    print(p)
if __name__=="__main__":main()
