import {VAULT,validId,roundBuild,readProfile,stage,checkNext,planReturns,executeReturns,rollDemo} from "./rounds.js";
import {roundPanel,roundJS} from "./rounds-ui.js";
function siteOrigin(env) {
 try{
  if(typeof env.BUILDCRAFT_ORIGIN!=="string")return null;
  const u=new URL(env.BUILDCRAFT_ORIGIN.trim());
  return u.protocol==="https:"&&u.hostname.endsWith(".chatgpt.site")&&!u.port&&!u.username&&!u.password&&u.pathname==="/"&&!u.search&&!u.hash?u.origin:null;
 }catch{return null}
}
const BUNGIE = "https://www.bungie.net";
const STATE = "__Host-vault_state", SESSION = "__Host-vault_session";
const WEAPONS = [1498876634,2465295065,953998645];
const ARMOR = [3448274439,3551918588,14239492,20886954,1585787867];
const stats = { 2996146975:"Weapons",392767087:"Health",1943323491:"Class",1735777505:"Grenade",4244567218:"Melee",144602215:"Super" };
const text = new TextEncoder();
const ready = env => Boolean(siteOrigin(env) && env.BUNGIE_CLIENT_ID && env.BUNGIE_CLIENT_SECRET && env.BUNGIE_API_KEY && env.BUILDCRAFT_SESSION_KEY?.length >= 32);
const headers = {"Cache-Control":"no-store","Referrer-Policy":"no-referrer","X-Content-Type-Options":"nosniff","Content-Security-Policy":"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"};
const reply = (x,type="application/json",status=200,extra={}) => new Response(type==="application/json"?JSON.stringify(x):x,{status,headers:{...headers,"Content-Type":type+"; charset=utf-8",...extra}});
const go = (where, pairs=[]) => {const h=new Headers(headers);h.set("Location",where); for(const [name,v] of pairs) h.append("Set-Cookie",v);return new Response(null,{status:303,headers:h})};
const cookie = (name,val,age) => name+"="+val+"; Path=/; Max-Age="+age+"; Secure; HttpOnly; SameSite=Lax";
const read = (r,n) => (r.headers.get("cookie")||"").split(/;\s*/).find(s=>s.startsWith(n+"="))?.slice(n.length+1);
const enc = a => btoa(String.fromCharCode(...a)).replaceAll("+","-").replaceAll("/","_").replaceAll("=","");
const dec = a => Uint8Array.from(atob(a.replaceAll("-","+").replaceAll("_","/")),x=>x.charCodeAt(0));
const random = () => enc(crypto.getRandomValues(new Uint8Array(24)));
async function key(env) {return crypto.subtle.importKey("raw",await crypto.subtle.digest("SHA-256",text.encode(env.BUILDCRAFT_SESSION_KEY)),{name:"AES-GCM"},false,["encrypt","decrypt"])}
async function seal(value,env,user,kind) {
  const iv=crypto.getRandomValues(new Uint8Array(12));
  const data=await crypto.subtle.encrypt({name:"AES-GCM",iv,additionalData:text.encode(kind+":"+user)},await key(env),text.encode(JSON.stringify(value)));
  return enc(iv)+"."+enc(new Uint8Array(data))
}
async function unseal(token,env,user,kind) {try {const [a,b]=token.split(".");const data=await crypto.subtle.decrypt({name:"AES-GCM",iv:dec(a),additionalData:text.encode(kind+":"+user)},await key(env),dec(b));const v=JSON.parse(new TextDecoder().decode(data));return v.exp>Date.now()?v:null}catch{return null}}
async function bungieFetch(url, options, timeout=12000){
 const controller=new AbortController();
 const timer=setTimeout(()=>controller.abort(),timeout);
 try{return await fetch(url,{...options,redirect:"manual",signal:controller.signal})}
 finally{clearTimeout(timer)}
}
async function api(path,env,token) {
 const r=await bungieFetch(BUNGIE+"/Platform"+path,{headers:{"X-API-Key":env.BUNGIE_API_KEY,...(token?{Authorization:"Bearer "+token}:{})}});
 if(r.status===401)throw Object.assign(new Error("Bungie sign-in expired. Reconnect to refresh your vault."),{status:401});
 if(!r.ok)throw Error("Bungie could not return that data right now.");
 const d=await r.json();
 if(d.ErrorCode!==1||!d.Response)throw Error("Bungie could not return that data right now.");
 return d.Response
}
function normalize(p) {
 const list=[], instances=p.itemComponents?.instances?.data||{}, sv=p.itemComponents?.stats?.data||{}, sockets=p.itemComponents?.sockets?.data||{}, plugs=p.itemComponents?.reusablePlugs?.data||{};
 function append(rows,where,equipped=false) {
  for(const it of rows||[]){
   const {itemHash:h,itemInstanceId:id,bucketHash:b}=it;
   if(!id || list.some(x=>x.id===id)) continue;
   const ins=instances[id]||{}, values=sv[id]?.stats||{};
   const weapon=WEAPONS.includes(b)||ins.damageType>0, armor=ARMOR.includes(b)||ins.primaryStat?.statHash===3897883278||Object.keys(values).some(k=>stats[k]);
   if(!weapon&&!armor)continue;
   const active=(sockets[id]?.sockets||[]).filter(s=>s.isVisible!==false&&s.plugHash).map(s=>s.plugHash);
   const choices=weapon?Object.values(plugs[id]?.plugs||{}).flat().filter(q=>q.plugItemHash&&q.canInsert!==false).map(q=>q.plugItemHash):[];
   list.push({id,h,t:weapon?"Weapon":"Armor",where,equipped,p:ins.primaryStat?.value??null,tier:ins.gearTier??null,element:ins.damageType??null,stats:armor?Object.fromEntries(Object.entries(values).filter(([k])=>stats[k]).map(([k,v])=>[stats[k],v.value])):null,active:[...new Set(active)],choices:[...new Set(choices)]})
  }
 }
 for(const [id,v] of Object.entries(p.characterEquipment?.data||{})) append(v.items,["Titan","Hunter","Warlock"][p.characters?.data?.[id]?.classType]||"Character",true);
 for(const [id,v] of Object.entries(p.characterInventories?.data||{}))append(v.items,["Titan","Hunter","Warlock"][p.characters?.data?.[id]?.classType]||"Character");
 append(p.profileInventory?.data?.items,"Vault");
 return list
}
const sample = [
 {id:"demo1",h:1,t:"Armor",where:"Hunter",equipped:true,p:400,tier:4,stats:{Health:28,Grenade:22},active:[],choices:[]},
 {id:"demo2",h:2,t:"Armor",where:"Vault",equipped:false,p:400,tier:5,stats:{Health:32,Melee:25},active:[],choices:[]},
 {id:"demo3",h:3,t:"Weapon",where:"Hunter",equipped:true,p:400,tier:5,stats:null,element:1,active:[4],choices:[5]},
];
const demoDefs = {1:{n:"Crystocrene Cowl",kind:"Helmet"},2:{n:"Prime Zealot Strides",kind:"Leg Armor"},3:{n:"Example Pulse Rifle",kind:"Pulse Rifle"},4:{n:"Attrition Orbs"},5:{n:"Frenzy"}};
const style = `
:root{color-scheme:dark;--ink:#f3f6f7;--muted:#a6b9bf;--line:#29414a;--mint:#a9f5cf;--panel:#10242b;background:#071318;color:var(--ink);font:16px/1.55 system-ui,sans-serif}
*{box-sizing:border-box}body{margin:0}main{max-width:54rem;margin:auto;padding:3rem 1.25rem 4rem}.eyebrow{font-size:.875rem;letter-spacing:.12em;text-transform:uppercase;color:var(--mint);font-weight:700}.hero h1{font-size:clamp(2.6rem,8vw,5rem);line-height:1;margin:.4rem 0 1rem;letter-spacing:-.05em}.hero p{max-width:37rem;margin-bottom:1.6rem}.muted,p{color:var(--muted)}.panel{border:1px solid var(--line);border-radius:1.2rem;background:var(--panel);padding:1.25rem;margin-top:1rem}.panel h2{margin:0 0 .4rem;font-size:1.25rem}button,.button,select,input,textarea{font:inherit;border-radius:.65rem;padding:.64rem .85rem;border:1px solid var(--line);background:#132e37;color:var(--ink)}button,.button{cursor:pointer;text-decoration:none;min-height:44px;display:inline-flex;align-items:center;font-weight:650}.primary{background:var(--mint);color:#082129;border-color:transparent}.actions{display:flex;gap:.6rem;flex-wrap:wrap;align-items:center}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(11rem,1fr));gap:.75rem}label{display:grid;gap:.25rem;color:var(--muted)}textarea{width:100%;min-height:12rem;margin-top:.75rem;resize:vertical}ul{padding-left:1.3rem}li{margin:.4rem 0}.status{min-height:1.55rem;color:var(--mint);margin:.75rem 0 0}.samples{color:#ffd6a7}a{color:var(--mint)}[hidden]{display:none!important}button:disabled{opacity:.45;cursor:default}*:focus-visible{outline:2px solid var(--mint);outline-offset:3px}@media(max-width:480px){main{padding:2rem 1rem 3rem}.panel{padding:1rem}}
`;
const html = `<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Buildcraft</title><link rel="stylesheet" href="/style.css"><main><header class="hero"><div class="eyebrow">Private Destiny 2 inventory helper</div><h1>Buildcraft</h1><p>Turn the weapons and armor you already own into a gear snapshot Buildcraft can use to recommend builds. Reading your gear never moves or equips it.</p></header><section class="panel"><h2>Your inventory</h2><p id="connection">Checking connection…</p><div class="actions"><a id="connect" class="button primary" href="/bungie/connect" hidden>Connect Bungie</a><button id="reload" class="primary" hidden>Read my vault</button><button class="button" id="download" hidden>Download ranking snapshot</button><button id="logout" hidden>Disconnect</button><button id="demo">Try sample gear</button></div><p class="status" id="sync-status" role="status"></p></section><section id="results" class="panel" hidden><h2>Copy gear for Buildcraft</h2><p id="summary"></p><div class="grid"><label>Gear<select id="type"><option>All gear</option><option>Armor</option><option>Weapon</option></select></label><label>Search by name<input id="query" placeholder="e.g. Crystocrene"></label><label>Build goal<select id="goal"><option>Orb generation + healing</option><option>Hard PvE survival</option><option>General PvE</option><option>PvP</option></select></label></div><ul id="preview"></ul><div class="actions"><button class="primary" id="copy">Copy gear for Buildcraft</button><button id="previous">Previous</button><button id="next">Next</button><span id="part"></span></div><textarea id="snapshot" readonly aria-label="Build snapshot"></textarea><p class="status" id="copy-status" role="status"></p></section>${roundPanel}<footer><p>Reading gear is read-only. The round tracker moves only the items you confirm after equipping the next round in DIM.</p></footer></main><script type="module" src="/client.js"></script><script type="module" src="/crucible.js"></script></html>`;
const js = `
const $=s=>document.querySelector(s);
let gear=[],defs={},sample=false,resolving=false,parts=[],page=0;
async function call(path,opt){const r=await fetch(path,opt);const j=await r.json();if(!r.ok)throw Error(j.error||"Buildcraft could not complete that request.");return j}
function descriptor(x){return defs[x.h]||{n:"Item #"+x.h,kind:x.t}}
function names(ids){return ids.map(i=>defs[i]?.n||"#"+i).filter(x=>x&&!["Default Ornament","Default Shader","Empty Mod Socket","Empty Catalyst Socket","Default Appearance","No Tracker"].includes(x))}
function render(){
 const q=$("#query").value.trim().toLowerCase(),type=$("#type").value;
 const visible=gear.filter(x=>(type==="All gear"||type===x.t)&&(!q||[descriptor(x).n,descriptor(x).kind,x.where,...names(x.active),...names(x.choices)].join(" ").toLowerCase().includes(q)));
 $("#results").hidden=false;$("#summary").textContent=(sample?"Sample inventory, not your gear. ":"")+visible.length+" of "+gear.length+" items shown"+(resolving?" · resolving names…":"")+".";
 $("#summary").className=sample?"samples":"";
 $("#preview").replaceChildren();
 for(const x of visible.slice(0,5)){const li=document.createElement("li");li.textContent=descriptor(x).n+" · "+descriptor(x).kind+(x.equipped?" · equipped":"");$("#preview").append(li)}
 const lines=visible.map((x,i)=>{
  const d=descriptor(x), st=Object.entries(x.stats||{}).map(([n,v])=>n+" "+v).join(", ");
  return (i+1)+". "+[d.n,d.kind,d.rarity,d.ammo,d.className,x.t==="Weapon"&&["","Kinetic","Arc","Solar","Void","Raid","Stasis","Strand"][x.element],x.where+(x.equipped?" (equipped)":""),x.tier?"tier "+x.tier:"",x.p?"power "+x.p:"",st,names(x.active).length?"slotted: "+names(x.active).join(", "):"",names(x.choices).length?"selectable: "+names(x.choices).join(", "):""].filter(Boolean).join(" | ");
 });
 parts=[];let chunk=[],len=0;
 for(const line of lines){if(len+line.length>9500&&chunk.length){parts.push(chunk);chunk=[];len=0}chunk.push(line);len+=line.length+1}if(chunk.length)parts.push(chunk);
 page=Math.max(0,Math.min(page,parts.length-1));
 $("#part").textContent=parts.length?"Part "+(page+1)+" of "+parts.length:"No matching gear";
 $("#previous").disabled=page<=0;$("#next").disabled=page>=parts.length-1;$("#copy").disabled=!parts.length||resolving;
 $("#snapshot").value=parts.length?[(sample?"SAMPLE ONLY — ":"")+"Destiny 2 inventory snapshot · part "+(page+1)+"/"+parts.length,"Goal: "+$("#goal").value,"Filter: "+type+(q?" / "+q:""),...parts[page]].join("\\n"):"";
}
function setup(r){$("#connection").textContent=!r.ready?"Live Bungie setup is pending. The sample below lets you test sharing without linking an account.":r.signed?"Bungie connected. Read your vault when you’re ready.":"Connect through Bungie to read your character inventory and vault.";$("#connect").hidden=!r.ready||r.signed;$("#reload").hidden=!r.signed;$("#download").hidden=!r.signed;$("#logout").hidden=!r.signed;}
async function download(){
 const button=$("#download"), status=$("#sync-status");
 button.disabled=true; status.textContent="Reading a fresh Bungie snapshot…";
 try{
  const snapshot=await call("/api/inventory-snapshot");
  const url=URL.createObjectURL(new Blob([JSON.stringify(snapshot)],{type:"application/json"}));
  const link=document.createElement("a");
  link.href=url; link.download="Buildcraft-Bungie-Inventory.json"; link.click();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
  status.textContent="Snapshot ready. Keep it private and use it to generate your next report.";
 }catch(e){status.textContent=e.message}
 finally{button.disabled=false}
}
$("#download").addEventListener("click",download);
async function live(){
 const button=$("#reload");button.disabled=true;$("#demo").disabled=true;$("#sync-status").textContent="Reading your Destiny 2 inventory…";
 try{
  const d=await call("/api/gear");gear=d.items;defs={};page=0;sample=false;resolving=true;render();
  const ids=[...new Set(gear.flatMap(x=>[x.h,...x.active,...x.choices]))];let cursor=0,failed=0;
  async function worker(){while(cursor<ids.length){const next=ids.slice(cursor,cursor+12);cursor+=12;try{const a=await call("/api/defs?h="+next.join(","));Object.assign(defs,a);failed+=next.length-Object.keys(a).length}catch{failed+=next.length}$("#sync-status").textContent="Resolving your gear names and perks…";}}
  await Promise.all([worker(),worker()]);resolving=false;render();$("#sync-status").textContent=gear.length+" items read."+ (failed?" Some names could not be resolved and are shown as game IDs.":"");
 }catch(e){resolving=false;$("#sync-status").textContent=e.message}finally{button.disabled=false;$("#demo").disabled=false}
}
$("#demo").onclick=async()=>{try{const d=await call("/api/sample");sample=true;gear=d.items;defs=d.defs;page=0;resolving=false;$("#sync-status").textContent="Showing sample gear only.";render()}catch(e){$("#sync-status").textContent=e.message}};
$("#reload").onclick=live;
$("#logout").onclick=async()=>{try{await call("/api/disconnect",{method:"POST"});location.replace("/")}catch(e){$("#sync-status").textContent=e.message}};
for(const id of ["type","query","goal"])$("#"+id).addEventListener("input",()=>{page=0;$("#copy-status").textContent="";render()});
$("#next").onclick=()=>{page++;$("#copy-status").textContent="";render()};
$("#previous").onclick=()=>{page--;$("#copy-status").textContent="";render()};
$("#copy").onclick=async()=>{const box=$("#snapshot");try{await navigator.clipboard.writeText(box.value);$("#copy-status").textContent="Copied part "+(page+1)+". Paste it into a chat running Buildcraft."}catch{box.focus();box.select();$("#copy-status").textContent="Text selected. Use your phone’s Copy command."}};
call("/api/status").then(r=>{setup(r);const state=new URLSearchParams(location.search).get("bungie");if(state){history.replaceState(null,"","/");$("#sync-status").textContent=({connected:r.signed?"Signed in. Tap Download ranking snapshot.":"The sign-in finished but this browser did not return the session cookie.",state_missing:"The sign-in cookie was missing or expired. Start a new connection in this Safari tab.",state_changed:"A newer sign-in replaced this one. Connect once and finish in the same tab.",authorization:"Bungie returned without granting authorization.",invalid_client:"Bungie rejected the application credentials. Verify the Client ID and Client Secret belong to the same confidential app.",invalid_grant:"Bungie rejected the authorization code. Start a fresh connection once.",token_network:"The Buildcraft server could not reach the Bungie token endpoint.",token_redirect:"The Bungie token endpoint returned an unexpected redirect.",token_format:"The Bungie token endpoint returned an unreadable response.",token_rejected:"Bungie declined the token exchange.",failed:"Buildcraft could not complete the token exchange. Check the connection and retry."})[state]||"Unknown sign-in result."}}).catch(()=>$("#connection").textContent="Could not check connection. You can still try sample gear.");
`;
const CRUCIBLE_WRITE=env=>env.BUNGIE_CRUCIBLE_WRITES==="true";
const LIFE=6*3600e3;
const checkedToken=async(v,env,user,kind)=>typeof v==="string"&&v.length<24000?unseal(v,env,user,kind):null;
async function accountFor(env,s){
 const m=await api("/User/GetMembershipsForCurrentUser/",env,s.token), as=m.destinyMemberships||[];
 const a=as.find(x=>x.membershipId===m.primaryMembershipId)||as.find(x=>x.crossSaveOverride>0&&x.membershipType===x.crossSaveOverride)||(as.length===1?as[0]:null);
 if(!a||!validId(a.membershipId)||!Number.isInteger(a.membershipType)||a.membershipType<1||a.membershipType>254)throw Error("Bungie did not return one unambiguous playable account.");
 return {id:a.membershipId,type:a.membershipType};
}

