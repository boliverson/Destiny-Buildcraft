import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
const code=await readFile(new URL('./refresh.js',import.meta.url),'utf8');
const reply=(value,type,status=200)=>new Response(JSON.stringify(value),{status,headers:{'Content-Type':type,'Cache-Control':'no-store'}});
const ctx={URL,Request,Response,TextDecoder,TextEncoder,Uint8Array,AbortController,fetch,setTimeout,clearTimeout,reply};
vm.createContext(ctx);
const run=vm.runInContext(code+'\nrefreshBuilds',ctx);
const client=vm.runInContext('refreshClient',ctx);
const site='https://private.example';
const env={BUILDCRAFT_RANK_ORIGIN:'https://private-rank.example',BUILDCRAFT_RANK_TOKEN:'test-'.padEnd(40,'x')};
const pick={playerClass:'Hunter',subclass:'Void',mode:'both'};
const req=(origin=site,body=pick)=>new Request(site+'/api/refresh-builds',{method:'POST',
  headers:{origin,'content-type':'application/json','oai-authenticated-user-id':'fixture-owner',cookie:'session=synthetic'},body:JSON.stringify(body)});
let calls=0;
const worker={fetch:async r=>{
  calls++;
  assert.equal(r.method,'GET');
  assert.equal(new URL(r.url).pathname,'/api/inventory-snapshot');
  assert.equal(r.headers.get('cookie'),'session=synthetic');
  return Response.json({format:'synthetic'});
}};
assert.equal((await run(req('https://other.example'),env,worker)).status,403);
assert.equal((await run(req(),{},worker)).status,503);
assert.equal((await run(req(site,{...pick,mode:'invalid'}),env,worker)).status,400);
assert.equal(calls,0);
assert.equal((await run(req(),env,{fetch:async()=>new Response(null,{status:401})})).status,401);
const data={capturedAt:new Date().toISOString(),weapons:3,armor:5,builds:6,...pick,html:'<!doctype html><p>Fixture builds</p>'};
const rank=async (url,options)=>{
 assert.equal(url.href,'https://private-rank.example/v44/rank');
 assert.equal(options.redirect,'error');
 assert.deepEqual(Object.keys(options.headers).sort(),['Authorization','Content-Type','X-Buildcraft-Class','X-Buildcraft-Mode','X-Buildcraft-Subclass']);
 assert.equal(options.headers.Authorization,'Bearer '+env.BUILDCRAFT_RANK_TOKEN);
 assert.deepEqual(JSON.parse(new TextDecoder().decode(options.body)),{format:'synthetic'});
 return Response.json({...data,unexpected:'never forward'});
};
const success=await run(req(),env,worker,rank);
assert.equal(success.status,200);assert.equal(success.headers.get('Cache-Control'),'no-store');
assert.deepEqual(await success.json(),data);
assert.equal((await run(req(),env,worker,async()=>Response.json({...data,mode:'pvp'}))).status,502);
assert.equal((await run(req(),env,worker,async()=>Response.json({...data,capturedAt:'2000-01-01'}))).status,502);
assert.equal((await run(req(),env,worker,async()=>new Response(null,{status:504,headers:{'X-Buildcraft-Ranker':'1'}}))).status,504);
const all=await run(req(site,{...pick,subclass:'all'}),env,worker,async (_,opt)=>{
 assert.equal(opt.headers['X-Buildcraft-Subclass'],'all');
 return Response.json({...data,subclass:'all',subclasses:['Void','Arc','Unknown'],gearArt:{included:0,requested:5}});
});
assert.equal(all.status,200);
const allResult=await all.json();
assert.deepEqual(allResult.subclasses,['Arc','Void']);
assert.deepEqual(allResult.gearArt,{included:0});
assert.equal((await run(req(site,{...pick,subclass:'all'}),env,worker,async()=>new Response(null,{status:400}))).status,503);
const gateway=await run(req(),env,worker,async()=>new Response(null,{status:502}));
assert.equal(gateway.status,503);
assert.equal((await gateway.json()).code,'RANKER_UNAVAILABLE');
const algorithm=await run(req(),env,worker,async()=>new Response(null,{status:502,headers:{'X-Buildcraft-Ranker':'1'}}));
assert.equal(algorithm.status,502);
assert.equal((await algorithm.json()).code,undefined);
let click;const els={
 'refresh-run':{addEventListener:(event,carry)=>{assert.equal(event,'click');click=carry}},
 'refresh-status':{},'refresh-report':{hidden:true},'refresh-freshness':{hidden:true},'refresh-connect':{},
 'refresh-class':{value:'Hunter'},'refresh-subclass':{value:'Void'},'refresh-mode':{value:'both'}
};
let n=0;
const sandbox={document:{getElementById:k=>els[k]},AbortController,Date,Blob,URL,setTimeout,clearTimeout,
 fetch:async (url,opt)=>{
  assert.equal(url,'/api/refresh-builds');assert.deepEqual(JSON.parse(opt.body),pick);
  n++;
  if(n===2)return Response.json({error:'Reconnect Bungie.'},{status:401});
  return Response.json(n===3?{...data,weapons:4}:data);
 }};
