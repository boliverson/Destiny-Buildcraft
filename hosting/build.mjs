import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { gzipSync } from 'node:zlib';
import { resolve } from 'node:path';
const [reportPath, hostingPath, output='dist'] = process.argv.slice(2);
if (!reportPath || !hostingPath) throw new Error('Usage: node hosting/build.mjs PRIVATE-REPORT.html .openai/hosting.json dist');
const src=await readFile(reportPath,'utf8');
const manifest=JSON.parse(await readFile(hostingPath,'utf8'));
if (!manifest.project_id || manifest.static) throw new Error('Use a private Buildcraft Site Worker manifest without static hosting.');
const modules=await Promise.all(['artifact-sockets.js','rounds.js','rounds-ui.js','index.js'].map(path=>readFile(new URL('../round-tracker/worker/'+path,import.meta.url),'utf8')));
const packed=modules.map((s,i)=>s.replace(/^import .*from "\.\/.*";\s*$/gm,'')
 .replace(/^export (?!default )/gm,'').replace(/^\{normalize\};\s*$/m,'')
 .replace('export default {async fetch','const bungieWorker={async fetch')).join('\n');
let page=src;
const inject=(marker,addition)=>{if(page.split(marker).length!==2)throw new Error('Unexpected report structure: '+marker);page=page.replace(marker,addition)};
if (!page.includes('id="crucible-pool"')) throw new Error('Hosted Buildcraft requires a personal report with Private Crucible.');
inject('id="crucible-title">Private Crucible','id="crucible-title">Private Crucible');
inject('<noscript><p>Open in a browser with JavaScript to roll.</p></noscript>','<!--INTEGRATED_ROUNDS--><noscript><p>Open in a browser with JavaScript to roll.</p></noscript>');
inject("style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri","style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; base-uri");
inject('</head>', '<link rel="stylesheet" href="/round-style.css"></head>');
inject('</body>', '<script src="/crucible.js" type="module"></script><script src="/buildcraft-inventory.js" type="module"></script></body>');
const keepId='const reportGzip='+JSON.stringify(gzipSync(page,{level:9}).toString('base64'))+';\n';
await mkdir(resolve(output,'server'),{recursive:true});
await mkdir(resolve(output,'.openai'),{recursive:true});
await writeFile(resolve(output,'server/index.js'),packed+'\n'+keepId+await readFile(new URL('./entry.js',import.meta.url),'utf8'));
await writeFile(resolve(output,'.openai/hosting.json'),JSON.stringify(manifest,null,2)+'\n');
