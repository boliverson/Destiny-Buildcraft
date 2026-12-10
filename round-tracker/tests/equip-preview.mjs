import assert from 'node:assert/strict';
import {previewEquip,SLOTS} from '../worker/equip-preview.js';
const target='500000000000001',other='600000000000001',now=Date.now();
const selected=Object.entries(SLOTS).map(([slot,bucket],i)=>({slot,id:'8000000000000'+(10+i),hash:40+i,bucket}));
const defs=new Map(selected.map(({slot,bucket,hash},i)=>[hash,{bucket,name:slot,kind:i<3?'weapon':'armor',classType:1,exotic:i===0||i===3,nonTransferable:false}]));
const item=(i,{vault=false,transferStatus=0}={})=>({itemInstanceId:selected[i].id,itemHash:selected[i].hash,bucketHash:vault?138197802:selected[i].bucket,location:vault?2:1,transferStatus});
const profile={characters:{data:{[target]:{classType:1},[other]:{classType:0}}},
 profileInventory:{data:{items:[item(0,{vault:true})]}},
 characterEquipment:{data:{[target]:{items:[item(1)]},[other]:{items:[]}}},
 characterInventories:{data:{[target]:{items:[2,4,5,6,7].map(i=>item(i))},[other]:{items:[item(3)]}}}};
const input={profile,defs,target,playerClass:1,selected,capturedAt:new Date(now).toISOString(),now};
const before=JSON.stringify(profile);
const ok=previewEquip(input);
assert.equal(ok.status,'preview');assert.equal(ok.writesAllowed,false);assert.equal(ok.slots.length,8);
assert.deepEqual(ok.actions.slice(0,3).map(x=>x.type),['from-vault','to-vault','from-vault']);
assert.equal(ok.actions.filter(x=>x.type==='equip').length,7);
assert.equal(JSON.stringify(profile),before);
for(const invalid of [
 {...input,target:other},
 {...input,capturedAt:new Date(now-121000).toISOString()},
 {...input,selected:[selected[0],...selected.slice(0,7)]},
 {...input,defs:new Map([...defs,[41,{...defs.get(41),exotic:true}]])},
]){
 const fail=previewEquip(invalid);assert.equal(fail.status,'blocked');assert.deepEqual(fail.actions,[]);
}
for(const change of [
 p=>p.characterInventories.data[target].items.push(item(0)),
 p=>{p.characterInventories.data[other].items=[];p.characterEquipment.data[other].items=[item(3)]},
 p=>{p.profileInventory.data.items[0].transferStatus=2},
 p=>{p.profileInventory.data.items[0].itemHash=999},
 p=>{delete p.characterEquipment.data[other]},
]){
 const p=structuredClone(profile);change(p);
 const fail=previewEquip({...input,profile:p});assert.equal(fail.status,'blocked');assert.deepEqual(fail.actions,[]);assert.equal(fail.writesAllowed,false);
}
console.log('Read-only v45 preview: matching class, eight slots, exact copies, equipped blockers, transfers and exotic limits passed.');
