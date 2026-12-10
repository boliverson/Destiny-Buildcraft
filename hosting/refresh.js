// The ranker receives inventory data, never the Bungie token, cookie, or Site user ID.
const refreshPanel=`
<section id="buildcraft-refresh" aria-labelledby="refresh-heading">
 <h2 id="refresh-heading">Refresh and build</h2>
 <p>Rank your current Bungie inventory here. No files to move and no gear changes.</p>
 <div class="refresh-options">
  <label>Class <select id="refresh-class"><option>Hunter</option><option>Titan</option><option>Warlock</option></select></label>
  <label>Subclass <select id="refresh-subclass"><option>Solar</option><option>Arc</option><option selected>Void</option><option>Stasis</option><option>Strand</option><option>Prismatic</option><option value="all">All subclasses</option></select></label>
  <label>Mode <select id="refresh-mode"><option value="both">PvE and PvP</option><option value="pve">PvE</option><option value="pvp">PvP</option></select></label>
 </div>
 <div class="refresh-actions"><button type="button" id="refresh-run" disabled>Refresh and build</button>
 <button type="button" id="refresh-stop" hidden>Stop after this subclass</button>
 <a href="/bungie/connect" id="refresh-connect" hidden>Connect Bungie</a></div>
 <p id="refresh-status" role="status" aria-live="polite"></p>
 <label id="refresh-results-label" hidden>Show finished subclass <select id="refresh-results"></select></label>
 <p id="refresh-freshness" hidden></p>
 <iframe id="refresh-report" title="Fresh private builds" sandbox="allow-scripts" referrerpolicy="no-referrer" hidden></iframe>
 <noscript><p>Enable JavaScript to update builds here, or use the saved report below.</p></noscript>
</section>`;
const refreshStyles=`
#buildcraft-refresh{background:var(--paper);border:1px solid var(--line);padding:1rem;border-radius:.85rem;margin:1rem 0}
#buildcraft-refresh h2{margin:0}#buildcraft-refresh p{margin:.45rem 0}
.refresh-options{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,9rem),1fr));gap:.7rem}
.refresh-options label{display:flex;flex-direction:column}
.refresh-actions{display:flex;gap:.75rem;align-items:center;margin:.65rem 0;flex-wrap:wrap}
#refresh-report{width:100%;height:72vh;min-height:24rem;border:1px solid var(--line);border-radius:.65rem}
#refresh-freshness{font-size:.9rem}
`;
const refreshClient=String.raw`
const by=id=>document.getElementById('refresh-'+id);
const run=by('run'),status=by('status'),frame=by('report'),fresh=by('freshness'),connect=by('connect');
if(run&&status&&frame&&fresh&&connect){
  run.disabled=false;
  let previous,url, stopping=false;
  const resultPicker=by('results'), resultLabel=by('results-label'), stop=by('stop');
  let results=new Map();
  const show=(data,change='')=>{
    const newUrl=URL.createObjectURL(new Blob([data.html],{type:'text/html'}));
    const oldUrl=url;url=newUrl;frame.src=url;frame.hidden=false;
    if(oldUrl)URL.revokeObjectURL(oldUrl);
    const scope=data.subclass+' '+data.playerClass;
    previous={weapons:data.weapons,armor:data.armor,display:scope+' · Captured '+new Date(data.capturedAt).toLocaleString()
      +' · '+data.weapons+' weapons, '+data.armor+' armor'+change
      +(data.gearArt?.included===0?' · Gear pictures unavailable':'')};
    fresh.hidden=false;fresh.textContent=previous.display;
  };
  const showOptions=selected=>{
    if(!resultPicker||!resultLabel)return;
    resultPicker.replaceChildren(...Array.from(results.keys(),sub=>{
      const option=document.createElement('option');option.value=sub;option.textContent=sub;return option;
    }));
    resultLabel.hidden=results.size===0;
    if(selected)resultPicker.value=selected;
  };
  resultPicker?.addEventListener('change',()=>{
    const data=results.get(resultPicker.value);if(data)show(data);
  });
  stop?.addEventListener('click',()=>{
    stopping=true;stop.disabled=true;
    status.textContent='Stopping after the current subclass. Finished results will stay available.';
  });
  async function requestReport(choices){
    const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),115000);
    try{
      const response=await fetch('/api/refresh-builds',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(choices),cache:'no-store',signal:controller.signal});
      if(!response.ok){
        if(response.status===401)connect.hidden=false;
        let msg='Could not refresh builds right now.';
        let code;
        try{const body=await response.json();if(typeof body.error==='string')msg=body.error;code=body.code}catch{}
        const failure=new Error(msg);failure.status=response.status;
        failure.tryAgain=code==='RANKER_UNAVAILABLE';throw failure;
      }
      const data=await response.json();
      if(!Number.isFinite(Date.parse(data.capturedAt))||typeof data.html!=='string'||
         data.subclass!==choices.subclass||data.playerClass!==choices.playerClass||data.mode!==choices.mode)
        throw new Error('The ranker returned an incomplete report.');
      return data;
    }finally{clearTimeout(timeout);}
  }
  const reason=error=>error.name==='AbortError'?'Refresh timed out.':error.message;
  run.addEventListener('click',async()=>{
    if(run.disabled)return;
    run.disabled=true;connect.hidden=true;
    const choices={playerClass:by('class').value,subclass:by('subclass').value,mode:by('mode').value};
    if(previous)fresh.textContent=previous.display+' · Updating';
    try{
      if(choices.subclass!=='all'){
        status.textContent='Reading Bungie inventory and ranking builds…';
        const data=await requestReport(choices);
        let change='';
        if(previous){
          const w=data.weapons-previous.weapons,a=data.armor-previous.armor;
          const signed=n=>n>0?'+'+n:String(n);
          change=w||a?' · Change: '+signed(w)+' weapons, '+signed(a)+' armor':' · Inventory counts unchanged';
        }
        results.clear();showOptions();show(data,change);
        status.textContent=data.builds+' updated setups · '+data.subclass+' '+data.playerClass+'.';
        return;
      }
      stopping=false;
      if(stop){stop.hidden=false;stop.disabled=false;}
      const order=['Void','Solar','Arc','Stasis','Strand','Prismatic'];
      const finished=new Map(), failures=[];
      for(const [i,subclass] of order.entries()){
        if(stopping)break;
        status.textContent='Ranking '+subclass+' ('+(i+1)+' of '+order.length+'). '+finished.size+' ready. Keep this tab open.';
        try{
          let report;
          try{report=await requestReport({...choices,subclass});}
          catch(error){
            if(!error.tryAgain||stopping)throw error;
            status.textContent='Ranking service briefly unavailable. Retrying '+subclass+' once after a short wait.';
            await new Promise(resolve=>setTimeout(resolve,15000));
            if(stopping)break;
            report=await requestReport({...choices,subclass});
          }
          const first=finished.size===0;
          finished.set(subclass,report);
          const selected=first?subclass:resultPicker?.value;
          results=finished;showOptions(selected);
          if(first)show(report);
        }catch(error){
          failures.push(subclass+': '+reason(error));
          if(error.status===401||error.status===403||error.tryAgain)break;
        }
      }
      const kept=finished.size?' Pick a finished subclass above.':previous?' Showing the last successful refresh.':' Your saved report below is unchanged.';
      status.textContent=(stopping?'Stopped. ':'')+finished.size+' of '+order.length+' subclasses ready.'
        +(failures.length?' '+failures.join(' '):'')+kept;
      if(!finished.size&&previous)fresh.textContent=previous.display+' · Not refreshed';
    }catch(error){
      status.textContent=reason(error)+(previous?' Showing the last successful refresh.':' Your saved report below is unchanged.');
      if(previous)fresh.textContent=previous.display+' · Not refreshed';
    }finally{
      if(stop)stop.hidden=true;
      run.disabled=false;
    }
  });
}
`;

