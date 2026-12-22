const kindLabels={project:'Project collection',experience:'Experience',research:'Research archive'};
const placeholders={project:'Selected projects will be added here.',experience:'Internships and experience will be added here.',research:'Research entries will be added here.'};
let currentKind='all',entries=[];
const list=document.getElementById('items');
function render(){
 if(!list)return;list.replaceChildren();
 const kinds=currentKind==='all'?Object.keys(kindLabels):[currentKind];
 kinds.forEach(kind=>{
  const rows=entries.filter(x=>x.kind===kind);
  if(!rows.length){const card=document.createElement('article');card.className='empty';const heading=document.createElement('h3');heading.textContent=kindLabels[kind];const p=document.createElement('p');p.textContent=placeholders[kind];card.append(heading,p);list.append(card);}
  else rows.forEach(x=>{const card=document.createElement('article');card.className='work-card';const type=document.createElement('small');type.textContent=kindLabels[x.kind];const heading=document.createElement('h3');heading.textContent=x.title;const p=document.createElement('p');p.textContent=x.description;card.append(type,heading,p);list.append(card)});
 });
}
document.querySelectorAll('[data-kind]').forEach(button=>button.addEventListener('click',()=>{currentKind=button.dataset.kind;document.querySelectorAll('[data-kind]').forEach(x=>x.setAttribute('aria-pressed',x===button?'true':'false'));render()}));
if(list)fetch('/api/portfolio',{headers:{Accept:'application/json'}}).then(r=>{if(!r.ok)throw Error('Unavailable');return r.json()}).then(r=>{entries=Array.isArray(r.items)?r.items:[];render()}).catch(()=>{});
