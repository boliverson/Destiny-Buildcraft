// Server only. No HTTP entry point or production binding is registered here.
import {previewEquip,SLOTS} from './equip-preview.js';
import {validId} from './rounds.js';

const PLATFORM='https://www.bungie.net/Platform';
const ttl=90_000;
const blocked=reason=>({status:'blocked',reason});
const scopeFor=account=>account.type+':'+account.id;
const validAccount=a=>validId(a?.id)&&Number.isInteger(a.type)&&a.type>=1&&a.type<=254;
const validReviewId=id=>typeof id==='string'&&/^[a-f\d]{8}-(?:[a-f\d]{4}-){3}[a-f\d]{12}$/.test(id);
const capturedRows=(profile,target)=>profile.characterEquipment?.data?.[target]?.items;
const slotRows=(rows,slot)=>rows.filter(x=>x?.bucketHash===SLOTS[slot]);
const snapshotKey=(profile,target,selected)=>JSON.stringify(selected.map(({slot})=>{
 const matches=slotRows(capturedRows(profile,target),slot);
 if(matches.length!==1||!validId(matches[0].itemInstanceId)||!Number.isInteger(matches[0].itemHash))throw Error('Current gear is ambiguous.');
 return [slot,matches[0].itemInstanceId,matches[0].itemHash];
}));
const signature=(plan,prior)=>JSON.stringify([plan.target,plan.actions,prior]);
function evaluate(profile,recipe,now){
 const plan=previewEquip({...recipe,profile,defs:new Map(recipe.defs),capturedAt:new Date(now).toISOString(),now});
 if(plan.status!=='preview')return blocked(plan.reason);
 if(plan.actions.some(x=>x.type!=='equip'))return blocked('This first version only equips gear already on the selected character.');
 if(!plan.actions.length)return {status:'no_changes',slots:plan.slots};
 if(plan.actions.some(x=>profile.itemComponents?.instances?.data?.[x.id]?.canEquip!==true))
  return blocked('Bungie did not confirm that every selected item can be equipped. Try again in orbit.');
 try {
  const key=signature(plan,snapshotKey(profile,recipe.target,recipe.selected));
  return {status:'ready',slots:plan.slots,actions:plan.actions,key};
 }catch{return blocked('Current equipped gear could not be verified.');}
}

export const EQUIP_REVIEW_SCHEMA=`CREATE TABLE IF NOT EXISTS equip_reviews (
 scope TEXT PRIMARY KEY, binding TEXT NOT NULL, nonce TEXT NOT NULL,
 expires INTEGER NOT NULL, claimed INTEGER NOT NULL DEFAULT 0, payload TEXT
)`;

// A single writer/atomic compare-and-set is required even across Worker isolates.
export function equipReviewStore(db){
 const stmt=(sql,...args)=>db.prepare(sql).bind(...args);
 return {
  async save({scope,binding,nonce,expires,now,payload}){
   await stmt('DELETE FROM equip_reviews WHERE expires <= ?',now).run();
   const row=await stmt(`INSERT INTO equip_reviews (scope,binding,nonce,expires,claimed,payload) VALUES (?,?,?,?,0,?)
    ON CONFLICT(scope) DO UPDATE SET binding=excluded.binding, nonce=excluded.nonce,
    expires=excluded.expires, claimed=0, payload=excluded.payload
    WHERE equip_reviews.claimed=0 OR equip_reviews.expires<=? RETURNING nonce`,scope,binding,nonce,expires,JSON.stringify(payload),now).first();
   return row?.nonce===nonce;
  },
  async claim({scope,binding,nonce,now}){
   const row=await stmt(`UPDATE equip_reviews SET claimed=1, expires=?
    WHERE scope=? AND binding=? AND nonce=? AND claimed=0 AND expires>? RETURNING payload`,
   now+ttl,scope,binding,nonce,now).first();
   return row?.payload?JSON.parse(row.payload):null;
  },
  async scrub({scope,binding,nonce}){
   await stmt('UPDATE equip_reviews SET payload=NULL WHERE scope=? AND binding=? AND nonce=? AND claimed=1',scope,binding,nonce).run();
  },
 };
}