// The download uses the same OAuth session as the inventory view. Preserve
// Bungie's per-instance components so socket offsets survive the handoff.
async function inventorySnapshot(env, s) {
 const account=await accountFor(env,s);
 const manifest=await api("/Destiny2/Manifest/",env);
 const itemPath=manifest?.jsonWorldComponentContentPaths?.en?.DestinyInventoryItemDefinition;
 if(typeof manifest?.version!=="string"||!/^\/common\/destiny2_content\/json\/en\/[a-zA-Z0-9_.-]+\.json$/.test(itemPath))
  throw Error("Bungie did not return an English item Manifest path.");
 const profile=await profileFor(account,env,s,"102,200,201,205,300,304,305,310");
 const characters=profile?.characters?.data;
 const inventories=profile?.characterInventories?.data;
 const equipment=profile?.characterEquipment?.data;
 const vault=profile?.profileInventory?.data?.items;
 const ids=Object.keys(characters||{});
 if(!Array.isArray(vault)||!ids.length||
    [inventories,equipment].some(group=>Object.keys(group||{}).length!==ids.length||
      ids.some(id=>!Array.isArray(group?.[id]?.items))))
  throw Error("Bungie did not return complete vault, character and equipped inventory.");
 const copyItem=({itemHash,itemInstanceId,bucketHash,location,state,transferStatus})=>({itemHash,itemInstanceId,bucketHash,location,state,transferStatus});
 return {format:"buildcraft-bungie-v1", capturedAt:new Date().toISOString(),
  manifest:{version:manifest.version,itemPath},
  vault:vault.map(copyItem),
  characters:ids.map(id=>({classType:characters[id].classType,inventory:inventories[id].items.map(copyItem),
   equipment:equipment[id].items.map(copyItem)})),
  components:Object.fromEntries(["instances","stats","sockets","reusablePlugs"].map(name=>[name,profile.itemComponents?.[name]?.data??null]))};
}
const accountKey=a=>a.type+":"+a.id;
async function playerScope(env,user,a){
 const h=await crypto.subtle.importKey("raw",text.encode(env.BUILDCRAFT_SESSION_KEY),{name:"HMAC",hash:"SHA-256"},false,["sign"]);
 return enc(new Uint8Array(await crypto.subtle.sign("HMAC",h,text.encode("round-browser-v2:"+user+":"+accountKey(a)))));
}
const previewURL=p=>"https://app.destinyitemmanager.com/loadouts?"+new URLSearchParams({loadout:JSON.stringify(p)});

