export const roundPanel=`<details id="tracked-rounds"><summary>Track and return round gear</summary>
<p>Use a tracked roll when you want Buildcraft to return borrowed gear later. Your builds are already loaded.</p>
<p id="round-connection">Checking Bungie connection…</p>
<div class="actions"><button id="round-demo">Try a sample round</button><a id="round-signin" class="button" href="/bungie/connect" hidden>Connect Bungie</a></div>
<div id="round-demo-detail" hidden><p id="round-demo-text"></p><button id="round-demo-next">Sample next round</button></div>
<details id="round-setup" hidden><summary>Bungie setup</summary><p>Live returns need a <a href="https://www.bungie.net/en/Application" target="_blank" rel="noopener noreferrer">Bungie developer app</a> tied to this Buildcraft Site. The callback is this Site’s address followed by <code>/bungie/return</code>. Keep credentials in the Site’s secret settings, not in chat.</p></details>
<div id="round-live" hidden>
<label>Character<select id="round-character"></select></label>
<p id="round-file-status"></p>
<div class="actions"><button id="round-next" class="primary" disabled>Roll tracked build</button><a id="round-open" class="button" hidden target="_blank" rel="noopener noreferrer">Open in DIM</a><button type="button" id="round-copy" hidden>Copy DIM link</button><input id="round-link" readonly aria-label="Private DIM link for this round" hidden><button id="round-reset" hidden>Reset round gear</button><button id="round-review" hidden>Check what DIM equipped</button><button id="round-confirm" class="primary" hidden>Confirm and return previous gear</button><button id="round-forget" hidden>Forget this tracker</button></div>
<p id="round-picked"></p><ul id="round-moves"></ul>
</div>
<p class="status" id="round-status" role="status" aria-live="polite"></p>
<p>Do this in orbit between matches. Review and equip the full build in DIM. Buildcraft returns gear only after you confirm; it never clears your inventory or overwrites a loadout slot.</p></details>`;