function rankerConfig(env){
 const token=env.BUILDCRAFT_RANK_TOKEN;
 if(typeof token!=='string'||token.length<32||!(/^[!-~]+$/.test(token)))return null;
 try{
  const origin=new URL(env.BUILDCRAFT_RANK_ORIGIN);
  return origin.protocol==='https:'&&!origin.username&&!origin.password&&origin.pathname==='/'&&!origin.search&&!origin.hash
    ? {url:new URL('/v44/rank',origin),token}:null;
 }catch{return null}
}
async function cappedRead(body,max){
 if(!body)throw new Error('Missing response body');
 const stream=body.getReader();let n=0;const chunks=[];
 try{
  for(;;){const {done,value}=await stream.read();if(done)break;n+=value.byteLength;
    if(n>max){await stream.cancel();throw new Error('Response too large')}
    chunks.push(value);}
 }finally{stream.releaseLock()}
 const out=new Uint8Array(n);let offset=0;
 for(const c of chunks){out.set(c,offset);offset+=c.byteLength;}
 return out;
}
async function refreshBuilds(req,env,worker,fetchRank=fetch){
 const err=(error,status,code)=>reply(code?{error,code}:{error},'application/json',status);
 if(req.method!=='POST')return err('Use Refresh and build.',405);
 if(req.headers.get('origin')!==new URL(req.url).origin)return err('Refresh from the private Buildcraft page.',403);
 const config=rankerConfig(env);
 if(!config)return err('In-app ranking is not connected yet. Your saved report is still available.',503);
 if(req.headers.get('content-type')?.split(';')[0]!=='application/json')return err('Choose a class, subclass and mode.',415);
 let options;
 try{options=JSON.parse(new TextDecoder().decode(await cappedRead(req.body,2048)))}catch{return err('Choose a class, subclass and mode.',400)}
 const {playerClass,subclass,mode}=options||{};
 if(!['Hunter','Titan','Warlock'].includes(playerClass)||!['Solar','Arc','Void','Stasis','Strand','Prismatic','all'].includes(subclass)||!['pve','pvp','both'].includes(mode))
  return err('Choose a class, subclass and mode.',400);
 const snapshotReq=new Request(new URL('/api/inventory-snapshot',req.url),{headers:{
  'oai-authenticated-user-id':req.headers.get('oai-authenticated-user-id')||'','cookie':req.headers.get('cookie')||''
 }});
 const snapshot=await worker.fetch(snapshotReq,env);
 if(snapshot.status===401)return err('Reconnect Bungie to refresh your inventory.',401);
 if(!snapshot.ok)return err('Bungie inventory is unavailable. Try again without replacing the saved report.',502);
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),95000);
 try{
  const capture=await cappedRead(snapshot.body,12*1024*1024);
  let remote;
  try{remote=await fetchRank(config.url,{method:'POST',redirect:'error',signal:controller.signal,
   headers:{'Content-Type':'application/json','Authorization':'Bearer '+config.token,'X-Buildcraft-Class':playerClass,
    'X-Buildcraft-Subclass':subclass,'X-Buildcraft-Mode':mode},body:capture});}
  catch(error){if(controller.signal.aborted)throw error;
   return err('The ranking service is temporarily unavailable.',503,'RANKER_UNAVAILABLE');}
  if([502,503,504].includes(remote.status)&&remote.headers.get('x-buildcraft-ranker')!=='1')
   return err('The ranking service is temporarily unavailable.',503,'RANKER_UNAVAILABLE');
  if(remote.status===504)return err('Ranking timed out. Try again shortly.',504);
  if(remote.status===503)return err('The ranker is busy. Try again shortly.',503,'RANKER_UNAVAILABLE');
  if(remote.status===400&&subclass==='all')return err('The ranking service must be updated for All subclasses. You can still choose one subclass.',503);
  if(!remote.ok)return err('Could not generate builds from this capture.',502);
  const data=JSON.parse(new TextDecoder().decode(await cappedRead(remote.body,6*1024*1024)));
  const age=Date.now()-Date.parse(data?.capturedAt);
  if(!data||!Number.isFinite(age)||age < -300000||age>900000||typeof data.html!=='string'||!data.html.startsWith('<!doctype html>')
    || data.playerClass!==playerClass||data.subclass!==subclass||data.mode!==mode
    || ![data.weapons,data.armor,data.builds].every(n=>Number.isSafeInteger(n)&&n>=0)||data.builds===0)
   return err('The ranker returned an incomplete report.',502);
  const {capturedAt,weapons,armor,builds}=data;
  let html=data.html;
  if(data.equipPreview){
   try{html=attachEquipPreviews(data,new TextDecoder().decode(capture),playerClass)}
   catch{/* Ranking and the manual report must remain usable if preview fails. */}
  }
  const extra={};
  if(Array.isArray(data.subclasses))extra.subclasses=['Solar','Arc','Void','Stasis','Strand','Prismatic'].filter(s=>data.subclasses.includes(s));
  if(Number.isSafeInteger(data.gearArt?.included)&&data.gearArt.included>=0&&data.gearArt.included<=56)
   extra.gearArt={included:data.gearArt.included};
  return reply({capturedAt,weapons,armor,builds,html,playerClass,subclass,mode,...extra},'application/json',200);
 }catch{return err(controller.signal.aborted?'Ranking timed out. Try again shortly.':'Could not complete the refresh. Try again shortly.',controller.signal.aborted?504:502)}
 finally{clearTimeout(timer)}
}