const profileFor=(a,env,s,components="102,200,201,205")=>api("/Destiny2/"+a.type+"/Profile/"+a.id+"/?components="+components,env,s.token);
async function transfer(a,env,s,item,characterId,toVault){
 const r=await fetch(BUNGIE+"/Platform/Destiny2/Actions/Items/TransferItem/",{
  method:"POST",headers:{"X-API-Key":env.BUNGIE_API_KEY,Authorization:"Bearer "+s.token,"Content-Type":"application/json"},
  body:JSON.stringify({itemId:item.id,itemReferenceHash:item.hash,stackSize:1,transferToVault:toVault,characterId,membershipType:a.type}),
  redirect:"error",signal:AbortSignal.timeout(9000)});
 const d=await r.json();
 if(!r.ok||d.ErrorCode!==1)throw Error("Bungie did not confirm the transfer.");
}
const locations=(l,v)=>l.from===VAULT?"Vault":(classNames[v.chars[l.from]?.classType]||"original character");
const moveKey=a=>JSON.stringify(a.map(x=>[x.id,x.hash,x.from,!!x.via]).sort((a,b)=>a[0].localeCompare(b[0])));
async function gearLabels(rows,env){
 const ids=[...new Set(rows.map(x=>x.hash))].slice(0,24);
 const found=await Promise.allSettled(ids.map(async h=>[h,(await api("/Destiny2/Manifest/DestinyInventoryItemDefinition/"+h+"/",env)).displayProperties?.name]));
 return Object.fromEntries(found.filter(x=>x.status==="fulfilled").map(x=>x.value));
}
async function rounds(req,env,user,s,path,reportBuilds){
 const method=req.method;
 if(method==="GET"&&path==="/api/crucible/sample")return reply(rollDemo());
 if(method==="GET"&&path==="/api/crucible/status"){
  const a=s&&user?await accountFor(env,s):null;
  return reply({ready:ready(env)&&!!user,signed:!!a,canReturn:!!a&&CRUCIBLE_WRITE(env),scope:a?await playerScope(env,user,a):null});
 }
 if(!s||!user)return reply({error:"Connect Bungie before starting a tracked round."},"application/json",401);
 if(method!=="GET"&&(method!=="POST"||req.headers.get("origin")!==siteOrigin(env)||!req.headers.get("Content-Type")?.startsWith("application/json")))return reply({error:"Invalid round request."},"application/json",403);
 const known=["/api/crucible/characters","/api/crucible/prepare","/api/crucible/prepare-reset","/api/crucible/resume","/api/crucible/review","/api/crucible/finish"];
 if(!known.includes(path)||((path.endsWith("/characters"))!==(method==="GET")))return reply({error:"Not found."},"application/json",404);
 const raw=method==="POST"?await req.text():"";
 if(raw.length>70000)return reply({error:"Round request is too large."},"application/json",413);
 let input;
 try{input=raw?JSON.parse(raw):{};if(!input||typeof input!=="object"||Array.isArray(input))throw Error()}catch{return reply({error:"Invalid round data."},"application/json",400)}
 const a=await accountFor(env,s), k=accountKey(a), view=readProfile(await profileFor(a,env,s));
 if(path.endsWith("/characters"))return reply({characters:Object.entries(view.chars).filter(([id,c])=>validId(id)&&[0,1,2].includes(c.classType)).map(([id,c])=>({id,classType:c.classType}))});
 if(path.endsWith("/prepare")){
  const source=reportBuilds
     ? (Number.isSafeInteger(input.card)&&reportBuilds.get(input.card))
     : input.b;
  if(reportBuilds&&!source?.payload)throw Error("That complete build is not in this report.");
  const b=roundBuild(source,{preserveSockets:!!reportBuilds});
  const prior=input.journal?await checkedToken(input.journal,env,user,"round-journal"):null;
  if(input.journal&&(!prior||prior.account!==k||prior.target!==input.target))throw Error("The previous round receipt expired or belongs to another character. No gear was moved.");
  const plan=stage(view,input.target,b,prior?.loans||[]);
  const pending=await seal({account:k,plan,exp:Date.now()+LIFE},env,user,"pending-round");
  return reply({pending,url:previewURL(b.payload),label:b.label});
 }
 if(path.endsWith("/prepare-reset")){
  const prior=await checkedToken(input.journal,env,user,"round-journal");
  if(!prior||prior.account!==k||!view.chars[prior.target])throw Error("The previous round receipt expired or belongs to another account. No gear was moved.");
  const plan={reset:true,target:prior.target,loans:[],returns:prior.loans};
  checkNext(view,plan);
  const pending=await seal({account:k,plan,exp:Date.now()+LIFE},env,user,"pending-round");
  return reply({pending,label:"Return round gear",reset:true});
 }
 const p=await checkedToken(input.pending,env,user,"pending-round");
 if(!p||p.account!==k)throw Error("This round receipt expired or belongs to another account. No gear was moved.");
 if(path.endsWith("/resume")){
  if(p.plan.reset)return reply({label:"Return round gear",reset:true});
  if(view.chars[p.plan.target]?.classType!==p.plan.build.payload.classType)throw Error("The character for this receipt is no longer available.");
  return reply({url:previewURL(p.plan.build.payload),label:p.plan.build.label});
 }

 const resume=input.resume?await checkedToken(input.resume,env,user,"return-resume"):null;
 if(input.resume&&(!resume||resume.account!==k||resume.pending!==input.pending))throw Error("This interrupted return needs manual review. No additional gear moved.");
 const opts={resumeIds:resume?.ids||[]}, plan=p.plan;
 checkNext(view,plan);
 const {pending,skipped,done}=planReturns(view,plan,opts);
 if(path.endsWith("/review")){
  const names=await gearLabels([...pending,...skipped],env);
  const name=x=>names[x.hash]||"Gear with definition "+x.hash;
  const readLines=[...pending.map(x=>name(x)+" → "+locations(x,view)),...skipped.map(x=>name(x)+" · left alone: "+x.reason)];
  const canReturn=CRUCIBLE_WRITE(env)||pending.length===0;
  const review=canReturn?await seal({account:k,pending:input.pending,moves:moveKey(pending),exp:Date.now()+300000},env,user,"round-review"):null;
  return reply({review,canReturn,hasMoves:!!pending.length,lines:readLines});
 }
 if(input.confirmed!==true)return reply({error:"Confirm the reviewed transfers first."},"application/json",403);
 const reviewed=await checkedToken(input.review,env,user,"round-review");
 if(!reviewed||reviewed.account!==k||reviewed.pending!==input.pending||reviewed.moves!==moveKey(pending))throw Error("The return list changed or expired. Review it again; no gear was moved.");
 if(pending.length&&!CRUCIBLE_WRITE(env))return reply({error:"Automatic gear returns are off in Buildcraft."},"application/json",403);
 const out=await executeReturns(view,plan,async (item,id,toVault)=>{
   const latest=readProfile(await profileFor(a,env,s));
   checkNext(latest,plan);
   const row=latest.items.get(item.id), expected=toVault?plan.target:VAULT;
   if(!row||row.owner!==expected||row.equipped||row.transfer!==0||row.hash!==item.hash||row.state!==item.state)
     throw Error("Current gear changed before the transfer.");
   await transfer(a,env,s,item,id,toVault);
 },opts);
 const nextResume=[...new Set([...opts.resumeIds,...(out.midVault?[out.midVault]:[])])];
 let latest=null;
 try{latest=out.done.length?readProfile(await profileFor(a,env,s)):view}catch{}
 const actualDone=latest?out.done.filter(x=>latest.items.get(x.id)?.owner===x.from):[];
 const names=await gearLabels([...actualDone,...out.skipped],env);
 const name=x=>names[x.hash]||"Gear with definition "+x.hash;
 const lines=[...actualDone.map(x=>name(x)+" · verified at "+locations(x,view)),...out.skipped.map(x=>name(x)+" · left alone: "+x.reason)];
 if(out.error||actualDone.length!==out.done.length){
  const retry=nextResume.length?await seal({ids:nextResume,account:k,pending:input.pending,exp:Date.now()+LIFE},env,user,"return-resume"):null;
  return reply({complete:false,resume:retry,lines,message:out.error||"Bungie has not confirmed every location yet. Review again before retrying."});
 }
 const journal=plan.reset?null:await seal({account:k,target:plan.target,loans:plan.loans,exp:Date.now()+LIFE},env,user,"round-journal");
 return reply({complete:true,journal,lines,message:plan.reset?(actualDone.length?actualDone.length+" borrowed pieces verified back.":"No borrowed gear needed to move."):(actualDone.length?actualDone.length+" previous pieces verified back. This round’s shared gear stayed put.":"Round tracked. No previous gear needed to move.")});
}

