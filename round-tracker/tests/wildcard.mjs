import assert from "node:assert/strict";
import { runInNewContext } from "node:vm";
import { roundJS, roundPanel } from "../worker/rounds-ui.js";
const els=new Map();
const elem=()=>({hidden:false,value:"",textContent:"",append(){},replaceChildren(){},removeAttribute(){}});
const get=id=>{if(!els.has(id))els.set(id,elem());return els.get(id)};
const rows=[
 {label:"PvE exact",card:1,family:1,payload:{classType:1,equipped:Array(9).fill({hash:1})}},
 {label:"PvP partial",card:2,family:2,payload:null,partialPreview:{classType:1,equipped:[]}},
 {label:"PvP exact",card:3,family:3,payload:{classType:1,equipped:Array(9).fill({hash:1})}},
 {label:"Other class",card:4,payload:{classType:2,equipped:Array(9).fill({hash:1})}},
];
get("crucible-pool").textContent=JSON.stringify(rows);
get("round-character").value="99";
const calls=[], store=new Map();
const pathMap={status:{signed:true,ready:true,canReturn:true,scope:"a".repeat(43)},characters:{characters:[{id:"99",classType:1}]},prepare:{label:"PvP exact",pending:"opaque",url:"https://app.destinyitemmanager.com/loadouts?loadout=test"}};
const ctx={ document:{getElementById:get,createElement:elem}, location:{hash:"",search:""}, URL, URLSearchParams,
 localStorage:{getItem:k=>store.get(k)||null,setItem:(k,v)=>store.set(k,v)},
 fetch:async (p,o)=>{const action=p.split("/").at(-1);calls.push({action,body:o.body?JSON.parse(o.body):null});return {ok:true,json:async()=>pathMap[action]}},
 crypto:{getRandomValues:v=>{v[0]=1;return v}}, navigator:{clipboard:{writeText:async s=>{ctx.copied=s}}},
};
await runInNewContext(roundJS,ctx);
assert.equal(get("round-file-status").textContent,"2 eligible builds for this character.");
assert.ok(!roundPanel.includes('type="file"'));
assert.equal(get("round-next").disabled,false);
await get("round-next").onclick();
assert.equal(calls.at(-1).body.card,3);
assert.equal(calls.at(-1).body.b,undefined);
assert.ok(!get("round-open").hidden && !get("round-copy").hidden);
await get("round-copy").onclick();
assert.equal(ctx.copied,pathMap.prepare.url);
assert.ok([...store.values()].some(s=>s.includes("opaque")&&!s.includes("destinyitemmanager")));
console.log("Tracked rollout uses the embedded report, excludes partial and other classes, and copies the exact preview.");
