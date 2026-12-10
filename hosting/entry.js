// Built with the private report. Never commit the generated worker to GitHub.
const styles=`
#tracked-rounds{margin-top:.65rem}
#tracked-rounds summary,#live-inventory summary{cursor:pointer;font-weight:650}
#tracked-rounds [hidden],#live-inventory [hidden]{display:none!important}
#tracked-rounds .actions,#live-inventory .actions{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem}
#tracked-rounds .actions .button,#live-inventory .actions .button{display:inline-flex;align-items:center;padding:.4rem .7rem;border:1px solid currentColor;border-radius:.5rem;min-height:44px}
#tracked-rounds input,#tracked-rounds select,#live-inventory textarea{display:block;max-width:100%;font:inherit}
#tracked-rounds .muted{font-size:.9rem}
#live-inventory{padding:.75rem;margin:.8rem 0;border:1px solid currentColor;border-radius:.65rem}
#live-inventory textarea{width:100%;min-height:7rem}
`;
const inventoryStart=html.indexOf('<section class="panel"><h2>Your inventory');
const inventoryEnd=html.indexOf(roundPanel);
if(inventoryStart<0||inventoryEnd<0)throw Error("Missing safe inventory view.");
const inventory='<details id="live-inventory"><summary>Read vault inventory (optional)</summary>'+html.slice(inventoryStart,inventoryEnd).replace(/\b(id|for)="([a-z-]+)"/g,'$1="vault-snapshot-$2"')+'</details>';
const reportHeaders={...headers,
 "Content-Type":"text/html; charset=utf-8",
 "X-Robots-Tag":"noindex, nofollow",
 "Content-Security-Policy":"default-src 'none'; img-src data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; connect-src 'self'; base-uri 'none'; form-action 'none'"};
let cachedReport, catalog, cachedBungieReport;
async function unpackReport(encoded){
 const bytes=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
 const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
 return new Response(stream).text();
}
async function reportMarkup(){
 if(!cachedReport){
  cachedReport=(await unpackReport(reportGzip))
    .replace('<!--INTEGRATED_ROUNDS-->',roundPanel)
    .replace('<section class="start">',(bungieReportGzip?'<p><a href="/bungie-builds">Builds from Bungie</a></p>':'')+inventory+'<section class="start">');
 }
 return cachedReport;
}
export default {async fetch(req,env){
 const path=new URL(req.url).pathname;
 // Trust this identity header only behind the private ChatGPT Sites gateway.
 if(!req.headers.get("oai-authenticated-user-id"))
   return reply({error:"Sign into your private Buildcraft Site first."},"application/json",401);
 if(path==="/round-style.css"&&req.method==="GET")return reply(styles,"text/css");
 if(path==="/buildcraft-inventory.js"&&req.method==="GET")return reply(js.replace('const $=s=>document.querySelector(s);','const $=s=>document.getElementById("vault-snapshot-"+s.slice(1));'),"text/javascript");
 if(path==="/bungie-builds"&&(req.method==="GET"||req.method==="HEAD")){
   if(!bungieReportGzip)return new Response(null,{status:404,headers:reportHeaders});
   if(req.method==="GET"&&!cachedBungieReport)cachedBungieReport=await unpackReport(bungieReportGzip);
   return new Response(req.method==="HEAD"?null:cachedBungieReport,{headers:reportHeaders});
 }
 if(path==="/"&&(req.method==="GET"||req.method==="HEAD"))
   return new Response(req.method==="HEAD"?null:await reportMarkup(),{headers:reportHeaders});
 if(path==="/api/crucible/prepare"&&req.method==="POST"){
   // The authenticated client sends a card number. Use only the exact recipe in this deployed report.
   if(!catalog){
     const markup=await reportMarkup();
     const rows=JSON.parse(markup.match(/id="crucible-pool">([^<]*)<\/script>/)[1]);
     catalog=new Map(rows.filter(row=>row.payload).map(row=>[row.card,row]));
   }
   return bungieWorker.fetch(req,env,catalog);
 }
 return bungieWorker.fetch(req,env);
}};