// Only an authenticated owner handler may construct session, from a verified Bungie
// account and a server-derived binding unique to the current owner + OAuth session.
// recipe is server-resolved and uses the pinned public Manifest, never request-body IDs.
export function createBungieEquip({enabled=false,apiKey,store,request=fetch,clock=Date.now}={}){
 const allowed=s=>enabled===true&&typeof apiKey==='string'&&!!apiKey&&validAccount(s?.account)
  &&s?.ownerVerified===true&&typeof s.binding==='string'&&s.binding.length>=32
  &&typeof s.token==='string'&&!!s.token&&Number.isFinite(s.expires)&&s.expires>clock();
 async function call(path,session,body){
  const options={
   method:body?'POST':'GET',headers:{'X-API-Key':apiKey,Authorization:'Bearer '+session.token},
   redirect:'error',cache:'no-store',signal:AbortSignal.timeout(9000),
  };
  if(body){options.headers['Content-Type']='application/json';options.body=JSON.stringify(body);}
  const res=await request(PLATFORM+path,options);
  if(!res.ok)throw Error('Bungie request failed.');
  const json=await res.json();
  if(json?.ErrorCode!==1||!json.Response)throw Error('Bungie did not acknowledge the request.');
  return json.Response;
 }
 async function profile(session){
  const {type,id}=session.account;
  const p=await call('/Destiny2/'+type+'/Profile/'+id+'/?components=100,102,200,201,205,300',session);
  const membership=p.profile?.data?.userInfo;
  if(membership?.membershipId!==id||membership?.membershipType!==type)throw Error('Bungie returned a different account.');
  return p;
 }
 return {
  async review({session,recipe}={}){
   if(!allowed(session))return blocked('Live equip is disabled or the Bungie session is unavailable.');
   try{
    const {target,playerClass}=recipe;
    const selected=recipe.selected.map(({slot,id,hash})=>({slot,id,hash}));
    const defs=[...new Set(selected.map(x=>x.hash))].map(hash=>[hash,structuredClone(recipe.defs.get(hash))]);
    const retained={target,playerClass,selected,defs};
    const p=await profile(session);
    if(!allowed(session))return blocked('Bungie sign-in expired. Reconnect and review again.');
    const now=clock(), plan=evaluate(p,retained,now);
    if(plan.status!=='ready')return plan;
    const scope=scopeFor(session.account),nonce=crypto.randomUUID();
    const saved=await store.save({scope,binding:session.binding,nonce,expires:now+ttl,now,
     payload:{recipe:retained,key:plan.key}});
    return saved?{status:'ready',reviewId:nonce,slots:plan.slots}:blocked('An equip attempt is still being checked.');
   }catch{return blocked('Could not prepare a verified gear review.');}
  },
  async apply({session,reviewId,confirmed}={}){
   if(confirmed!==true||!validReviewId(reviewId)||!allowed(session))
    return blocked('Live equip requires an active session and explicit confirmation.');
   const claim={scope:scopeFor(session.account),binding:session.binding,nonce:reviewId,now:clock()};
   let attempted=false;
   try{
    const saved=await store.claim(claim);
    if(!saved)return blocked('The review expired, was replaced, or was already used.');
    try{
     const before=await profile(session);
     const plan=evaluate(before,saved.recipe,clock());
     if(!allowed(session)||plan.status!=='ready'||plan.key!==saved.key)
      return blocked('Gear or equip availability changed. Review the build again.');
     let acknowledged=true;
     attempted=true;
     try{
      await call('/Destiny2/Actions/Items/EquipItems/',session,{
       itemIds:plan.actions.map(x=>x.id),characterId:saved.recipe.target,membershipType:session.account.type,
      });
     }catch{acknowledged=false;} // Do not resubmit. The server might have acted before a connection failed.
     const after=await profile(session);
     const rows=capturedRows(after,saved.recipe.target);
     if(!Array.isArray(rows)||after.characters?.data?.[saved.recipe.target]?.classType!==saved.recipe.playerClass)
      return {status:'unverified'};
     const slots=saved.recipe.selected.map(({slot,id,hash})=>{
      const found=slotRows(rows,slot);
      return {slot,verified:found.length===1&&found[0].itemInstanceId===id&&found[0].itemHash===hash};
     });
     const requested=new Set(plan.actions.map(x=>x.slot));
     const status=slots.every(x=>x.verified)?'verified':
      slots.some(x=>x.verified&&requested.has(x.slot))?'partially_verified':'not_verified';
     return {status,slots,acknowledged};
    }finally{
     await store.scrub(claim).catch(()=>{}); // The expiring row still prevents duplicate actions.
    }
   }catch{return attempted?{status:'unverified'}:blocked('Could not recheck the character. No equip request was sent.');}
  },
 };
}

