import assert from "node:assert/strict";
import {Script} from "node:vm";
import worker from "../worker/index.js";
import {roundBuild,stage,readProfile,checkNext,planReturns,executeReturns,VAULT} from "../worker/rounds.js";
import {roundJS} from "../worker/rounds-ui.js";
new Script(roundJS);
const B=[1498876634,2465295065,953998645,3448274439,3551918588,14239492,20886954,1585787867], H="10001", O="10002";
const make=(ids,name="Sample")=>roundBuild({label:name,payload:{id:"x",name,classType:1,clearSpace:false,unequipped:[],equipped:[...ids.map((id,i)=>({id,hash:Number(id)})),{hash:2453351420,socketOverrides:{1:7}}],parameters:{mods:[42]}}});
const A=Array.from({length:8},(_,i)=>String(61000+i)), M=Array.from({length:8},(_,i)=>i===0?A[0]:String(62000+i));
const mk=(id,slot,owner,equipped=false)=>({id,hash:Number(id),owner,equipped,bucket:B[slot],state:0,transfer:0});
const orig=[...A.map((id,i)=>mk(id,i,[VAULT,O,H,VAULT][i]||H)),...M.slice(1).map((id,i)=>mk(id,i+1,i===1?VAULT:H))];
const makeView=rows=>({items:new Map(rows.map(x=>[x.id,x])),chars:{[H]:{classType:1},[O]:{classType:0}},supers:new Map([[H,2453351420]])});
const equip=(list,ids)=>list.map(x=>({...x,owner:ids.includes(x.id)?H:x.owner,equipped:ids.includes(x.id)}));
const withSocket=make(A);
withSocket.payload.equipped[0].socketOverrides={2:123};
assert.equal(roundBuild(withSocket).payload.equipped[0].socketOverrides,undefined);
assert.deepEqual(roundBuild(withSocket,{preserveSockets:true}).payload.equipped[0].socketOverrides,{2:123});
const first=stage(makeView(orig),H,make(A));
assert.deepEqual(first.loans.map(x=>x.id),[A[0],A[1],A[3]]);
assert.throws(()=>stage(makeView(orig.map(x=>x.id===A[1]?{...x,equipped:true}:x)),H,make(A)),/equipped on another/);
const baseArtifactRoll=make(M);
const artifact={hash:3821685388,socketOverrides:{0:3585856470,2:2596646301,5:1319563991}};
const artifactRoll={...baseArtifactRoll,preview:{...baseArtifactRoll.payload,equipped:[...baseArtifactRoll.payload.equipped,artifact]}};
const artifactBuild=roundBuild(artifactRoll);
assert.deepEqual(artifactBuild.payload.equipped[9],artifact);
const invalid=structuredClone(artifactRoll);invalid.preview.equipped[9].socketOverrides[7]=3967741860;
assert.throws(()=>roundBuild(invalid),/Artifact perk sockets/);
const next=stage(makeView(equip(orig,A)),H,artifactBuild,first.loans);
assert.deepEqual(next.returns.map(x=>x.id),[A[1],A[3]]);
const switched=makeView(equip(equip(orig,A),M));
checkNext(switched,next);
assert.throws(()=>checkNext(makeView(equip(orig,A)),next),/not fully equipped/);
assert.equal(planReturns(switched,next).pending.length,2);
const calls=[];const ok=await executeReturns(switched,next,async(...args)=>calls.push([args[0].id,...args.slice(1)]));
assert.deepEqual(calls,[[A[1],H,true],[A[1],O,false],[A[3],H,true]]);
assert.equal(ok.done.length,2);
const stopped=[];
const fail=await executeReturns(switched,next,async(x,w,to)=>{stopped.push(x.id);if(!to)throw Error("slot full")});
assert.equal(fail.midVault,A[1]);
assert.deepEqual(stopped,[A[1],A[1]]);
const half=makeView(equip(equip(orig,A),M).map(x=>x.id===A[1]?{...x,owner:VAULT}:x));
assert.equal(planReturns(half,next).skipped.length,1);
assert.equal(planReturns(half,next,{resumeIds:[A[1]]}).pending.find(x=>x.id===A[1]).via,true);
assert.equal(planReturns(makeView(equip(equip(orig,A),M).map(x=>x.id===A[3]?{...x,state:1}:x)),next).skipped.length,1);

