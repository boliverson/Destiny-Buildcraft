"""Uniform offline draw across suggested cards in a personal report."""
import html,json,secrets
import build_choices
from dim_handoff import CLASS,gear_count,tracker_ready,validate_import
esc=lambda x:html.escape(str(x),quote=True)

def pool(report):
    if not (report.get("dim_private") is True or report.get("private_inventory") is True):return []
    result=[]
    grouped={i:root for root,indexes in build_choices.families(report.get("builds",[])).items()
             if len(indexes)>1 for i in indexes}
    for i,b in enumerate(report.get("builds",[])):
        v=b.get("dim_import")
        if v:validate_import(v)
        preview=v["payload"] if v else None
        payload=preview if tracker_ready(preview) else None
        title=b["name"]
        if not all(x.casefold() in title.casefold() for x in (b["subclass"],b["focus"])):
            title+=f' ({b["subclass"]} · {b["focus"]})'
        label=f'{b["mode"]} · {title}'
        row={"label":label,"payload":payload,"card":i}
        if i in grouped:row["family"]=grouped[i]
        if payload and len(payload["equipped"])==10:
            # Keep version 17 tracker files readable: a legacy tracker opens
            # the gear-only draft; v18 uses the complete validated preview.
            row["payload"]={**payload,"equipped":payload["equipped"][:9]}
            row["preview"]=payload
            row["after"]="Verify the staged Artifact and all seven perks after equipping."
        elif payload and b.get("mode")=="PvE" and b.get("artifact",{}).get("status") in ("conditional","recommended"):
            row["after"]="Artifact not staged. Set its listed perks in game."
        if not payload:
            row["classType"]=preview["classType"] if preview else CLASS.get(b.get("subclass_fit",{}).get("class"))
            row["manual"]=" ".join(x for x in (b.get("setup"),b.get("weapons"),b.get("armor")) if x)
            row["notice"]=" ".join(v.get("missing") or v["notices"]) if v else "No DIM preview was verified for this build."
            if preview:
                # Standalone reports may open this; the tracker deliberately
                # leaves payload null so it never verifies or returns a partial loan.
                row["partialPreview"]=preview
                row["after"]=f'Partial preview: {gear_count(preview)}/8 gear copies. Finish setup from the build card.'
        result.append(row)
    return result

def pick(entries):
    if not entries:return None
    if not any("family" in row for row in entries):return secrets.choice(entries)
    groups={}
    for i,row in enumerate(entries):groups.setdefault(row.get("family",("single",i)),[]).append(row)
    choices=secrets.choice(list(groups.values()))
    return choices[0] if len(choices)==1 else secrets.choice(choices)

STYLE="""
.crucible {margin:1rem 0;padding:1rem;background:#eef7f7;border:1px solid #b1cbd0;border-radius:.85rem}
.crucible-title-row{display:flex;gap:.65rem;align-items:center;margin-bottom:.45rem}
.crucible-mark{display:grid;place-items:center;flex:0 0 2.5rem;height:2.5rem;border-radius:.55rem;background:#175953;color:#fff}
.crucible h2 {margin:0;color:inherit;font-size:1.24rem;line-height:1.15}.crucible p{margin:.35rem 0}
.crucible .crucible-scope{font-size:.85rem}
.crucible-result:empty{display:none}
.crucible-roll {display:inline-flex;align-items:center;min-height:44px;padding:.35rem .75rem;
 background:#115c64;color:white!important;border-radius:.5rem;text-decoration:none;font-weight:700}
.crucible-links{display:flex;align-items:center;flex-wrap:wrap;gap:.5rem .8rem;margin-top:.5rem}
.crucible-links[hidden],#crucible-manual[hidden]{display:none}
.crucible-links button,.crucible-links a{min-height:44px;font:inherit}
.crucible-url{width:100%;font:inherit;box-sizing:border-box}
.crucible-options{flex-basis:100%}
.crucible-options summary{cursor:pointer}
.crucible-result{font-weight:650;min-height:1.6em}
@media print {.crucible{display:none!important}}
"""