export const roundJS=`
const q=id=>document.getElementById(id);
const SESSION="buildcraft-crucible-v1:";
let storageKey=null,activePreview=null,activeLabel="",manualDetail="";
let builds=[],memo={},chars=[],signed=false,canReturn=false,busy=false,demoRound=0,confirmedRoll=null,resetting=false;
function persist(){if(storageKey)try{localStorage.setItem(storageKey,JSON.stringify({
 target:memo.target,pending:memo.pending,journal:memo.journal,resume:memo.resume
}))}catch{}}
function tell(s){q("round-status").textContent=s}
function setBusy(on){busy=on;for(const k of ["round-next","round-reset","round-review","round-confirm"])q(k).disabled=on}
async function req(path,body){const r=await fetch("/api/crucible/"+path,body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});const j=await r.json();if(!r.ok)throw Error(j.error||"Buildcraft could not check that round.");return j}
function labelOf(x){return ["Titan","Hunter","Warlock"][x.classType]||"Guardian"}
function current(){return chars.find(c=>c.id===q("round-character").value)}
function dimURL(href){try{const u=new URL(href);return u.origin==="https://app.destinyitemmanager.com"&&u.pathname==="/loadouts"&&!u.username&&!u.password&&u.searchParams.has("loadout")}catch{return false}}
function setList(rows){const ul=q("round-moves");ul.replaceChildren();for(const x of rows){const li=document.createElement("li");li.textContent=x;ul.append(li)}}
function classBuilds(){const cls=current()?.classType;return cls===undefined?[]:builds.filter(b=>b.payload?b.payload.classType===cls:b.classType===null||b.classType===cls)}
function update(){
 const valid=classBuilds();
 q("round-file-status").textContent=builds.length?valid.length+" eligible builds for this character.":"No verified tracked builds for this character.";
 q("round-next").disabled=busy||!valid.length||!!memo.pending;
 q("round-reset").hidden=!memo.journal||!!memo.pending||!canReturn;
 q("round-reset").disabled=busy;
 q("round-review").hidden=!memo.pending;
 q("round-review").textContent=resetting?"Review gear to return":"Check what DIM equipped";
 q("round-confirm").textContent=resetting?"Confirm return":"Confirm and return previous gear";
 q("round-confirm").hidden=!confirmedRoll;
 q("round-forget").hidden=!memo.pending&&!memo.journal;
 if(memo.pending&&dimURL(activePreview)){q("round-open").href=activePreview;q("round-open").hidden=false}else{q("round-open").removeAttribute("href");q("round-open").hidden=true}
 q("round-copy").hidden=q("round-open").hidden;
 if(q("round-copy").hidden){q("round-link").hidden=true;q("round-link").value="";}
 q("round-character").disabled=!!memo.target;
 q("round-picked").textContent=manualDetail?activeLabel+" · "+manualDetail:activeLabel;
}
async function boot(){
 try{
  const entries=JSON.parse(q("crucible-pool")?.textContent||"[]");
  if(!Array.isArray(entries)||entries.length>1500)throw Error("Buildcraft could not read the report’s round choices.");
  // No automatic re-roll. Partial and manual options remain in Quick Roll;
  // tracked rolls need all eight verified pieces to prove the loan.
  builds=entries.filter(b=>[0,1,2].includes(b.payload?.classType)&&b.payload.equipped?.length===9);
  const out=await req("status");signed=out.signed;canReturn=out.canReturn;
  q("round-setup").hidden=out.ready;
  if(location.hash==="#tracked-rounds"||new URLSearchParams(location.search).has("bungie")){
   q("tracked-rounds").open=true;
  }
  q("round-signin").hidden=!out.ready||signed;
  q("round-connection").textContent=!out.ready?"Live returns aren’t connected yet. Try a sample without moving anything.":!signed?"Connect Bungie to start a tracked live session.":!canReturn?"Connected for reads. Automatic returns are off until the app is configured for move permission.":"Connected. Review each transfer before it runs.";
  if(signed&&typeof out.scope==="string"&&/^[A-Za-z0-9_-]{43}$/.test(out.scope)){
   storageKey=SESSION+out.scope;
   try{memo=JSON.parse(localStorage.getItem(storageKey)||"{}")}catch{memo={}}
   chars=(await req("characters")).characters;
   for(const id of chars){const o=document.createElement("option");o.value=id.id;o.textContent=labelOf(id);q("round-character").append(o)}
   if(memo.target)q("round-character").value=memo.target;
   q("round-live").hidden=false;
   if(memo.pending){
    try{const out=await req("resume",{pending:memo.pending});activePreview=out.url;activeLabel=out.label;resetting=!!out.reset}
    catch(e){tell(e.message)}
   }
  }
  update();
 }catch(e){tell(e.message)}
}
function uniform(rows){const max=0x100000000-(0x100000000%rows.length),b=new Uint32Array(1);do{crypto.getRandomValues(b)}while(b[0]>=max);return rows[b[0]%rows.length]}
function rollFamily(rows){
 const groups=new Map();
 rows.forEach((row,i)=>{
  const key=Number.isSafeInteger(row.family)&&row.family>=0?row.family:"single-"+i;
  if(!groups.has(key))groups.set(key,[]);
  groups.get(key).push(row);
 });
 const group=uniform([...groups.values()]);
 return group.length===1?group[0]:uniform(group);
}
q("round-copy").onclick=async()=>{
 const href=activePreview;
 if(!dimURL(href))return;
 try{await navigator.clipboard.writeText(href);tell("Copied. In DIM, go to Loadouts → Import Loadout.")}
 catch{
  const field=q("round-link");
  field.hidden=false;field.value=href;field.focus();field.select();field.setSelectionRange(0,href.length);
  tell("Copy the selected link, then paste it into DIM → Loadouts → Import Loadout.");
 }
};
q("round-character").onchange=update;
q("round-next").onclick=async()=>{
 if(busy||memo.pending)return;
 const target=current()?.id, valid=classBuilds();
 if(!target||!valid.length)return;
 setBusy(true);
 try{
   const b=rollFamily(valid);
   manualDetail="";
   const x=await req("prepare",{target,card:b.card,journal:memo.journal||null});
   memo={...memo,target,pending:x.pending};activePreview=x.url;activeLabel=x.label;
   resetting=false;confirmedRoll=null;persist();setList([]);
   tell("Round drafted. Open it in DIM, check the gear, subclass, mods and any listed Artifact, then Equip. Come back here to check what moved.");
 }catch(e){tell(e.message)}finally{setBusy(false);update()}
};
q("round-reset").onclick=async()=>{
 if(busy||!canReturn||!memo.journal||memo.pending)return;
 setBusy(true);
 try{
  const x=await req("prepare-reset",{journal:memo.journal});
  memo={...memo,pending:x.pending};
  resetting=true;confirmedRoll=null;activePreview=null;activeLabel=x.label;manualDetail="";
  persist();setList([]);
  const out=await req("review",{pending:memo.pending});
  confirmedRoll=out.review;setList(out.lines);
  tell("Check the list before confirming. Only gear borrowed for this round can move.");
 }catch(e){tell(e.message)}finally{setBusy(false);update()}
};
q("round-review").onclick=async()=>{
 if(busy||!memo.pending)return;setBusy(true);
 try{
   const out=await req("review",{pending:memo.pending,resume:memo.resume||null});
   confirmedRoll=out.review;setList(out.lines);
   tell(out.canReturn?(resetting?"Check which borrowed pieces will be returned.":"New round verified. Check which prior pieces will be returned."):out.hasMoves?"New round verified. Move permission is off; the listed pieces were not moved.":"New round verified. No gear needs a return.");
 }catch(e){confirmedRoll=null;tell(e.message)}finally{setBusy(false);update()}
};
q("round-confirm").onclick=async()=>{
 if(busy||!confirmedRoll||!memo.pending)return;setBusy(true);
 try{
  const out=await req("finish",{pending:memo.pending,review:confirmedRoll,resume:memo.resume||null,confirmed:true});
  setList(out.lines);
  if(out.complete){
    memo=resetting?{}:{target:memo.target,journal:out.journal};activePreview=null;resetting=false;
    tell(out.message);
  }else{
    if(out.resume)memo.resume=out.resume;
    tell(out.message);
  }
  confirmedRoll=null;persist();
 }catch(e){confirmedRoll=null;tell(e.message)}finally{setBusy(false);update()}
};
q("round-forget").onclick=()=>{
 if(busy||!window.confirm("Forget this local tracker? This does not return any items. You may need to move borrowed gear manually in DIM."))return;
 memo={};resetting=false;confirmedRoll=null;activePreview=null;activeLabel="";manualDetail="";persist();setList([]);tell("Local tracking cleared. No gear moved.");update();
};
q("round-demo").onclick=async()=>{try{const out=await req("sample");demoRound=1;q("round-demo-detail").hidden=false;q("round-demo-text").textContent="Sample round 1: two pieces borrowed from the Vault and one from another character. "+out.noMoves}catch(e){tell(e.message)}};
q("round-demo-next").onclick=async()=>{try{const out=await req("sample");demoRound++;q("round-demo-text").textContent="Sample round "+demoRound+": "+[out.carry,out.vault,out.other,out.noMoves].join(" ")}catch(e){tell(e.message)}};
boot();
`;