const classNames=["Titan","Hunter","Warlock"], ammoNames=["","Primary","Special","Heavy"];
export {normalize};
export default {async fetch(req,env,reportBuilds){
 const url=new URL(req.url), path=url.pathname, method=req.method;
 const redirect=siteOrigin(env)?siteOrigin(env)+"/bungie/return":null;
 if(method==="GET"&&path==="/")return reply(html,"text/html");
 if(method==="GET"&&path==="/style.css")return reply(style,"text/css");
 if(method==="GET"&&path==="/client.js")return reply(js,"text/javascript");
 if(method==="GET"&&path==="/crucible.js")return reply(roundJS,"text/javascript");
 if(method==="GET"&&path==="/api/sample")return reply({items:sample,defs:demoDefs});
 const user=req.headers.get("oai-authenticated-user-id");
 const configured=ready(env);
 const session=async()=>configured&&user?unseal(read(req,SESSION),env,user,SESSION):null;
 if(path.startsWith("/api/crucible/")){
  try{return await rounds(req,env,user,await session(),path,reportBuilds)}
  catch(e){return reply({error:e.message||"Buildcraft stopped the round. No further gear was moved."},"application/json",409)}
 }
 if(method==="GET"&&path==="/api/status")return reply({ready:configured&&Boolean(user),signed:Boolean(await session())});
 if(!user)return reply({error:"Sign into the private Site first."},"application/json",401);
 if(method==="POST"&&path==="/api/disconnect"){
   if(req.headers.get("origin")!==siteOrigin(env))return reply({error:"Invalid request."},"application/json",403);
   return reply({ok:true},"application/json",200,{"Set-Cookie":cookie(SESSION,"",0)});
 }
 if(!configured)return reply({error:"Live Bungie setup is pending."},"application/json",503);
 try{
  if(method==="GET"&&path==="/bungie/connect"){
   const state=random(), next=new URL(BUNGIE+"/en/oauth/authorize");
   next.search=new URLSearchParams({client_id:env.BUNGIE_CLIENT_ID,redirect_uri:redirect,response_type:"code",state});
   return go(next.toString(),[["Set-Cookie",cookie(STATE,await seal({state,exp:Date.now()+600000},env,user,STATE),600)]]);
  }
  if(method==="GET"&&path==="/bungie/return"){
   const state=await unseal(read(req,STATE),env,user,STATE), code=url.searchParams.get("code");
   const clear=[["Set-Cookie",cookie(STATE,"",0)]];
   if(!code||url.searchParams.has("error"))return go("/?bungie=authorization",clear);
   if(!state)return go("/?bungie=state_missing",clear);
   if(state.state!==url.searchParams.get("state"))return go("/?bungie=state_changed",clear);
   let tr;
   try{tr=await bungieFetch(BUNGIE+"/platform/app/oauth/token/",{method:"POST",headers:{"Content-Type":"application/x-www-form-urlencoded","X-API-Key":env.BUNGIE_API_KEY,Authorization:"Basic "+btoa(env.BUNGIE_CLIENT_ID+":"+env.BUNGIE_CLIENT_SECRET)},body:new URLSearchParams({grant_type:"authorization_code",code,redirect_uri:redirect})});
   }catch{return go("/?bungie=token_network",clear)}
   if(tr.status>=300&&tr.status<400)return go("/?bungie=token_redirect",clear);
   let d;
   try{d=await tr.json()}catch{return go("/?bungie=token_format",clear)}
   if(!d||typeof d!=="object")return go("/?bungie=token_format",clear);
   if(!tr.ok||!d.access_token||!d.expires_in){
    const reason=["invalid_client","invalid_grant"].includes(d.error)?d.error:"token_rejected";
    return go("/?bungie="+reason,clear);
   }
   const seconds=Math.min(3500,Number(d.expires_in));
   return go("/?bungie=connected",[...clear,["Set-Cookie",cookie(SESSION,await seal({token:d.access_token,exp:Date.now()+seconds*1000},env,user,SESSION),seconds)]]);
  }
  if(method==="GET"&&path==="/api/inventory-snapshot"){
   const s=await session();
   if(!s)return reply({error:"Reconnect Bungie to download your inventory."},"application/json",401);
   return reply(await inventorySnapshot(env,s),"application/json",200,
    {"Content-Disposition":'attachment; filename="Buildcraft-Bungie-Inventory.json"'});
  }
  if(method==="GET"&&(path==="/api/gear"||path==="/api/defs")){
   const s=await session();
   if(!s)return reply({error:"Reconnect Bungie to read your vault."},"application/json",401);
   if(path==="/api/gear"){
    const m=await api("/User/GetMembershipsForCurrentUser/",env,s.token);
    const accounts=m.destinyMemberships||[];
    const account=accounts.find(a=>a.membershipId===m.primaryMembershipId)||accounts.find(a=>a.crossSaveOverride>0&&a.membershipType===a.crossSaveOverride)||(accounts.length===1?accounts[0]:null);
    if(!account)return reply({error:accounts.length?"Multiple separate Destiny accounts were found; automatic account selection is not available.":"No Destiny account is linked to this Bungie sign-in."},"application/json",409);
    if(!/^\d+$/.test(account.membershipId)||!Number.isInteger(account.membershipType))throw Error("Bungie did not return a supported Destiny account.");
    const p=await api("/Destiny2/"+account.membershipType+"/Profile/"+account.membershipId+"/?components=102,200,201,205,300,304,305,310",env,s.token);
    if(!p.profileInventory?.data||!p.characterInventories?.data)throw Error("Bungie did not grant vault and character inventory access. Check the app's read permission.");
    return reply({items:normalize(p)});
   }
   const hashes=[...new Set((url.searchParams.get("h")||"").split(","))];
   if(hashes.length>12||hashes.some(h=>!/^\d{1,10}$/.test(h)))return reply({error:"Invalid definition request."},"application/json",400);
   const definitions=await Promise.allSettled(hashes.map(async h=>{
    const d=await api("/Destiny2/Manifest/DestinyInventoryItemDefinition/"+h+"/",env);
    return [h,{n:d.displayProperties?.name||"",kind:d.itemTypeDisplayName||"",rarity:d.inventory?.tierTypeName||"",ammo:ammoNames[d.equippingBlock?.ammoType]||"",className:classNames[d.classType]||""}];
   }));
   return reply(Object.fromEntries(definitions.filter(x=>x.status==="fulfilled").map(x=>x.value)));
  }
  return reply({error:"Not found."},"application/json",404);
 }catch(e){
  if(path==="/bungie/return")return go("/?bungie=failed",[["Set-Cookie",cookie(STATE,"",0)]]);
  const known=["Bungie","No Destiny","Multiple","Reconnect"];
  return reply({error:known.some(p=>e.message?.startsWith(p))?e.message:"Could not read Bungie data. Try again in a moment."},"application/json",e.status===401?401:502);
 }
}};
