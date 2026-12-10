import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {createBungieEquip,createBungieEquipHandler,equipReviewStore,EQUIP_REVIEW_SCHEMA} from '../worker/bungie-equip.js';
import {SLOTS} from '../worker/equip-preview.js';

const target='9007199254741001', account={type:3,id:'9007199254742001'};
const selected=Object.keys(SLOTS).map((slot,i)=>({slot,hash:10+i,id:String(9007199254743001n+BigInt(i))}));
const row=({id,hash,slot})=>({itemInstanceId:id,itemHash:hash,bucketHash:SLOTS[slot],location:1,transferStatus:0});
const desired=selected.map(row);
const held=selected.map((x,i)=>i<5?row(x):row({...x,id:String(9007199254744001n+BigInt(i))}));
const fixture=()=>({profile:{data:{userInfo:{membershipId:account.id,membershipType:account.type}}},
 characters:{data:{[target]:{classType:1}}},profileInventory:{data:{items:[]}},
 characterEquipment:{data:{[target]:{items:structuredClone(held)}}},
 characterInventories:{data:{[target]:{items:structuredClone(desired.slice(5))}}},
 itemComponents:{instances:{data:Object.fromEntries(selected.map(x=>[x.id,{canEquip:true}]))}},
});
const recipe={target,playerClass:1,selected,defs:new Map(selected.map((x,i)=>[x.hash,{
 name:'Fixture '+x.slot,bucket:SLOTS[x.slot],kind:i<3?'weapon':'armor',classType:1,exotic:false,nonTransferable:false,
}]))};
const base=1_800_000_000_000;
const session={account,ownerVerified:true,token:'fixture-oauth',binding:'owner-and-session'.padEnd(40,'x'),expires:base+600_000};

function setup(mode){
 const db=new DatabaseSync(':memory:');db.exec(EQUIP_REVIEW_SCHEMA);
 const adapter={prepare:sql=>({bind:(...args)=>({
  first:async()=>db.prepare(sql).get(...args),
  run:async()=>db.prepare(sql).run(...args),
 })})};
 const store=equipReviewStore(adapter);
 let now=base,p=fixture(),reads=0,posts=0;
 const options={enabled:true,apiKey:'fixture-key',store,clock:()=>now,request:async(url,opt)=>{
  assert.equal(opt.redirect,'error');
  assert.equal(opt.cache,'no-store');
  assert.equal(opt.headers.Authorization,'Bearer fixture-oauth');
  if(opt.method==='GET'){
   assert.equal(url,'https://www.bungie.net/Platform/Destiny2/3/Profile/'+account.id+'/?components=100,102,200,201,205,300');
   ++reads;
   if(posts&&mode==='readback-down')return new Response(null,{status:503});
   return Response.json({ErrorCode:1,Response:p});
  }
  ++posts;
  assert.equal(opt.method,'POST');
  assert.equal(url,'https://www.bungie.net/Platform/Destiny2/Actions/Items/EquipItems/');
  assert.deepEqual(JSON.parse(opt.body),{itemIds:selected.slice(5).map(x=>x.id),characterId:target,membershipType:3});
  if(mode==='denied')return new Response(null,{status:403});
  const equipped=desired.slice(0,mode==='partial'?7:8).concat(mode==='partial'?held.slice(7):[]);
  p.characterEquipment.data[target].items=equipped;
  if(mode==='lost-ack')throw Error('Fixture connection lost');
  return Response.json({ErrorCode:1,Response:{equipResults:[]}});
 }};
 return {db,options,service:createBungieEquip(options),profile:p,stats:()=>({reads,posts}),tick:ms=>{now+=ms;}};
}
const none={reads:0,posts:0};
for(const patch of [{enabled:false},{apiKey:''}]){
 const h=setup();
 assert.equal((await createBungieEquip({...h.options,...patch}).review({session,recipe})).status,'blocked');
 assert.deepEqual(h.stats(),none);
}
for(const sessionPatch of [{ownerVerified:false},{expires:base},{token:''}]){
 const h=setup();
 assert.equal((await h.service.review({session:{...session,...sessionPatch},recipe})).status,'blocked');
 assert.deepEqual(h.stats(),none);
}
for(const [fixtureMode,status] of [[null,'verified'],['partial','partially_verified'],['denied','not_verified'],
 ['lost-ack','verified'],['readback-down','unverified']]){
 const h=setup(fixtureMode), review=await h.service.review({session,recipe});
 assert.equal(review.status,'ready');
 assert.equal(review.slots.length,8);
 assert.ok(!JSON.stringify(review).includes(selected[0].id));
 const cmd={session,reviewId:review.reviewId,confirmed:true};
 assert.equal((await h.service.apply({...cmd,confirmed:'yes'})).status,'blocked');
 assert.equal((await h.service.apply({...cmd,session:{...session,binding:'other'.padEnd(40,'y')}})).status,'blocked');
 assert.deepEqual(h.stats(),{reads:1,posts:0});
 const second=createBungieEquip(h.options);
 const results=await Promise.all([h.service.apply(cmd),second.apply(cmd)]);
 const result=results.find(x=>x.status===status);
 assert.ok(result);
 assert.equal(results.filter(x=>x.status==='blocked').length,1);
 assert.deepEqual(h.stats(),{reads:3,posts:1});
 assert.ok(!JSON.stringify(result).includes(target));
 if(fixtureMode==='lost-ack')assert.equal(result.acknowledged,false);
 if(fixtureMode==='partial')assert.equal(result.slots.filter(x=>x.verified).length,7);
 assert.equal(h.db.prepare('SELECT payload FROM equip_reviews').get().payload,null);
}
for(const change of [
 h=>{h.profile.characterEquipment.data[target].items[7].itemInstanceId='123456';},
 h=>{h.profile.itemComponents.instances.data[selected[7].id].canEquip=false;},
 h=>{h.profile.profile.data.userInfo.membershipId='9999';},
 h=>{h.profile.characterInventories.data[target].items.pop();},
 h=>h.tick(91_000),
]){
 const h=setup();const review=await h.service.review({session,recipe});
 change(h);
 const result=await h.service.apply({session,reviewId:review.reviewId,confirmed:true});
 assert.equal(result.status,'blocked');
 assert.equal(h.stats().posts,0);
}
const vaulted=setup();
const moved=vaulted.profile.characterInventories.data[target].items.pop();
vaulted.profile.profileInventory.data.items.push({...moved,location:2,bucketHash:138197802});
assert.equal((await vaulted.service.review({session,recipe})).status,'blocked');
assert.equal(vaulted.stats().posts,0);
const latest=setup();
const first=await latest.service.review({session,recipe});
const next=await latest.service.review({session,recipe});
assert.notEqual(next.reviewId,first.reviewId);
assert.equal((await latest.service.apply({session,reviewId:first.reviewId,confirmed:true})).status,'blocked');
assert.equal(latest.stats().posts,0);
console.log('Bungie equip contract: fail closed, one-use confirmation, exact copies, partial readback, no retries or transfers.');

