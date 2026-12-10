import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {gzipSync} from 'node:zlib';
import {resolve} from 'node:path';
const [reportPath,hostingPath,output='dist']=process.argv.slice(2);
if(!reportPath||!hostingPath||process.argv.length>5)throw new Error('Usage: node hosting/build.mjs PRIVATE-MANUAL-REPORT.html .openai/hosting.json dist');
const manifest=JSON.parse(await readFile(hostingPath,'utf8'));
if(!manifest.project_id||manifest.static)throw new Error('Use a private Buildcraft Site Worker manifest without static hosting.');
let report=await readFile(reportPath,'utf8');
const match=report.match(/id="crucible-pool">([^<]*)<\/script>/);
const entries=match&&JSON.parse(match[1]);
const manualKeys=['card','family','label'];
if(!Array.isArray(entries)||!entries.length||entries.some(e=>!e||Object.keys(e).length!==3
 || !manualKeys.every(k=>Object.hasOwn(e,k))||!Number.isSafeInteger(e.card)||e.card<0
 || !Number.isSafeInteger(e.family)||e.family<0||typeof e.label!=='string')
 || /app\.destinyitemmanager\.com|Try It Out in DIM|class="dim-open"/i.test(report))
 throw new Error('Use a current Buildcraft report with manual setups only.');
const inject=(marker,change)=>{
 if(report.split(marker).length!==2)throw new Error('Unexpected report structure: '+marker);
 report=report.replace(marker,change);
};
inject("style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri","style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; frame-src blob:; base-uri");
inject('</head>','<link rel="stylesheet" href="/round-style.css"></head>');
inject('</body>','<script src="/buildcraft-inventory.js" type="module"></script></body>');
// The old tracker modules are still unit-tested for reuse, but the app router does not expose them.
const modules=await Promise.all(['artifact-sockets.js','rounds.js','equip-preview.js','rounds-ui.js','index.js'].map(
 name=>readFile(new URL('../round-tracker/worker/'+name,import.meta.url),'utf8')));
const packed=modules.map(s=>s.replace(/^import .*from ['"]\.\/.*['"];\s*$/gm,'').replace(/^export (?!default )/gm,'')
 .replace(/^\{normalize\};\s*$/m,'').replace('export default {async fetch','const bungieWorker={async fetch')).join('\n');
const payload='const reportGzip='+JSON.stringify(gzipSync(report,{level:9}).toString('base64'))+';\n';
await mkdir(resolve(output,'server'),{recursive:true});
await mkdir(resolve(output,'.openai'),{recursive:true});
const preview=await readFile(new URL('./equip-preview.js',import.meta.url),'utf8');
const refresh=await readFile(new URL('./refresh.js',import.meta.url),'utf8');
await writeFile(resolve(output,'server/index.js'),packed+'\n'+preview+'\n'+refresh+'\n'+payload+await readFile(new URL('./entry.js',import.meta.url),'utf8'));
await writeFile(resolve(output,'.openai/hosting.json'),JSON.stringify(manifest,null,2)+'\n');
