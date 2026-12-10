import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
const source=await readFile(process.argv[2]??'dist/server/index.js');
let w;
try{({default:w}=await import('data:text/javascript;base64,'+source.toString('base64')))}
catch(e){throw Error('Worker failed to load: '+e.message)}
const origin='https://example.chatgpt.site', owner={'oai-authenticated-user-id':'fixture-owner'};
const req=(path,headers=owner)=>new Request(origin+path,{headers});
const denied=await w.fetch(req('/',{}),{});
assert.equal(denied.status,401);assert.ok(!(await denied.text()).includes('loadout'));
const unlocked=await w.fetch(req('/'),{});
assert.equal(unlocked.status,200);assert.equal(unlocked.headers.get('cache-control'),'no-store');
const html=await unlocked.text();
assert.match(html,/Track and return round gear/);
assert.match(html,/Read vault inventory/);assert.doesNotMatch(html,/roller file/);
assert.match(html,/Copy DIM link/);
for(const id of ['vault-snapshot-type','vault-snapshot-query','vault-snapshot-goal','query','summary','vault-snapshot-connect','crucible-pool','tracked-rounds']){
 assert.equal(html.split('id="'+id+'"').length,2,'Duplicate or missing '+id);
}
const entries=JSON.parse(html.match(/id="crucible-pool">([^<]*)<\/script>/)[1]);
assert.ok(entries.length);assert.ok(entries.some(r=>r.payload));
if(process.argv[3])assert.equal(entries.length,Number(process.argv[3]));
assert.doesNotMatch(html,/INTEGRATED_ROUNDS/);
const js=await (await w.fetch(req('/crucible.js'),{})).text();
assert.match(js,/crucible-pool/);
const inv=await (await w.fetch(req('/buildcraft-inventory.js'),{})).text();
assert.match(inv,/getElementById\("vault-snapshot-/);
const st=await (await w.fetch(req('/api/crucible/status'),{})).json();
assert.deepEqual(st,{ready:false,signed:false,canReturn:false,scope:null});
const sample=await (await w.fetch(req('/api/crucible/sample'),{})).json();assert.match(sample.noMoves,/no account/i);
const blocked=await w.fetch(new Request(origin+'/api/crucible/finish',{method:'POST',headers:owner}),{});
assert.equal(blocked.status,401);
console.log('Hosted report, '+entries.length+' rolls, integrated inventory, sample, and fail-closed permission gates verified.');
