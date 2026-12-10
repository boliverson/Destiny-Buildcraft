// Backed by the same signed-in capture used to rank; no browser-supplied recipe or IDs.
const previewEsc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function attachEquipPreviews(data,captureJson,playerClass,now=Date.now()){
 const capture=JSON.parse(captureJson);
 const {recipes,definitions}=data.equipPreview;
 if(capture.format!=='buildcraft-bungie-v1'||capture.capturedAt!==data.capturedAt||
    !Array.isArray(capture.characters)||!capture.characters.length||capture.characters.length>3||
    !Array.isArray(recipes)||recipes.length!==data.builds||!definitions||typeof definitions!=='object')return data.html;
 const classType=['Titan','Hunter','Warlock'].indexOf(playerClass);
 const characters={},inventories={},equipment={};
 const targets=[];
 for(const [i,char] of capture.characters.entries()){
  if(![0,1,2].includes(char?.classType))return data.html;
  const key=String(i+1); // Internal ordinal only. No Bungie character IDs are needed.
  characters[key]={classType:char.classType};
  inventories[key]={items:char.inventory};
  equipment[key]={items:char.equipment};
  if(char.classType===classType)targets.push(key);
 }
 const profile={characters:{data:characters},characterInventories:{data:inventories},
  characterEquipment:{data:equipment},profileInventory:{data:{items:capture.vault}}};
 const defs=new Map(Object.entries(definitions).map(([hash,value])=>[Number(hash),value]));
 return data.html.replace(/<!--equip-preview:(\d{1,3})-->/g,(_,index)=>{
  const selected=recipes[Number(index)];
  const prefix='<details class="build-more"><summary>Preview gear setup · Read only</summary>';
  const suffix='<p>Nothing was moved or equipped. Set subclass, perks, Artifact and mods manually.</p></details>';
  const blocked=why=>prefix+'<p>'+previewEsc(why)+'</p>'+suffix;
  if(targets.length!==1)return blocked(targets.length?'Multiple characters match this class. The preview won’t choose one automatically.':'There is no character of this class in the capture.');
  if(!selected)return blocked('One or more exact copies could not be verified. Use the manual build details.');
  const result=previewEquip({profile,target:targets[0],playerClass:classType,selected,defs,capturedAt:data.capturedAt,now});
  const lines=result.slots.map(x=>'<li><strong>'+previewEsc(x.slot)+':</strong> '+
    (x.message?previewEsc(x.message):previewEsc(x.item)+' · '+previewEsc(x.location)+' · '+previewEsc(x.state))+'</li>').join('');
  const explanation=result.status==='preview'
   ? '<p>Based on this refresh. Check inventory space and equip availability in Destiny.</p>'
   : '<p>'+previewEsc(result.reason)+'</p>';
  // The action array and all raw inventory data stay on the server.
  return prefix+explanation+(lines?'<ul>'+lines+'</ul>':'')+suffix;
 });
}
