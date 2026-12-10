"""Read-only private-match picks, independent of inventory or filters."""
import html
import json

import build_choices


def pool(ordered):
    families = {i: root for root, indexes in build_choices.families(ordered).items()
                for i in indexes}
    return [{"card": i, "family": families[i], "label": (
        f'{b["mode"]} · {b["subclass"]} · {b["focus"]} · {b["name"]}'
    )} for i, b in enumerate(ordered)]


STYLE = """
.crucible{margin:1rem 0;padding:1rem;border:1px solid var(--line);border-radius:.85rem;background:var(--paper)}
.crucible h2,.crucible p{margin:.35rem 0}
.crucible .crucible-scope{font-size:.9rem}
.crucible-roll{min-height:44px;padding:.35rem .75rem;border:0;background:#115c64;color:#fff;border-radius:.5rem;font:inherit;font-weight:700;cursor:pointer}
#crucible-view{display:inline-flex;align-items:center;min-height:44px;padding:.25rem .55rem}
#crucible-view[hidden],.crucible-result:empty{display:none}
@media print{.crucible{display:none!important}}
"""


def panel(entries):
    if not entries:
        return ""
    n = len({row["family"] for row in entries})
    data = json.dumps(entries, separators=(",", ":"), ensure_ascii=True).replace("<", r"\u003c")
    scope = html.escape(f"{n} builds · {len(entries)} setups · PvE or PvP")
    return (f'<section class="crucible" aria-labelledby="crucible-title"><h2 id="crucible-title">Private Crucible</h2>'
            f'<p class="crucible-scope">{scope}</p>'
            '<p>Roll a setup, then equip it manually in Destiny.</p>'
            '<button class="crucible-roll" id="crucible-roll" type="button" disabled>Roll any build</button>'
            '<p id="crucible-result" class="crucible-result" role="status"></p>'
            '<a id="crucible-view" hidden>View rolled setup</a>'
            '<noscript><p>Enable JavaScript to roll a build.</p></noscript>'
            f'<script type="application/json" id="crucible-pool">{data}</script></section>')


JS = r"""
(() => {
  const data=document.getElementById('crucible-pool');
  if(!data)return;
  const entries=JSON.parse(data.textContent);
  const roll=document.getElementById('crucible-roll');
  const result=document.getElementById('crucible-result');
  const view=document.getElementById('crucible-view');
  const families=new Map();
  for(const row of entries){
    if(!families.has(row.family))families.set(row.family,[]);
    families.get(row.family).push(row);
  }
  const all=[...families.values()];
  const key='buildcraft:manual-round:'+location.pathname;
  const choice=a=>a[Math.floor(Math.random()*a.length)];
  const show=row=>{
    result.textContent='Rolled: '+row.label;
    view.href='#setup-'+row.card;
    view.hidden=false;
  };
  try{
    const last=JSON.parse(sessionStorage.getItem(key));
    const match=last&&entries.find(r=>r.card===last.card&&r.label===last.label);
    if(match)show(match);
  }catch{}
  roll.disabled=!all.length;
  roll.addEventListener('click',()=>{
    if(!all.length)return;
    const row=choice(choice(all));
    show(row);
    try{sessionStorage.setItem(key,JSON.stringify(row));}catch{}
  });
  view.addEventListener('click',event=>{
    if(event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return;
    const id=view.hash.slice(1);
    if(!document.getElementById(id))return;
    event.preventDefault();
    document.dispatchEvent(new CustomEvent('buildcraft:view-setup',{detail:id}));
  });
})();
"""
