import {artifactSockets} from "./artifact-sockets.js";
/** Private Crucible receipt logic. Only actual equipped copies become loans. */
export const VAULT="vault";
const gearBuckets=new Set([1498876634,2465295065,953998645,3448274439,3551918588,14239492,20886954,1585787867]);
export const validId=v=>typeof v==="string"&&/^[1-9]\d{0,19}$/.test(v)&&BigInt(v)<18446744073709551616n;
const hash=v=>Number.isInteger(v)&&v>0&&v<=4294967295;
const clean=(v,max=90)=>typeof v==="string"&&v.length>0&&v.length<=max;
export function roundBuild(b,{preserveSockets=false}={}) {
 const p=b?.preview??b?.payload;
 if(!clean(b?.label,220)||!p||!clean(p.name,80)||![0,1,2].includes(p.classType)||
    !Array.isArray(p.equipped)||![9,10].includes(p.equipped.length)||p.clearSpace!==false||!Array.isArray(p.unequipped)||p.unequipped.length)throw Error("Invalid Private Crucible build.");
 const seen=new Set();
 const gear=p.equipped.slice(0,8).map(x=>{
   if(!validId(x?.id)||!hash(x?.hash)||seen.has(x.id))throw Error("A gear copy is missing or duplicated.");
   seen.add(x.id);
   const item={id:x.id,hash:x.hash};
   if(preserveSockets&&x.socketOverrides){
    const overrides=Object.entries(x.socketOverrides);
    if(Array.isArray(x.socketOverrides)||overrides.length>8||overrides.some(([i,v])=>!/^(?:[0-9]|1[0-9])$/.test(i)||!hash(v)))
     throw Error("The build has invalid gear socket settings.");
    item.socketOverrides=Object.fromEntries(overrides);
   }
   return item;
 });
 const sub=p.equipped[8];
 if(!hash(sub?.hash)||sub.id||!sub.socketOverrides||typeof sub.socketOverrides!=="object"||Array.isArray(sub.socketOverrides)||
    Object.entries(sub.socketOverrides).length>16||Object.entries(sub.socketOverrides).some(([k,v])=>!/^(?:[0-9]|1[0-9])$/.test(k)||!hash(v)))throw Error("The build does not include a verified subclass setup.");
 let artifact;
 if(p.equipped.length===10){
  const a=p.equipped[9], slots=a?.socketOverrides, board=hash(a?.hash)?artifactSockets[a.hash]:null;
  const pairs=slots&&typeof slots==="object"&&!Array.isArray(slots)?Object.entries(slots):[];
  if(!board||Object.keys(a).length!==2||!pairs.length||pairs.length>7||
     new Set(pairs.map(([,v])=>v)).size!==pairs.length||
     pairs.some(([i,v])=>!hash(v)||!board[v]?.includes(i)))throw Error("The Artifact perk sockets could not be verified.");
  artifact={hash:a.hash,socketOverrides:Object.fromEntries(pairs)};
 }
 const mods=p.parameters?.mods||[];
 if(!Array.isArray(mods)||mods.length>20||!mods.every(hash))throw Error("The build has invalid armor mod targets.");
 return {label:b.label,payload:{id:"buildcraft-preview",name:p.name,classType:p.classType,equipped:[...gear,{hash:sub.hash,socketOverrides:sub.socketOverrides},...(artifact?[artifact]:[])],clearSpace:false,unequipped:[],...(mods.length?{parameters:{mods}}:{})}};
}
export function readProfile(profile){
 if(!profile?.characters?.data||!profile?.profileInventory?.data||!profile?.characterInventories?.data||!profile?.characterEquipment?.data)throw Error("Bungie did not return all character and vault inventories.");
 const chars=profile.characters.data, items=new Map(), supers=new Map();
 function add(entries,owner,equipped){
  for(const i of entries||[]){
   if(owner===VAULT&&i.bucketHash!==138197802&&i.location!==2)continue;
   if(owner!==VAULT&&(i.location===4||i.bucketHash===215593132))continue;
   if(equipped&&i.bucketHash===3284755031&&hash(i.itemHash))supers.set(owner,i.itemHash);
   if(!validId(i.itemInstanceId)||!hash(i.itemHash)||items.has(i.itemInstanceId))continue;
   items.set(i.itemInstanceId,{id:i.itemInstanceId,hash:i.itemHash,owner,equipped,bucket:i.bucketHash,state:(i.state||0)&1,transfer:i.transferStatus||0});
  }
 }
 for(const [id,c] of Object.entries(profile.characterEquipment.data))add(c.items,id,true);
 for(const [id,c] of Object.entries(profile.characterInventories.data))add(c.items,id,false);
 add(profile.profileInventory.data.items,VAULT,false);
 return {items,chars,supers};
}
const tracked=(loan,item)=>item&&loan.hash===item.hash&&loan.state===item.state;
export function stage(view,target,b,prior=[]){
 if(!validId(target)||view.chars[target]?.classType!==b.payload.classType)throw Error("Pick the matching character for this roll.");
 if(!Array.isArray(prior)||prior.length>24)throw Error("Finish the last return before rolling again.");
 const wanted=new Set(); const owned=[]; const buckets=new Set();
 for(const x of b.payload.equipped.slice(0,8)){
  const item=view.items.get(x.id);
  if(!item||x.hash!==item.hash)throw Error("At least one exact copy is missing. Refresh the export; no substitute was selected.");
  // Vault inventory rows may use the vault bucket. Confirm the live slot for
  // each copy when DIM moves/equips it, before doing any cleanup.
  if(item.owner!==VAULT){
   if(!gearBuckets.has(item.bucket)||buckets.has(item.bucket))throw Error("The selected copies do not span valid equipment slots.");
   buckets.add(item.bucket);
  }
  if(item.owner!==target&&item.owner!==VAULT&&item.equipped)throw Error("A copy is equipped on another character. Unequip it in DIM or roll again.");
  const loan=prior.find(l=>l.id===item.id);
  if(loan&&(!tracked(loan,item)||item.owner!==target))throw Error("Gear from the last round changed. Review it manually before rerolling.");
  wanted.add(x.id);
  if(loan||item.owner!==target)owned.push(loan||{id:item.id,hash:item.hash,from:item.owner,state:item.state});
 }
 const returns=prior.filter(l=>!wanted.has(l.id));
 return {target,build:b,loans:owned,returns};
}
export function checkNext(view,plan){
 if(plan.reset===true){
  if(!view.chars[plan.target])throw Error("The tracked character is no longer available.");
  if(plan.returns.some(loan=>{const row=view.items.get(loan.id);return row?.owner===plan.target&&row.equipped}))
   throw Error("Switch to your usual build in orbit first. Some borrowed gear is still equipped; nothing moved.");
  return;
 }
 const buckets=new Set();
 for(const want of plan.build.payload.equipped.slice(0,8)){
  const item=view.items.get(want.id);
  if(!item?.equipped||item.owner!==plan.target||item.hash!==want.hash||!gearBuckets.has(item.bucket)||buckets.has(item.bucket))
   throw Error("The next round is not fully equipped on that character. Finish in DIM first; nothing was returned.");
  buckets.add(item.bucket);
 }
 if(view.supers.get(plan.target)!==plan.build.payload.equipped[8].hash)
  throw Error("The selected subclass is not equipped yet. Check the DIM preview before returning old gear.");
 // Artifact presets are passed to DIM, never tracked as a loan.
 // DIM may place armor mods differently or reject an unlock. The player
 // confirms those visible details in DIM; the receipt never mutates sockets.
}
export function planReturns(view,plan,{resumeIds=[]}={}){
 const pending=[],skipped=[],done=[];
 for(const loan of plan.returns){
  const row=view.items.get(loan.id);
  if(!tracked(loan,row)){skipped.push({...loan,reason:"missing, changed, or locked differently"});continue}
  if(row.owner===loan.from&&!row.equipped){done.push(loan);continue}
  if(loan.from!==VAULT&&!view.chars[loan.from]){skipped.push({...loan,reason:"original character is unavailable"});continue}
  if(row.equipped||row.transfer!==0){skipped.push({...loan,reason:"still equipped or not transferable"});continue}
  if(row.owner===plan.target)pending.push({...loan,via:false});
  else if(row.owner===VAULT&&loan.from!==VAULT&&resumeIds.includes(loan.id))pending.push({...loan,via:true});
  else skipped.push({...loan,reason:"moved elsewhere; left untouched"});
 }
 return {pending,skipped,done};
}
export async function executeReturns(view,plan,move,opts={}){
 checkNext(view,plan);
 const {pending,skipped,done}=planReturns(view,plan,opts);
 let error=null,midVault=null;
 for(const item of pending){
  try{
    if(!item.via)await move(item,plan.target,true);
    if(item.from!==VAULT){midVault=item.id;await move(item,item.from,false);midVault=null;}
    done.push(item);
  }catch{
    error="Bungie stopped the return. Verify locations before retrying; items not yet processed were left alone.";
    break;
  }
 }
 return {done,skipped,error,midVault};
}
export function rollDemo(){
 const a=(id,from)=>({id,hash:Number(id),from,state:0});
 return {round1:[a("61001",VAULT),a("61002","71001"),a("61003",VAULT)],
         round2:[a("61003",VAULT),a("61004",VAULT)],carry:"One previous pick stays equipped for the next round.",
         vault:"One previous pick returns to the Vault.",other:"One previous pick returns to the character it came from.",
         noMoves:"Sample only. No account is connected or changed."};
}
