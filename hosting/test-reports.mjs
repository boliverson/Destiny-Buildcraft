import assert from 'node:assert/strict';
import {execFile} from 'node:child_process';
import {mkdtemp,readFile,rm,writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import {promisify} from 'node:util';
const exec=promisify(execFile), dir=await mkdtemp(join(tmpdir(),'buildcraft-hosting-'));
const path=name=>join(dir,name);
const builder=fileURLToPath(new URL('./build.mjs',import.meta.url));
const source=(kind,rows)=>`<html><head><meta content="style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri"></head><body><section class="start">${kind}</section><script type="application/json" id="crucible-pool">${JSON.stringify(rows)}</script></body></html>`;
try{
 await writeFile(path('hosting.json'),JSON.stringify({project_id:'synthetic-project'}));
 await writeFile(path('legacy.html'),source('Legacy fixture',[{card:0,payload:{name:'never embed'},label:'test'}]));
 await writeFile(path('report.html'),source('Synthetic manual report',[{card:0,family:0,label:'Test setup'}]));
 const build=file=>exec(process.execPath,[builder,path(file),path('hosting.json'),path('dist')]);
 await assert.rejects(build('legacy.html'),/manual setups only/);
 await build('report.html');
 const worker=await readFile(path('dist/server/index.js'));
 const {default:w}=await import('data:text/javascript;base64,'+worker.toString('base64'));
 const req=(path,authenticated=true,method='GET')=>w.fetch(new Request('https://fixture.chatgpt.site'+path,
    {method,headers:authenticated?{'oai-authenticated-user-id':'fixture-owner'}:{}}),{});
 for(const path of ['/','/bungie-builds']){
  const denied=await req(path,false);assert.equal(denied.status,401);
  assert.doesNotMatch(await denied.text(),/Synthetic manual report/);
  const page=await req(path);assert.equal(page.status,200);assert.equal(page.headers.get('Cache-Control'),'no-store');
  const html=await page.text();assert.match(html,/Synthetic manual report/);assert.match(html,/Read vault inventory/);
  assert.doesNotMatch(html,/crucible\.js|Track and return round gear|destinyitemmanager/);
  const head=await req(path,true,'HEAD');assert.equal(head.status,200);assert.equal(await head.text(),'');
 }
 assert.equal((await req('/api/crucible/prepare',true,'POST')).status,410);
 assert.equal((await req('/api/crucible/finish',true,'POST')).status,410);
 assert.equal((await req('/crucible.js')).status,410);
 assert.equal((await req('/api/status')).status,200);
 const configured={BUILDCRAFT_RANK_ORIGIN:'https://ranker.example',BUILDCRAFT_RANK_TOKEN:'fixture-'.padEnd(40,'z')};
 const setup=await w.fetch(new Request('https://fixture.chatgpt.site/',{headers:{'oai-authenticated-user-id':'fixture-owner'}}),configured);
 assert.match(setup.headers.get('Content-Security-Policy'),/frame-src blob:/);
 const configuredPage=await setup.text();
 assert.match(configuredPage,/Refresh and build/);
 assert.match(configuredPage,/sandbox="allow-scripts"/);
 assert.doesNotMatch(configuredPage,/ranker\.example|fixture-zzzz/);
 assert.doesNotMatch(await (await req('/')).text(),/refresh-heading/);
 assert.equal((await req('/api/refresh-builds',false,'POST')).status,401);
 console.log('Manual report, saved report URL, owner gate, read-only inventory, and retired handoff routes passed.');
}finally{await rm(dir,{recursive:true,force:true})}
