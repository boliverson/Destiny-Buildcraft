import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
const read=path=>readFile(new URL(path,import.meta.url),'utf8');
const planner=(await read('../round-tracker/worker/equip-preview.js')).replace(/^import .*$/m,'').replaceAll('export ','');
const context=vm.createContext({Request,Response,URL,AbortController,Uint8Array,TextDecoder,setTimeout,clearTimeout,fetch,
 reply:(body,type,status)=>Response.json(body,{status,headers:{'Cache-Control':'no-store'}})});
const {attach,SLOTS,run}=vm.runInContext('const VAULT="Vault", validId=s=>typeof s==="string"&&/^[1-9][0-9]{0,19}$/.test(s);\n'+
 planner+'\n'+await read('./equip-preview.js')+'\n'+await read('./refresh.js')+'\n({attach:attachEquipPreviews,SLOTS,run:refreshBuilds})',context);
const now=Date.now(), capturedAt=new Date(now-500).toISOString();
const character={classType:1,inventory:[],equipment:[]};
const snapshot={format:'buildcraft-bungie-v1',capturedAt,vault:[],characters:[character]};
const recipes=[], definitions={};
for(const [i,[slot,bucket]] of Object.entries(SLOTS).entries()){
 const hash=i+100,id=String(123456+i);
 recipes.push({slot,id,hash});
 definitions[hash]={bucket,kind:i<3?'weapon':'armor',classType:1,exotic:false,nonTransferable:false,name:i===0?'<img bad>':'Fixture '+slot};
 const item={itemInstanceId:id,itemHash:hash,bucketHash:bucket,transferStatus:0};
 if(i===0)snapshot.vault.push({...item,bucketHash:138197802,location:2});
 else if(i===1)character.inventory.push(item);
 else character.equipment.push(item);
}
const data={html:'<!doctype html><!--equip-preview:0--><!--equip-preview:1-->',capturedAt,builds:2,equipPreview:{recipes:[recipes,null],definitions}};
const render=(d=data, s=snapshot,t=now)=>attach(d,JSON.stringify(s),'Hunter',t);
const ok=render();
assert.match(ok,/Vault · Move, then equip/);
assert.match(ok,/Selected character · Equip only/);
assert.match(ok,/Already equipped/);
assert.match(ok,/&lt;img bad&gt;/);
assert.doesNotMatch(ok,/<img bad>|123456|from-vault|<!--equip-preview/);
assert.match(ok,/One or more exact copies could not be verified/);
assert.match(render(data,snapshot,now+120001),/Refresh the character and vault/);
assert.equal(render(data,{...snapshot,capturedAt:new Date(now-1).toISOString()}),data.html);
assert.match(render(data,{...snapshot,characters:[character,character]}),/won’t choose/);
assert.match(render(data,{...snapshot,vault:[...snapshot.vault,...snapshot.vault]}),/not uniquely found/);
assert.match(render(data,{...snapshot,vault:[{...snapshot.vault[0],transferStatus:undefined}]}),/not confirmed transferable/);
assert.doesNotMatch(render(data,{...snapshot,characters:[{...character,inventory:null}]}),/Vault · Move, then equip/);
const site='https://fixture.example';
const playerClass='Hunter',subclass='Void',mode='both';
const request=new Request(site+'/api/refresh-builds',{method:'POST',headers:{origin:site,'content-type':'application/json'},
 body:JSON.stringify({playerClass,subclass,mode})});
const env={BUILDCRAFT_RANK_ORIGIN:'https://rank.example',BUILDCRAFT_RANK_TOKEN:'x'.repeat(32)};
const response=await run(request,env,{fetch:async()=>Response.json(snapshot)},async()=>Response.json({
 ...data,playerClass,subclass,mode,weapons:3,armor:5
}));
assert.equal(response.status,200);
const payload=await response.json();
assert.match(payload.html,/Vault · Move, then equip/);
assert(!Object.hasOwn(payload,'equipPreview'));
assert.doesNotMatch(JSON.stringify(payload),/123456|definitions|recipes/);
console.log('Hosted v45 preview: fresh, stale, blocked, ambiguous, escaped and no IDs or actions returned.');