JS=r'''
(() => {
  const data=document.getElementById('crucible-pool');
  const button=document.getElementById('crucible-roll');
  const result=document.getElementById('crucible-result');
  const last=document.getElementById('crucible-last');
  const manual=document.getElementById('crucible-manual');
  const links=document.getElementById('crucible-links');
  const copy=document.getElementById('crucible-copy');
  const field=document.getElementById('crucible-url');
  const status=document.getElementById('crucible-copy-status');
  if(!data||!button||!result||!last||!manual||!links||!copy||!field||!status)return;
  const entries=JSON.parse(data.textContent);
  const families=new Map();
  for(const row of entries){
    const key=row.family??('single-'+row.card);
    if(!families.has(key))families.set(key,[]);
    families.get(key).push(row);
  }
  const groups=[...families.values()];
  function unbiasedIndex(n){
    if(!globalThis.crypto || typeof globalThis.crypto.getRandomValues!=='function'){
      return Math.floor(Math.random()*n);
    }
    const word=new Uint32Array(1);
    const limit=0x100000000-(0x100000000%n);
    do{globalThis.crypto.getRandomValues(word)}while(word[0]>=limit);
    return word[0]%n;
  }
  const storageKey='buildcraft:last-round:'+location.pathname;
  const payloadOf=row=>row.preview||row.payload||row.partialPreview;
  const dimUrl=row=>'https://app.destinyitemmanager.com/loadouts?loadout='+encodeURIComponent(JSON.stringify(payloadOf(row)));
  function show(row){
    const preview=payloadOf(row);
    result.textContent='Rolled: '+row.label+(row.after?' · '+row.after:'');
    manual.hidden=!!row.payload;
    manual.textContent=row.payload?'':row.partialPreview?(row.notice||''):'Set this one up manually. '+row.notice+' '+row.manual;
    links.hidden=!preview;
    status.textContent='';
    field.value=preview?dimUrl(row):'';
    if(preview)last.href=field.value;
    else last.removeAttribute('href');
  }
  let prepared;
  function prepare(){
    if(!groups.length)return;
    const choices=groups[unbiasedIndex(groups.length)];
    prepared=choices.length===1?choices[0]:choices[unbiasedIndex(choices.length)];
    // Set the real destination *before* the click, including for mobile link handlers.
    button.href=payloadOf(prepared)?dimUrl(prepared):'#crucible-result';
  }
  try{
    const prior=JSON.parse(sessionStorage.getItem(storageKey));
    const row=prior&&entries.find(x=>x.card===prior.card&&x.label===prior.label);
    if(row)show(row);
  }catch{}
  prepare();
  copy.addEventListener('click',async()=>{
    const url=field.value;
    if(!url)return;
    try{
      await navigator.clipboard.writeText(url);
      if(field.value===url)status.textContent='Copied. In DIM: Loadouts → Import Loadout.';
    }catch{
      if(field.value!==url)return;
      document.getElementById('crucible-options').open=true;
      field.focus();field.select();field.setSelectionRange(0,url.length);
      status.textContent='Copy the selected link, then paste it in DIM.';
    }
  });
  button.addEventListener('click',(event)=>{
    if(!prepared){event.preventDefault();return;}
    const rolled=prepared;
    show(rolled);
    try{sessionStorage.setItem(storageKey,JSON.stringify({card:rolled.card,label:rolled.label}));}catch{}
    if(!payloadOf(rolled))event.preventDefault();
    // Let the trusted link activation navigate first. After Back, the result is retained
    // and the next tap is ready. No new tab, async import, or popup needed.
    setTimeout(prepare,0);
  });
})();
'''

def panel(entries):
    if not entries:return ""
    ready=sum(bool(x["payload"] or x.get("partialPreview")) for x in entries)
    families=len({x.get("family",("single",i)) for i,x in enumerate(entries)})
    scope=f'{families} builds · {len(entries)} setups · PvE or PvP'
    if ready!=len(entries):
        scope+=f' · {ready} DIM-ready'
    values=json.dumps(entries,separators=(",",":"),ensure_ascii=True).replace("<",r"\u003c")
    return (f'<section class="crucible" aria-labelledby="crucible-title"><div class="crucible-title-row">'
            '<span class="crucible-mark" aria-hidden="true"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="4"/><path d="M8 8h.01M16 8h.01M12 12h.01M8 16h.01M16 16h.01"/></svg></span>'
            f'<div><h2 id="crucible-title">Private Crucible</h2><p class="crucible-scope">{scope}</p></div></div>'
            '<a id="crucible-roll" class="crucible-roll" href="#crucible-result" rel="noreferrer">Roll any build</a>'
            '<p id="crucible-result" class="crucible-result" role="status" aria-live="polite"></p>'
            '<p id="crucible-manual" hidden></p>'
            '<div id="crucible-links" class="crucible-links" hidden>'
            '<a id="crucible-last" class="crucible-roll" target="_blank" rel="noopener noreferrer">Open in DIM</a>'
            '<button id="crucible-copy" type="button">Copy DIM link</button>'
            '<span id="crucible-copy-status" role="status"></span>'
            '<details id="crucible-options" class="crucible-options"><summary>Import help</summary>'
            '<p>In the DIM app, open <b>Loadouts → Import Loadout</b> and paste the link.</p>'
            '<label>Private link for this roll<input id="crucible-url" class="crucible-url" type="text" readonly spellcheck="false"></label>'
            '</details></div>'
            '<noscript><p>Open in a browser with JavaScript to roll.</p></noscript>'
            f'<script type="application/json" id="crucible-pool">{values}</script></section>')

def companion(entries,path):
    if not entries:return
    path.write_text(f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Private Crucible Roller</title><style>
body{{margin:0;background:#f4f7fa;color:#122536;font:16px/1.5 system-ui,sans-serif}}
main{{max-width:40rem;padding:1.2rem;margin:auto}}a{{color:#115c64}}[hidden]{{display:none!important}}
{STYLE}</style></head><body><main><h1>Destiny Buildcraft</h1>
<p>Personal roller. Keep this file private; its preview links contain references to your exact DIM gear.</p>
{panel(entries)}</main><script>{JS}</script></body></html>''',encoding="utf-8")
