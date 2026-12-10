import assert from 'node:assert/strict';
import {prepareEquipRehearsal} from '../worker/equip-rehearsal.js';
import {SLOTS} from '../worker/equip-preview.js';

const target='500000000000001', now=Date.parse('2026-01-01T00:00:00.000Z'), capturedAt=new Date(now).toISOString();
const selected=Object.entries(SLOTS).map(([slot],i)=>({slot,id:String(800000000000010+i),hash:40+i}));
const defs=new Map(selected.map(({slot,hash},i)=>[hash,{
 name:slot,bucket:SLOTS[slot],kind:i<3?'weapon':'armor',classType:1,exotic:false,nonTransferable:false,
}]));
const rows=selected.map(({id,hash,slot})=>({itemInstanceId:id,itemHash:hash,bucketHash:SLOTS[slot],location:1,transferStatus:0}));
const input=()=>({target,playerClass:1,selected,defs,capturedAt,now,profile:{
 characters:{data:{[target]:{classType:1}}},profileInventory:{data:{items:[]}},
 characterEquipment:{data:{[target]:{items:structuredClone(rows.slice(0,1))}}},
 characterInventories:{data:{[target]:{items:structuredClone(rows.slice(1))}}},
}});
let unexpectedCalls=0;
const noOp=async()=>{++unexpectedCalls;throw Error('Unexpected call');};

for(const [wanted,apply,options={}] of [
 ['verified',rows.slice(1)],
 ['partially_verified',rows.slice(1,3)],
 ['not_verified',[]],
 ['verified',rows.slice(1),{disconnect:true}],
 ['not_verified',[{...rows[1],itemInstanceId:'800000000001007'}]],
 ['not_verified',[rows[1],{...rows[1],itemInstanceId:'800000000001007'}]],
 ['unverified',rows.slice(1),{noReadBack:true}],
 ['unverified',rows.slice(1),{staleReadBack:true}],
]){
 const data=input(), staged=prepareEquipRehearsal(data);
 assert.equal(staged.status,'ready_to_rehearse');
 assert.ok(!JSON.stringify(staged).includes(target));
 assert.ok(!JSON.stringify(staged).includes(selected[0].id));
 let reads=0,actions=0;
 const params={confirmed:true,clock:()=>now,readSnapshot:async()=>{
  if(++reads===1)return data;
  if(options.noReadBack)throw Error('Offline');
  const state=input();
  state.profile.characterEquipment.data[target].items.push(...apply);
  if(options.staleReadBack)state.capturedAt=new Date(now-1).toISOString();
  return state;
 },simulateEquip:async request=>{
  ++actions;assert.deepEqual(request,{target,itemIds:selected.slice(1).map(p=>p.id)});
  if(options.disconnect)throw Error('Response lost');
 }};
 assert.equal((await staged.confirm({...params,confirmed:'yes'})).status,'blocked');
 assert.equal(reads,0);
 const [result,duplicate]=await Promise.all([staged.confirm(params),staged.confirm(params)]);
 assert.equal(duplicate.status,'blocked');
 assert.equal(result.status,wanted);
 assert.equal(actions,1);
 assert.equal(reads,2);
 assert.ok(!JSON.stringify(result).includes(selected[1].id));
 if(options.disconnect)assert.equal(result.acknowledgementLost,true);
}

const vault=input();
const vaulted=vault.profile.characterInventories.data[target].items.shift();
vault.profile.profileInventory.data.items.push({...vaulted,bucketHash:138197802,location:2});
assert.equal(prepareEquipRehearsal(vault).status,'blocked');
const equipped=input();
equipped.profile.characterEquipment.data[target].items=rows;
equipped.profile.characterInventories.data[target].items=[];
assert.equal(prepareEquipRehearsal(equipped).status,'no_changes');

for(const [readSnapshot,clock] of [
 [async()=>vault,()=>now],
 [async()=>equipped,()=>now],
 [async()=>({...input(),capturedAt:new Date(now-1).toISOString()}),()=>now],
 [async()=>{throw Error('Offline');},()=>now],
 [noOp,()=>now+121000],
]){
 const staged=prepareEquipRehearsal(input());
 const result=await staged.confirm({confirmed:true,readSnapshot,clock,simulateEquip:noOp});
 assert.equal(result.status,'blocked');
}
assert.equal(unexpectedCalls,0);
console.log('v45 simulated equip: confirmation, single attempt, fresh recheck, exact-copy readback, partial results, and unavailable reads passed.');