const origin="https://example-vault-scout.chatgpt.site";
const request=(path,init={})=>new Request(origin+path,init);
const headers={"oai-authenticated-user-id":"test",origin,"Content-Type":"application/json"};
const env={BUILDCRAFT_ORIGIN:origin,BUNGIE_CLIENT_ID:"123",BUNGIE_CLIENT_SECRET:"test",BUNGIE_API_KEY:"test",BUILDCRAFT_SESSION_KEY:"0".repeat(64)};
let box=await worker.fetch(request("/api/crucible/sample"),{});
assert.match((await box.json()).noMoves,/No account/);
box=await worker.fetch(request("/api/crucible/finish",{method:"POST"}),{});assert.equal(box.status,401);
function profile(rows){
 const col=(who,equip)=>({items:rows.filter(r=>r.owner===who&&r.equipped===equip).map(r=>({itemInstanceId:r.id,itemHash:r.hash,bucketHash:who===VAULT?138197802:r.bucket,
  state:r.state,transferStatus:0})).concat(who===H&&equip?[{itemHash:2453351420,bucketHash:3284755031}]:[])});
 return {characters:{data:{[H]:{classType:1},[O]:{classType:0}}},
  profileInventory:{data:col(VAULT,false)},characterEquipment:{data:{[H]:col(H,true),[O]:col(O,true)}},
  characterInventories:{data:{[H]:col(H,false),[O]:col(O,false)}}};
}
const fetchSaved=global.fetch;let current=orig, writes=[];
try{
 global.fetch=async (url,opts)=>{
  if(url.includes("oauth/token"))return Response.json({access_token:"fake-"+opts.body.get("code"),expires_in:3500});
  const value=()=>{
   if(url.includes("/User/"))return {destinyMemberships:[{membershipId:opts.headers.Authorization==="Bearer fake-alt-account"?"54321":"12345",membershipType:3}]};
   if(url.includes("/Manifest/"))return {displayProperties:{name:"Fixture gear"}};
   if(url.includes("/TransferItem/")){
    const d=JSON.parse(opts.body);writes.push(d);
    current=current.map(r=>r.id===d.itemId?{...r,owner:d.transferToVault?VAULT:d.characterId}:r);return {};
   }
   if(url.includes("/Profile/"))return profile(current);
   throw Error(url);
  };
  return Response.json({ErrorCode:1,Response:value()});
 };
 let res=await worker.fetch(request("/bungie/connect",{headers}),env);
 const state=new URL(res.headers.get("Location")).searchParams.get("state");
 const stateCookie=res.headers.getSetCookie()[0].split(";")[0];
 res=await worker.fetch(request("/bungie/return?state="+state+"&code=test",{headers:{...headers,cookie:stateCookie}}),env);
 const cookie=res.headers.getSetCookie().find(x=>x.startsWith("__Host-vault_session")).split(";")[0];
 async function send(path,json,e=env,o=origin){
   const r=await worker.fetch(request("/api/crucible/"+path,{method:"POST",headers:{...headers,cookie,origin:o},body:JSON.stringify(json)}),e);
   return {status:r.status,...await r.json()};
 }
 const firstPlan=await send("prepare",{target:H,b:make(A)});assert.equal(firstPlan.status,200);
 assert.equal(new URL(firstPlan.url).origin,"https://app.destinyitemmanager.com");
 const stateFor=async(user,code)=>{
   const h={...headers,"oai-authenticated-user-id":user};
   const ask=await worker.fetch(request("/bungie/connect",{headers:h}),env);
   const token=new URL(ask.headers.get("Location")).searchParams.get("state");
   const baked=ask.headers.getSetCookie()[0].split(";")[0];
   const result=await worker.fetch(request("/bungie/return?state="+token+"&code="+code,{headers:{...h,cookie:baked}}),env);
   return {...h,cookie:result.headers.getSetCookie().find(x=>x.startsWith("__Host-vault_session")).split(";")[0]};
 };
 const firstScope=await (await worker.fetch(request("/api/crucible/status",{headers:{...headers,cookie}}),env)).json();
 assert.match(firstScope.scope,/^[A-Za-z0-9_-]{43}$/);
 for(const [owner,code] of [["other-tester","test"],["test","alt-account"]]){
   const h=await stateFor(owner,code);
   const other=await (await worker.fetch(request("/api/crucible/status",{headers:h}),env)).json();
   assert.ok(other.signed);assert.notEqual(firstScope.scope,other.scope);
   const prior=await worker.fetch(request("/api/crucible/resume",{method:"POST",headers:h,body:JSON.stringify({pending:firstPlan.pending})}),env);
   assert.equal(prior.status,409);assert.equal((await prior.json()).url,undefined);
 }
 const resumed=await send("resume",{pending:firstPlan.pending});
 assert.equal(resumed.url,firstPlan.url);

 assert.equal((await send("review",{pending:firstPlan.pending})).status,409);
 current=equip(current,A);
 const review=await send("review",{pending:firstPlan.pending}); assert.equal(review.hasMoves,false);assert.ok(review.review);
 const done=await send("finish",{pending:firstPlan.pending,review:review.review,confirmed:true});
 assert.ok(done.complete&&done.journal);assert.equal(writes.length,0);
 const nextPlan=await send("prepare",{target:H,b:make(M),journal:done.journal});
 assert.equal(nextPlan.status,200);
 current=equip(current,M);
 const off=await send("review",{pending:nextPlan.pending});assert.equal(off.canReturn,false);assert.ok(off.hasMoves);
 assert.equal(writes.length,0);
 const on={...env,BUNGIE_CRUCIBLE_WRITES:"true"};
 const queued=await send("review",{pending:nextPlan.pending},on);assert.equal(queued.lines.length,2);
 assert.equal((await send("finish",{pending:nextPlan.pending,review:queued.review,confirmed:true},on,"https://other.invalid")).status,403);
 assert.equal((await send("finish",{pending:nextPlan.pending,review:queued.review},on)).status,403);
 assert.equal(writes.length,0);
 const finished=await send("finish",{pending:nextPlan.pending,review:queued.review,confirmed:true},on);
 assert.ok(finished.complete,JSON.stringify(finished));assert.deepEqual(writes.map(x=>[x.itemId,x.characterId,x.transferToVault]),calls);
 // Ending a session must not touch equipment already on the target, move
 // anything still equipped, or let an unconfirmed/reset-without-writes request pass.
 assert.ok(finished.journal);
 assert.equal((await send("prepare-reset",{journal:finished.journal},on)).status,409);
 assert.equal(writes.length,3);
 current=current.map(row=>({...row,equipped:false}));
 const reset=await send("prepare-reset",{journal:finished.journal},on);
 assert.equal(reset.status,200);assert.equal(reset.reset,true);assert.equal(reset.url,undefined);
 assert.equal((await send("resume",{pending:reset.pending},on)).reset,true);
 const locked=await send("review",{pending:reset.pending});
 assert.ok(locked.hasMoves);assert.equal(locked.canReturn,false);
 const resetReview=await send("review",{pending:reset.pending},on);
 assert.ok(resetReview.hasMoves);assert.ok(resetReview.review);
 assert.equal((await send("finish",{pending:reset.pending,review:resetReview.review},on)).status,403);
 assert.equal(writes.length,3);
 const resetDone=await send("finish",{pending:reset.pending,review:resetReview.review,confirmed:true},on);
 assert.ok(resetDone.complete,JSON.stringify(resetDone));assert.equal(resetDone.journal,null);
 assert.deepEqual(writes.slice(3).map(x=>[x.itemId,x.characterId,x.transferToVault]),[[A[0],H,true],[M[2],H,true]]);

}finally{global.fetch=fetchSaved}
console.log("Mock two-round DIM handoff, exact carried copies, permission gate, and partial return recovery verified.");