const http=setup();
const origin='https://fixture.chatgpt.site', ref='fake-recipe-ref-0123456789';
const handler=createBungieEquipHandler({origin,service:http.service,
 authenticate:async req=>req.headers.get('Cookie')==='fixture=owner'?session:null,
 resolveRecipe:async(value,actor)=>value===ref&&actor===session?recipe:null,
});
const call=(path,data,{o=origin,cookie='fixture=owner',method='POST'}={})=>handler(new Request(origin+path,{
 method,headers:{Origin:o,Cookie:cookie,'Content-Type':'application/json'},
 ...(method==='POST'?{body:JSON.stringify(data)}:{}),
}));
assert.equal((await call('/api/equip/review',{recipeRef:ref},{o:'null'})).status,403);
assert.equal((await call('/api/equip/review',{recipeRef:ref},{cookie:'other'})).status,401);
assert.equal((await call('/api/equip/review',{recipeRef:ref},{method:'GET'})).status,405);
assert.equal((await call('/api/equip/review',{recipeRef:ref,itemIds:['123']})).status,400);
assert.equal((await call('/api/equip/review',{recipeRef:'x'.repeat(2100)})).status,413);
assert.equal((await call('/api/equip/review',{recipeRef:'z'.repeat(30)})).status,404);
assert.deepEqual(http.stats(),none);
const reviewed=await call('/api/equip/review',{recipeRef:ref});
assert.equal(reviewed.status,200);
assert.equal(reviewed.headers.get('Cache-Control'),'no-store');
const {reviewId}=await reviewed.json();
assert.equal((await call('/api/equip/confirm',{reviewId,confirmed:false})).status,400);
assert.equal((await call('/api/equip/confirm',{reviewId,confirmed:true,itemIds:['123']})).status,400);
assert.equal(http.stats().posts,0);
assert.equal((await (await call('/api/equip/confirm',{reviewId,confirmed:true})).json()).status,'verified');
assert.equal(http.stats().posts,1);
console.log('Equip HTTP contract: same-origin owner-only review, opaque recipe, bounded input, and explicit confirmation.');