vm.runInNewContext(client,sandbox);
await click();
const first=els['refresh-report'].src;
assert.match(first,/^blob:/);
assert.match(els['refresh-status'].textContent,/6 updated setups/);
await click();
assert.equal(els['refresh-report'].src,first);
assert.match(els['refresh-status'].textContent,/last successful/);
assert.equal(els['refresh-connect'].hidden,false);
await click();
assert.notEqual(els['refresh-report'].src,first);
assert.match(els['refresh-freshness'].textContent,/\+1 weapons/);
assert.equal(els['refresh-connect'].hidden,true);
URL.revokeObjectURL(els['refresh-report'].src);
console.log('Private refresh: read-only capture, token isolation, validation, reconnection, fallback, counts and freshness passed.');
const events={};
const stub=id=>({hidden:true,disabled:false,value:'',addEventListener:(event,cb)=>{events[id+'-'+event]=cb}});
const batchEls=Object.fromEntries(['run','status','report','freshness','connect','results','results-label','stop','class','subclass','mode']
 .map(k=>['refresh-'+k,stub(k)]));
Object.assign(batchEls['refresh-class'],{value:'Hunter'});
Object.assign(batchEls['refresh-subclass'],{value:'all'});
Object.assign(batchEls['refresh-mode'],{value:'both'});
const selector=batchEls['refresh-results'];
selector.replaceChildren=(...items)=>{selector.options=items;selector.value=items[0]?.value||''};
let active=0;
let scenario='mixed';
const callsBatch=[];
vm.runInNewContext(client,{...sandbox,document:{getElementById:k=>batchEls[k],createElement:()=>({})},
 setTimeout:(f,ms)=>setTimeout(f,ms===15000?0:ms),
 fetch:async (url,opt)=>{
   assert.equal(url,'/api/refresh-builds');
   const input=JSON.parse(opt.body), sub=input.subclass;
   assert.equal(input.playerClass,'Hunter');assert.equal(input.mode,'both');
   callsBatch.push(sub);
   assert.equal(++active,1,'Only one ranker request at once');
   await Promise.resolve();
   --active;
   if(scenario==='outage'||(scenario==='recovers'&&sub==='Solar'&&callsBatch.filter(s=>s==='Solar').length===1))
     return Response.json({error:'The ranking service is temporarily unavailable.',code:'RANKER_UNAVAILABLE'},{status:503});
   if(scenario==='auth')return Response.json({error:'Reconnect Bungie.'},{status:401});
   if(scenario==='mixed'&&sub==='Prismatic')return Response.json({error:'Ranking timed out.'},{status:504});
   if(scenario==='stop')events['stop-click']();
   return Response.json({...data,subclass:sub,html:'<!doctype html><p>'+sub+'</p>'});
 }});
await events['run-click']();
assert.deepEqual(callsBatch,['Void','Solar','Arc','Stasis','Strand','Prismatic']);
assert.match(batchEls['refresh-status'].textContent,/5 of 6.*Prismatic: Ranking timed out/);
assert.deepEqual(selector.options.map(o=>o.value),['Void','Solar','Arc','Stasis','Strand']);
assert.match(batchEls['refresh-freshness'].textContent,/^Void Hunter/);
selector.value='Solar';events['results-change']();
assert.match(batchEls['refresh-freshness'].textContent,/^Solar Hunter/);
const kept=batchEls['refresh-report'].src;
scenario='auth';callsBatch.length=0;
await events['run-click']();
assert.deepEqual(callsBatch,['Void']);
assert.equal(batchEls['refresh-report'].src,kept);
assert.equal(batchEls['refresh-connect'].hidden,false);
scenario='stop';callsBatch.length=0;
await events['run-click']();
assert.deepEqual(callsBatch,['Void']);
assert.match(batchEls['refresh-status'].textContent,/^Stopped\. 1 of 6/);
assert.equal(batchEls['refresh-stop'].hidden,true);
scenario='recovers';callsBatch.length=0;
await events['run-click']();
assert.deepEqual(callsBatch,['Void','Solar','Solar','Arc','Stasis','Strand','Prismatic']);
assert.match(batchEls['refresh-status'].textContent,/^6 of 6/);
const afterRecovery=batchEls['refresh-report'].src;
scenario='outage';callsBatch.length=0;
await events['run-click']();
assert.deepEqual(callsBatch,['Void','Void']);
assert.equal(batchEls['refresh-report'].src,afterRecovery);
assert.match(batchEls['refresh-status'].textContent,/service is temporarily unavailable/);
URL.revokeObjectURL(batchEls['refresh-report'].src);
console.log('Progressive refresh: sequential progress, selectable completed reports, partial timeout, reconnection, and stop passed.');
