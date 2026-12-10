import {builds,filter,roll,fromHash} from './presets.mjs';
const find=id=>document.getElementById(id);
const styles={Solar:['#f8b37c','☼'],Void:['#d8b9ff','◇'],Stasis:['#a9dfff','❄'],Arc:['#a6e9ee','ϟ']};
function el(tag, cls, label){
  const e=document.createElement(tag);if(cls)e.className=cls;if(label)e.textContent=label;return e;
}
function card(b,{actions=false}={}){
 const box=el('article','card');const [color,mark]=styles[b.element];box.style.setProperty('--element',color);
 const head=el('header','card-top'), rune=el('span','rune',mark), names=el('div');
 rune.setAttribute('aria-hidden','true');
 names.append(el('p','tag',b.mode+' · '+b.element+' '+b.cls),el('h3','',b.title));
 head.append(rune,names);box.append(head,el('p','intent',b.tradeoff));
 const rows=[['Exotic armor',b.exotic],['Kinetic',b.weapons[0]],['Energy',b.weapons[1]],['Heavy',b.weapons[2]]];
 const dl=el('dl');
 for(const [label,value] of rows){const row=el('div');row.append(el('dt','',label),el('dd','',value));dl.append(row)}
 box.append(dl);
 const details=el('details');details.append(el('summary','','Subclass and how to play'),
 el('p','',b.superName+' · '+b.grenade),el('p','','Aspects: '+b.aspects.join(' + ')),el('p','',b.play));
 box.append(details);
 if(actions){
  const row=el('div','card-actions');
  for(const [id,label] of [['left','Compare as A'],['right','Compare as B']]){
   const btn=el('button','',label);btn.type='button';
   btn.addEventListener('click',()=>{find(id).value=b.id;drawCompare();find('compare').scrollIntoView({block:'start'})});row.append(btn);
  }
  box.append(row);
 }
 return box;
}
function drawCompare(){
 const left=builds.find(b=>b.id===find('left').value)||builds[0];
 const right=builds.find(b=>b.id===find('right').value)||builds[1];
 find('comparison').replaceChildren(card(left),card(right));
}
function drawBrowse(){
 const rows=filter(find('class').value,find('mode').value);
 find('catalog').replaceChildren(...rows.map(b=>card(b,{actions:true})));
 find('browseStatus').textContent=rows.length?rows.length+' starter builds':'No presets match. Try another class or mode.';
}
let selected;
function show(b){
 selected=b;find('rolled').hidden=false;
 find('rolled').replaceChildren(el('p','result-label','Your roll'),card(b));
 find('shareRoll').hidden=false;find('copyBox').hidden=true;
 find('rollStatus').textContent='Rolled '+b.title+'. Set it up in Destiny.';
}
for(const id of ['left','right']){
 const sel=find(id);
 for(const b of builds){const opt=el('option','',b.mode+' · '+b.cls+' · '+b.title);opt.value=b.id;sel.append(opt)}
 sel.addEventListener('change',drawCompare);
}
find('right').value=builds[1].id;
drawCompare();drawBrowse();
for(const id of ['class','mode'])find(id).addEventListener('change',drawBrowse);
find('clear').addEventListener('click',()=>{find('class').value='';find('mode').value='';drawBrowse()});
find('roll').addEventListener('click',()=>{
 const b=roll(filter(find('rollClass').value,find('rollMode').value),selected?.id);
 if(b)show(b);
});
find('shareRoll').addEventListener('click',async()=>{
 if(!selected)return;
 const url=new URL(location.href);url.search='';url.hash='roll='+selected.id;
 try{if(navigator.share){await navigator.share({title:'Buildcraft Crew roll',text:selected.title,url:url.href});return}}
 catch(e){if(e.name==='AbortError')return}
 try{await navigator.clipboard.writeText(url.href);find('rollStatus').textContent='Link copied for this exact roll.'}
 catch{find('copyBox').hidden=false;find('copyLink').value=url.href;find('copyLink').focus();find('copyLink').select()}
});
function openShared(){
 const shared=fromHash(location.hash);
 if(shared){show(shared);find('roller').scrollIntoView({block:'start'})}
}
window.addEventListener('hashchange',openShared);
openShared();