// Optional top-level owner UI handler. Not mounted by any Worker in this change.
// Origin must be the configured Site origin, not the incoming Host header.
// authenticate verifies owner and Bungie session; resolveRecipe must bind the
// reference to that session and resolve the exact selected setup server-side.
export function createBungieEquipHandler({origin,service,authenticate,resolveRecipe}){
 const reply=(status,body)=>Response.json(body,{status,headers:{'Cache-Control':'no-store'}});
 return async req=>{
  const route=new URL(req.url).pathname;
  const review=route==='/api/equip/review';
  if(!review&&route!=='/api/equip/confirm')return reply(404,{status:'not_found'});
  if(req.method!=='POST')return reply(405,{status:'invalid_request'});
  // Opaque report frames must not send the write. Confirm in the top-level Site.
  if(!origin||new URL(req.url).origin!==origin||req.headers.get('Origin')!==origin||
     (req.headers.has('Sec-Fetch-Site')&&req.headers.get('Sec-Fetch-Site')!=='same-origin'))
   return reply(403,{status:'invalid_origin'});
  if(req.headers.get('Content-Type')?.split(';')[0].trim()!=='application/json')
   return reply(415,{status:'invalid_request'});
  try{
   const session=await authenticate(req);
   if(session?.ownerVerified!==true)return reply(401,{status:'sign_in_required'});
   let value;
   const reader=req.body?.getReader();
   if(!reader)return reply(400,{status:'invalid_request'});
   try{
    const decoder=new TextDecoder('utf-8',{fatal:true});
    let body='',size=0;
    for(;;){
     const next=await reader.read();if(next.done)break;
     size+=next.value.byteLength;
     if(size>2048){await reader.cancel();return reply(413,{status:'invalid_request'});}
     body+=decoder.decode(next.value,{stream:true});
    }
    value=JSON.parse(body+decoder.decode());
   }catch{return reply(400,{status:'invalid_request'});}
   finally{reader.releaseLock();}
   if(!value||Array.isArray(value)||typeof value!=='object')return reply(400,{status:'invalid_request'});
   let result;
   if(review){
    if(Object.keys(value).length!==1||typeof value.recipeRef!=='string'||!/^[A-Za-z0-9_-]{22,120}$/.test(value.recipeRef))
     return reply(400,{status:'invalid_request'});
    const recipe=await resolveRecipe(value.recipeRef,session);
    if(!recipe)return reply(404,{status:'not_found'});
    result=await service.review({session,recipe});
   }else{
    if(Object.keys(value).length!==2||value.confirmed!==true||!validReviewId(value.reviewId))
     return reply(400,{status:'invalid_request'});
    result=await service.apply({session,reviewId:value.reviewId,confirmed:true});
   }
   return reply(result.status==='blocked'?409:200,result);
  }catch{return reply(503,{status:'unavailable'});}
 };
}
