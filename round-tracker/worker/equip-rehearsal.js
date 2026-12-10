// Unwired v45 rehearsal. Only the test harness supplies adapters; no network or live routes.
import {previewEquip,SLOTS} from './equip-preview.js';

const MAX_CONFIRM_AGE_MS=120_000;
const blocked=reason=>({status:'blocked',reason});
const fingerprint=plan=>JSON.stringify([plan.target,plan.slots,plan.actions]);

function sameCharacterGear({profile,target,playerClass,selected}){
 const rows=profile?.characterEquipment?.data?.[target]?.items;
 if(profile?.characters?.data?.[target]?.classType!==playerClass||!Array.isArray(rows))return null;
 return selected.map(({slot,id,hash})=>{
  const matches=rows.filter(row=>row?.bucketHash===SLOTS[slot]);
  return {slot,verified:matches.length===1&&matches[0].itemInstanceId===id&&matches[0].itemHash===hash};
 });
}

// Input is a server-resolved recipe. Keep exact IDs and the one-use confirmation server-side.
export function prepareEquipRehearsal({profile,target,playerClass,selected,defs,capturedAt,now=Date.now()}){
 const recipe={target,playerClass,selected:structuredClone(selected),defs:structuredClone(defs)};
 const initial=previewEquip({...recipe,profile,capturedAt,now});
 if(initial.status!=='preview')return blocked(initial.reason);
 if(initial.actions.some(action=>action.type!=='equip'))
  return blocked('This rehearsal only equips gear already on the selected character.');
 if(!initial.actions.length)return {status:'no_changes',slots:initial.slots};
 let used=false;

 async function confirm({confirmed,readSnapshot,simulateEquip,clock=Date.now}={}){
  if(confirmed!==true)return blocked('Review the changes and confirm before equipping.');
  if(used)return blocked('This confirmation was already used.');
  // Consume before awaiting a read, so clicking twice cannot send two requests.
  used=true;
  const fresh=()=>{const age=clock()-now;return Number.isFinite(age)&&age>=0&&age<=MAX_CONFIRM_AGE_MS;};
  if(!fresh())return blocked('This confirmation expired. Review a fresh preview.');
  const requestedAt=clock();
  let current;
  try {current=await readSnapshot();} catch {return blocked('Could not recheck the character. Nothing was attempted.');}
  if(!fresh())return blocked('This confirmation expired. Review a fresh preview.');
  const reviewed=previewEquip({...recipe,profile:current?.profile,capturedAt:current?.capturedAt,now:clock()});
  if(!(Date.parse(current?.capturedAt)>=requestedAt)||reviewed.status!=='preview'||fingerprint(reviewed)!==fingerprint(initial))
   return blocked('The gear or its location changed. Review a fresh preview.');

  // An error may arrive after some equipment changed. Never retry the action automatically.
  const attemptedAt=clock();
  let acknowledgementLost=false;
  try {await simulateEquip({target,itemIds:reviewed.actions.map(action=>action.id)});}
  catch {acknowledgementLost=true;}
  let after;
  try {after=await readSnapshot();} catch {return {status:'unverified'};}
  const observedAt=Date.parse(after?.capturedAt);
  const afterAge=clock()-observedAt;
  if(!Number.isFinite(afterAge)||observedAt<attemptedAt||afterAge<0||afterAge>MAX_CONFIRM_AGE_MS)return {status:'unverified'};
  const slots=sameCharacterGear({...recipe,profile:after?.profile});
  if(!slots)return {status:'unverified'};
  const changedSlots=new Set(reviewed.actions.map(action=>action.slot));
  const status=slots.every(row=>row.verified)?'verified':
   slots.some(row=>row.verified&&changedSlots.has(row.slot))?'partially_verified':'not_verified';
  return {status,slots,acknowledgementLost};
 }
 return {status:'ready_to_rehearse',slots:structuredClone(initial.slots),confirm};
}
