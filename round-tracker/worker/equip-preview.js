// v45 preflight only. No actions, endpoints, tokens, or mutations.
import {VAULT,validId} from './rounds.js';

export const SLOTS=Object.freeze({
 Kinetic:1498876634, Energy:2465295065, Heavy:953998645, Helmet:3448274439,
 Arms:3551918588, Chest:14239492, Legs:20886954, 'Class item':1585787867,
});
const weaponSlots=new Set(['Kinetic','Energy','Heavy']);
const validHash=n=>Number.isInteger(n)&&n>0&&n<2**32;

// profile is an authenticated fresh capture; defs come only from its pinned Bungie Manifest.
// selected must be a server-resolved recipe, not IDs supplied directly by the browser.
export function previewEquip({profile,target,playerClass,selected,defs,capturedAt,now=Date.now()}){
 const deny=(reason,slots=[])=>({status:'blocked',reason,slots,actions:[],writesAllowed:false});
 const age=now-Date.parse(capturedAt);
 if(!Number.isFinite(age)||age<0||age>120000)return deny('Refresh the character and vault before previewing moves.');
 if(![0,1,2].includes(playerClass)||!validId(target)||profile?.characters?.data?.[target]?.classType!==playerClass)
  return deny('Choose a character that matches this build.');
 if(!(defs instanceof Map)||!Array.isArray(selected)||selected.length!==8)
  return deny('The preview requires all eight equipment slots and verified item definitions.');
 const chars=profile.characters.data, inventory=profile.characterInventories?.data;
 const equipment=profile.characterEquipment?.data, vault=profile.profileInventory?.data?.items;
 if(!Array.isArray(vault)||!inventory||!equipment||Object.keys(chars).some(k=>
   !Array.isArray(inventory[k]?.items)||!Array.isArray(equipment[k]?.items)))
  return deny('Bungie did not return complete character and vault inventory.');
 const seen=new Map();
 function visit(rows,owner,equipped){
  for(const raw of rows){
   if(!validId(raw?.itemInstanceId))continue;
   if(!seen.has(raw.itemInstanceId))seen.set(raw.itemInstanceId,[]);
   // Keep duplicates in the index even if one row is in a lost-item bucket.
   seen.get(raw.itemInstanceId).push({raw,owner,equipped});
  }
 }
 visit(vault,VAULT,false);
 for(const id of Object.keys(chars)){visit(inventory[id].items,id,false);visit(equipment[id].items,id,true)}
 const claimed=new Set(), slotsUsed=new Set(), exotics={weapon:0,armor:0}, descriptions=[], actions=[], failures=[];
 for(const pick of selected){
  if(!Object.hasOwn(SLOTS,pick?.slot)||slotsUsed.has(pick.slot)||!validId(pick.id)||claimed.has(pick.id)||!validHash(pick.hash))
   return deny('The recipe has a missing or duplicate slot or exact copy.');
  claimed.add(pick.id);slotsUsed.add(pick.slot);
  const hits=seen.get(pick.id)||[], definition=defs.get(pick.hash), isWeapon=weaponSlots.has(pick.slot);
  const fault=message=>failures.push({slot:pick.slot,message});
  if(!definition||definition.bucket!==SLOTS[pick.slot]||definition.kind!==(isWeapon?'weapon':'armor')
    ||(!isWeapon&&definition.classType!==playerClass)||typeof definition.exotic!=='boolean'||typeof definition.nonTransferable!=='boolean'){
    fault('The item type, class or slot is unverified.');continue;
  }
  if(definition.exotic)exotics[definition.kind]++;
  if(hits.length!==1||hits[0].raw.itemHash!==pick.hash){fault('Exact copy not uniquely found in this capture.');continue}
  const {raw,owner,equipped}=hits[0];
  const lost=raw.location===4||raw.bucketHash===215593132;
  const invalidBucket=(owner===VAULT?raw.location!==2&&raw.bucketHash!==138197802:raw.bucketHash!==SLOTS[pick.slot]);
  if(lost||invalidBucket){fault('Copy is in a location this preview cannot safely handle.');continue}
  const label=definition.name||pick.slot;
  if(owner!==target&&(equipped||definition.nonTransferable||raw.transferStatus!==0)){
   fault(equipped?'Equipped on another character.':'Copy is not confirmed transferable.');continue;
  }
  descriptions.push({slot:pick.slot,item:label,location:owner===target?'Selected character':owner===VAULT?'Vault':'Another character',
                     state:equipped?'Already equipped':owner===target?'Equip only':'Move, then equip'});
  if(owner!==target){
   if(owner!==VAULT)actions.push({type:'to-vault',slot:pick.slot,id:pick.id,hash:pick.hash,from:owner});
   actions.push({type:'from-vault',slot:pick.slot,id:pick.id,hash:pick.hash,to:target});
  }
  if(!equipped)actions.push({type:'equip',slot:pick.slot,id:pick.id,hash:pick.hash,on:target});
 }
 if(exotics.weapon>1||exotics.armor>1)return deny('A build may use at most one Exotic weapon and one Exotic armor piece.');
 if(failures.length)return deny('Some gear needs attention. No moves or equips are available.',failures);
 const transfers=actions.filter(x=>x.type!=='equip');
 const equips=actions.filter(x=>x.type==='equip');
 return {status:'preview',target,slots:descriptions,actions:[...transfers,...equips],writesAllowed:false,
  checks:['Confirm inventory space and equip availability in orbit before any future apply.',
          'Subclass, Artifact, and mods are not part of this gear preview.']};
}
