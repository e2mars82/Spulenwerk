const $=s=>document.querySelector(s), root=$('#root'), modal=$('#modal')
const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const num=v=>v.toLocaleString('de-DE',{maximumFractionDigits:2})
const wholeGrams=g=>Math.sign(g)*Math.round(Math.abs(g))||0
const formatGrams=g=>num(wholeGrams(g))+' g'
const gram=mg=>mg==null?'unbekannt':formatGrams(mg/1000)
const uid=()=>crypto.getRandomValues(new Uint32Array(4)).join('-')
let rolls=[],trash=[],events=[],catalog,page='Bestand',timer,setup,selected,resolveId
const roll=id=>rolls.find(r=>r.id==id)
const name=r=>r?'#'+r.id+' · '+esc(r.material+' '+r.shade):'Unbekannt'
const low=r=>r.net!=null&&r.net<=r.warn
let brand=''
function spool(color='#35e3b2'){
 const k='s'+uid()
 return `<svg class="spool" viewBox="0 0 240 210" aria-hidden="true">
 <defs><linearGradient id="${k}" x2="0" y2="1"><stop stop-color="#fff" stop-opacity=".48"/><stop offset=".24" stop-color="#fff" stop-opacity="0"/><stop offset=".84" stop-opacity=".48"/><stop offset="1" stop-opacity=".14"/></linearGradient></defs>
 <g transform="rotate(18 120 105)" stroke="#11202d">
 <ellipse cx="153" cy="105" rx="54" ry="91" fill="#192532" stroke-width="7"/>
 <path d="M75 26H156a46 79 0 0 1 0 158H75Z" fill="${color}"/>
 ${Array.from({length:27},(_,i)=>`<path d="M${76+i*3} 26a46 79 0 0 1 0 158" opacity=".23"/>`).join('')}
 <path d="M75 26H156a46 79 0 0 1 0 158H75Z" fill="url(#${k})" stroke="none"/>
 <ellipse cx="83" cy="105" rx="55" ry="91" stroke-width="6" fill="#101925"/>
 <ellipse cx="76" cy="105" rx="55" ry="91" stroke="#667786" stroke-width="2" fill="#293846"/>
 <ellipse cx="76" cy="105" rx="45" ry="76" stroke="${color}" stroke-width="9" stroke-dasharray="54 10" fill="#1b2835"/>
 <ellipse cx="76" cy="105" rx="22" ry="37" fill="#090f18" stroke="#536271" stroke-width="5"/>
 <path d="M182 144 Q213 165 235 116" stroke="${color}" stroke-width="3" fill="none"/></g></svg>`
}
function notice(msg){
 if(modal.open){
  let error=modal.querySelector('.error')
  if(!error){error=document.createElement('p');error.className='error warn';modal.append(error)}
  error.textContent=msg;error.scrollIntoView();return
 }
 clearTimeout(timer);$('#toast').textContent=msg;$('#toast').hidden=false
 timer=setTimeout(()=>$('#toast').hidden=true,5500)
}
async function api(path,body,method='POST',signal){
 const res=await fetch('/api/'+path,body?{method,headers:{'Content-Type':'application/json','X-Filament':'1'},body:JSON.stringify(body)}:{signal})
 if(res.status===401&&path!=='auth'){location.reload();throw Error('Sitzung abgelaufen')}
 if(res.status===204)return null
 const data=await res.json()
 if(!res.ok)throw Error(typeof data.detail==='string'?data.detail:'Bitte Eingaben und Zahlenbereiche prüfen.')
 return data
}
window.addEventListener('unhandledrejection',e=>notice(e.reason.message))
async function start(){
 const status=await api('auth');setup=status.setup
 brand=`<div class="brand"><i></i>Spulenwerk <small>v${esc(status.version)}</small></div>`
 if(status.logged)return refresh()
 root.innerHTML=`<section class="login"><div class="art">${brand}${spool()}<small>FILAMENTVERWALTUNG &nbsp; / &nbsp; LOKAL</small></div>
 <form id="login"><small>${setup?'ERSTEINRICHTUNG':'LOKALER ZUGANG'}</small><h1>${setup?'Willkommen':'Anmelden'}</h1>
 <p>${setup?'Lege ein Passwort mit mindestens 10 Zeichen für deine Filamentverwaltung fest.':'Gib dein Passwort ein, um den Bestand zu öffnen.'}</p>
 <label>Passwort<input type="password" name="password" required minlength="10" maxlength="256" autocomplete="${setup?'new':'current'}-password"></label>
 ${setup?'<label>Passwort wiederholen<input required name="repeat" type="password" autocomplete="new-password"></label>':''}
 <button class="primary">${setup?'Zugang einrichten':'Anmelden'} →</button></form></section>`
}
const btn=(a,t,c='')=>`<button type="button" class="${c}" data-action="${a}">${t}</button>`
const options=arr=>arr.map(x=>`<option>${esc(x)}</option>`).join('')
let revision='',syncTimer,requestId=0,loading=false,renderedPage='',disconnected=false
function scheduleSync(delay=3000){
 clearTimeout(syncTimer)
 if(revision&&!document.hidden&&!loading)syncTimer=setTimeout(()=>refresh(true),delay)
}
document.addEventListener('visibilitychange',()=>scheduleSync(0))
window.addEventListener('online',()=>scheduleSync(0))
async function refresh(background=false){
 if(background&&(loading||document.hidden))return
 clearTimeout(syncTimer)
 const id=++requestId
 loading=true
 const controller=new AbortController()
 const timeout=setTimeout(()=>controller.abort(),10000)
 try{
  const state=await api(background?'state?since='+encodeURIComponent(revision):'state',null,'GET',controller.signal)
  if(id!==requestId)return
  if(disconnected){disconnected=false;notice('Verbindung wiederhergestellt')}
  if(!state)return
  const printerChange=JSON.stringify(printers)!==JSON.stringify(state.printers)
  ;({rolls,trash,events,printers,revision,catalog}=state)
  render(renderedPage===page,printerChange)
  renderedPage=page
  handleTagLink()
 }catch(error){
  if(id!==requestId)return
  if(!background)throw error
  if(!disconnected)notice('Aktualisierung fehlgeschlagen. Neuer Versuch folgt.')
  disconnected=true
 }finally{
  clearTimeout(timeout)
  if(id===requestId){loading=false;scheduleSync()}
 }
}
function materialMenu(id){
 return `<details class="materialMenu" id="${id}"><summary aria-label="Material auswählen"><span>Alle Materialien</span></summary>
 <div role="group" aria-label="Materialien"><button type="button">Alle Materialien</button><div></div></div></details>`
}
function selectedMaterials(menu,items){
 const list=menu.querySelector('div>div')
 const selected=()=>new Set([...list.querySelectorAll('input:checked')].map(box=>box.value))
 const names=[...new Set(items.map(r=>r.material))].sort(collator.compare)
 const signature=JSON.stringify(names)
 if(menu.signature!==signature){
  const keep=selected()
  list.innerHTML=names.map(m=>`<label><input type="checkbox" value="${esc(m)}" ${keep.has(m)?'checked':''}>${esc(m)}</label>`).join('')||'Keine Materialien'
  menu.signature=signature
 }
 const choices=selected()
 menu.querySelector('summary span').textContent=choices.size?[...choices].join(', '):'Alle Materialien'
 menu.querySelector('button').onclick=()=>{
  list.querySelectorAll('input').forEach(box=>box.checked=false)
  menu.dispatchEvent(new Event('input',{bubbles:true}))
  menu.open=false
 }
 return choices
}
function positionMaterials(menu){
 if(!menu.open)return
 const rect=menu.querySelector('summary').getBoundingClientRect(),panel=menu.querySelector('div')
 panel.style.left=Math.max(8,Math.min(rect.left,innerWidth-panel.offsetWidth-8))+'px'
 const below=innerHeight-rect.bottom
 const above=below<190&&rect.top>below
 panel.style.maxHeight=Math.min(300,(above?rect.top:below)-14)+'px'
 panel.style.top=(above?rect.top-panel.offsetHeight-5:rect.bottom+5)+'px'
}
document.addEventListener('toggle',e=>{
 if(e.target.matches('details.materialMenu'))positionMaterials(e.target)
},true)
document.addEventListener('click',e=>{
 for(const menu of document.querySelectorAll('.materialMenu[open]'))if(!menu.contains(e.target))menu.open=false
})
document.addEventListener('keydown',e=>{
 const menu=$('.materialMenu[open]')
 if(menu&&e.key==='Escape'){menu.open=false;menu.querySelector('summary').focus()}
})
for(const evt of ['resize','scroll'])window.addEventListener(evt,()=>{
 const menu=$('.materialMenu[open]')
 if(menu)positionMaterials(menu)
},true)
function bindStockPanels(){
 for(const button of document.querySelectorAll('#stockPanels button')){
  const id=button.getAttribute('aria-controls'),panel=document.getElementById(id)
  const key='spulenwerk.hidden.'+id
  function display(hidden){
   panel.hidden=hidden
   button.setAttribute('aria-expanded',String(!hidden))
  }
  try{display(localStorage.getItem(key)==='1')}catch{display(false)}
  button.onclick=()=>{
   display(!panel.hidden)
   try{localStorage.setItem(key,panel.hidden?'1':'0')}catch{}
  }
 }
}
function menuIcon(name){
 const paths={
  Einstellungen:'M10 2h4l.6 2.5 2 .9 2.3-1.2 2.8 3-1.4 2.2.7 2 2 1v3l-2.6.7-1 1.8.8 2-3.1 2.3-2-1.6-2 .4-.9 2H9l-.7-2.6-2-.9-2.2 1L1.7 17l1.5-2-.5-2-2-1V9l2.7-.7 1-1.7-.9-2.1 3-2.1 2 1.5 1.5-.4Z M15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0',
  Geräte:'M6 8V3h12v5M6 17H3V8h18v9h-3M6 14h12v7H6zM17 11h1',
  Daten:'M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0',
  Spulen:'M7 3a5 9 0 1 0 0 18 5 9 0 1 0 0-18h10a5 9 0 0 1 0 18H7M7 10v4m5-7h7m-6 4h7m-7 4h7',
  Spulentypen:'M12 2 2 7l10 5 10-5zM2 12l10 5 10-5M2 17l10 5 10-5',
  Historie:'M3 5v5h5M3 10a9 9 0 1 1 2 8M12 7v5l4 2',
  Papierkorb:'M3 6h18M9 6V3h6v3m-10 0 1 15h12l1-15M10 10v7m4-7v7',
  Abmelden:'M10 3H4v18h6M10 12h11m-5-5 5 5-5 5'
 }
 return `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`
}
let tabSwipe=null
function swipeBlocked(){
 return modal.open||$('#accountMenu[open],.materialMenu[open]')||!window.getSelection()?.isCollapsed
}
root.addEventListener('touchstart',e=>{
 tabSwipe=null
 if(!['Bestand','AMS'].includes(page)||e.touches.length!==1||swipeBlocked())return
 if(e.target.closest('header,input,select,textarea,button,label,a,summary,[draggable=true],.splitHandle,[role=separator]'))return
 const t=e.touches[0]
 if(t.clientX<16||t.clientX>innerWidth-16)return
 tabSwipe={page,x:t.clientX,y:t.clientY,id:t.identifier,time:e.timeStamp}
},{passive:true})
root.addEventListener('touchmove',e=>{
 if(!tabSwipe)return
 const t=e.touches[0]
 if(e.touches.length!==1||Math.abs(t.clientY-tabSwipe.y)>Math.max(14,Math.abs(t.clientX-tabSwipe.x)*0.65))tabSwipe=null
},{passive:true})
root.addEventListener('touchcancel',()=>{tabSwipe=null},{passive:true})
root.addEventListener('touchend',e=>{
 const start=tabSwipe
 tabSwipe=null
 if(!start||start.page!==page||e.touches.length||e.timeStamp-start.time>750||swipeBlocked())return
 const t=e.changedTouches[0], dx=t.clientX-start.x
 if(t.identifier!==start.id||Math.abs(dx)<Math.max(60,Math.min(innerWidth*.2,110))||Math.abs(dx)<1.6*Math.abs(t.clientY-start.y))return
 const target=dx<0?'AMS':'Bestand'
 if(page!==target)$('header nav [data-action="'+target+'"]')?.click()
},{passive:true})
function navigation(){
 const tabs=['Bestand','AMS']
 const settings=['Geräte','Daten','Spulen','Spulentypen','Historie']
 const links=items=>items.map(t=>btn(t,(items===tabs?'':menuIcon(t))+t,page===t?'active':'')).join('')
 return `<header>${brand}<nav aria-label="Hauptnavigation">${links(tabs)}</nav>
 <details id="accountMenu"><summary class="${tabs.includes(page)?'':'active'}">
 <svg width="18" height="18" viewBox="0 0 20 20" aria-hidden="true"><path stroke="currentColor" stroke-width="2" stroke-linecap="round" d="M2 4h16M2 10h16M2 16h16"/></svg>Menü</summary>
 <div id="accountPanel"><details open><summary>${menuIcon('Einstellungen')}Einstellungen</summary>
 ${links(settings)}</details>
 ${btn('Papierkorb',menuIcon('Papierkorb')+'<span id="trashLabel"></span>')}${btn('logout',menuIcon('Abmelden')+'Abmelden','quiet')}</div></details></header>`
}
document.addEventListener('click',e=>{
 const menu=$('#accountMenu[open]')
 if(menu&&(!menu.contains(e.target)||e.target.closest('button')))menu.open=false
})
document.addEventListener('keydown',e=>{
 const menu=$('#accountMenu[open]')
 if(menu&&e.key==='Escape'){
  menu.open=false
  menu.querySelector('summary').focus()
 }
})
function render(update,printerChange){
 const active=rolls.filter(r=>!r.archived), known=active.filter(r=>r.net!=null)
 const jobs=events.filter(e=>e.kind==='Druck'), pending=events.filter(isPending)
 if(!update){
 picked.clear()
 const stock=page==='Bestand'
  const title=`<div class="row"><h1>${stock?'Filamentbestand':page}</h1>${stock?'<div class="tagActions">'+btn('nfc-scan','NFC scannen','accent')+btn('new','＋ Rolle anlegen','primary')+'</div>':''}</div><div id="issues"></div>`
  root.innerHTML=`<div id="dock">${navigation()}
   ${stock?'<section class="wrap" id="stockTop">'+title+'<div id="stockTools"></div></section>':''}</div>
   <section class="wrap">${stock?'':title}<div id="view"></div></section>`
  window.scrollTo(0,0)
 }
 $('#issues').innerHTML=pending.length?btn('pending',pending.length+' offene Prüffälle anzeigen →','warn'):''
 const view=$('#view')
 $('#trashLabel').textContent='Papierkorb'+(trash.length?' ('+trash.length+')':'')
 const expanded=[...view.querySelectorAll('.event details[open]')].map(el=>el.closest('.event').dataset.event)
 if(page==='Bestand'){
 if(!update){
 $('#stockTools').innerHTML=`<div id="stockPanels">
 <button type="button" aria-controls="summaryStats">Kennzahlen</button>
 <button type="button" aria-controls="stockFilters">Filter<span id="filterCount"></span></button></div>
 <div id="summaryStats"></div>
 <div class="filters" id="stockFilters"><input id="search" type="search" placeholder="Rolle, Farbe, NFC oder Ort suchen …" aria-label="Suche">
 <select id="makerFilter" aria-label="Hersteller"></select>
 ${materialMenu('material')}
 <select id="status" aria-label="Status">${options(['Aktiv','Niedrig','Archiv'])}</select>
 <select id="order" aria-label="Sortierung">${options(['Neueste zuerst','Restmenge ↑','Hersteller A–Z','Hersteller Z–A','Lagerort'])}</select></div>
 <div id="bulk"><label><input type="checkbox" id="pickAll"> Alle Treffer</label>
 <small id="pickCount" aria-live="polite"></small><div id="bulkActions"></div></div>`
 view.innerHTML='<div id="cards"></div><h2>Letzte Drucke</h2><div id="recent"></div>'
 bindSelection($('#cards'))
 bindStockPanels()
 }
 $('#summaryStats').innerHTML=`<div class="stats">${[['Aktive Rollen',active.length],['Nettobestand',gram(known.reduce((s,r)=>s+r.net,0))],['Niedriger Bestand',active.filter(low).length],['Druckaufträge',jobs.length]].map(([t,v])=>`<article>${t}<strong>${v}</strong></article>`).join('')}</div>
 ${known.length<active.length?'<p>Rollen mit unbekanntem Gewicht sind im Nettobestand nicht enthalten.</p>':''}`
 for(const [selector,key,title] of [['#makerFilter','maker','Alle Hersteller']]){
  const field=$(selector),previous=field.value,values=[...new Set(rolls.map(r=>r[key]))].sort(collator.compare)
  if(field.dataset.values!==JSON.stringify(values)){
   field.innerHTML='<option value="">'+title+'</option>'+options(values)
   field.dataset.values=JSON.stringify(values)
   field.value=values.includes(previous)?previous:''
  }
 }
 $('#recent').innerHTML=historyHtml(jobs.slice(0,3))
 $('.filters').oninput=cards; cards()
 }else if(page==='AMS')renderAMS(view,update)
 else if(page==='Historie')view.innerHTML=historyHtml(events)
 else if(page==='Papierkorb'){
  view.innerHTML=trashView()
  visibleRolls=trash
  trimSelection(trash)
  if(trash.length){
   bindSelection(view)
   syncSelection()
  }
 }
 else if(page==='Spulentypen')view.innerHTML=spoolView()
 else if(page==='Geräte'){
   if(!update){
    view.innerHTML='<article id="scaleLink"></article><div id="printers"></div>'
    scalePanel($('#scaleLink'))
   }
   if(!update||printerChange)$('#printers').innerHTML=devicesView()
 }
 else view.innerHTML=`<article><h2>Spulenwerk NFC für Android</h2><p>Version 1.1.0 · Android 8 oder neuer</p><a href="/api/android.apk" download>Android-App herunterladen (APK) ↓</a></article><article><h2>Bestand exportieren</h2><p>Alle Rollen inklusive Archiv. Gewichte in mg, Preise in Cent.</p><a href="/api/export">CSV herunterladen ↓</a></article><article><h2>Vollständige Sicherung</h2><p>Enthält alle Rollen, Buchungen und den Passwortprüfwert. Sicher aufbewahren. Wiederherstellung siehe README.</p><a href="/api/backup">SQLite sichern ↓</a></article>`
 for(const article of view.querySelectorAll('.event')){
  if(expanded.includes(article.dataset.event))article.querySelector('details').open=true
 }
}
const collator=new Intl.Collator('de',{numeric:true,sensitivity:'base'})
const picked=new Map()
let visibleRolls=[],bulkBusy=false
function bindSelection(container){
 $('#pickAll').onchange=e=>{
  picked.clear()
  if(e.target.checked)for(const r of visibleRolls)picked.set(r.id,r.version)
  syncSelection()
 }
 container.onchange=e=>{
  if(!e.target.matches('[data-pick-roll]'))return
  const r=visibleRolls.find(r=>r.id==e.target.dataset.pickRoll)
  if(e.target.checked)picked.set(r.id,r.version)
  else picked.delete(r.id)
  syncSelection()
 }
}
function syncSelection(){
 const all=$('#pickAll'),count=picked.size
 all.disabled=!visibleRolls.length||bulkBusy
 all.checked=count>0&&count===visibleRolls.length
 all.indeterminate=count>0&&!all.checked
 $('#pickCount').textContent=count+' von '+visibleRolls.length+' ausgewählt'
 const inTrash=page==='Papierkorb'
 const archived=$('#status')?.value==='Archiv'
 if(inTrash)$('#emptyTrash').hidden=!!count
 $('#bulkActions').innerHTML=count&&inTrash?
  btn('trashBulk:restore','Wiederherstellen','accent')+btn('trashBulk:purge','Endgültig löschen','danger')+
  btn('bulk:clear','Auswahl aufheben','quiet'):count?
  btn(archived?'bulk:activate':'bulk:archive',archived?'Aktivieren':'Archivieren','accent')+
  btn('bulk:discard','Löschen','danger')+btn('bulk:clear','Auswahl aufheben','quiet'):''
 for(const box of document.querySelectorAll('[data-pick-roll]')){
  box.checked=picked.has(Number(box.dataset.pickRoll))
  box.disabled=bulkBusy
  box.closest('.card').classList.toggle('picked',box.checked)
 }
 for(const button of document.querySelectorAll('#bulkActions button'))button.disabled=bulkBusy
}
async function bulkAction(action){
 if(bulkBusy||!picked.size)return
 if(action==='clear'){picked.clear();syncSelection();return}
 const items=Array.from(picked,([id,version])=>({id,version}))
 const subject=items.length===1?'Eine Spule':items.length+' Spulen'
 const question={archive:'archivieren?',activate:'wieder aktivieren?',discard:'in den Papierkorb verschieben? Die Tag-IDs werden sofort frei.'}
 if(!confirm(subject+' '+question[action]))return
 bulkBusy=true
 syncSelection()
 try{
  await api('rolls/bulk',{action,items})
  picked.clear()
  notice(subject+' '+({archive:'archiviert',activate:'aktiviert',discard:'in den Papierkorb verschoben'})[action]+'.')
 }finally{
  bulkBusy=false
  await refresh()
 }
}
function trimSelection(list){
 const versions=new Map(list.map(r=>[r.id,r.version]))
 for(const [id,v] of picked)if(versions.get(id)!==v)picked.delete(id)
}
function cards(){
 const q=$('#search').value.toLowerCase(),m=selectedMaterials($('#material'),rolls),s=$('#status').selectedIndex,o=$('#order').selectedIndex
 const maker=$('#makerFilter').value
 const filters=[q,m.size,s,maker].filter(Boolean).length
 $('#filterCount').textContent=filters?' · '+filters+' aktiv':''
 const list=rolls.filter(r=>!!r.archived===(s===2)&&(s!==1||low(r))&&(!m.size||m.has(r.material))&&(!maker||maker===r.maker)&&('#'+r.id+' '+[r.material,r.maker,r.shade,r.nfc,r.location,r.color].join(' ')).toLowerCase().includes(q))
 if(o===1)list.sort((a,b)=>(a.net??Infinity)-(b.net??Infinity))
 if(o===2||o===3)list.sort((a,b)=>(o===2?1:-1)*collator.compare(a.maker,b.maker))
 if(o===4)list.sort((a,b)=>collator.compare(a.location,b.location))
 visibleRolls=list
 trimSelection(list)
 $('#cards').innerHTML=list.length?list.map(r=>{
 const pct=r.initial&&r.net!=null?Math.round(100*r.net/r.initial):null
 return `<article class="card"><div class="row"><label class="pickRoll"><input type="checkbox" data-pick-roll="${r.id}" aria-label="Spule #${r.id} auswählen"><small>${esc(r.maker)} · #${r.id}</small></label>${low(r)?'<b class="warn">Niedrig</b>':''}</div>
 <div class="info">${rollPicture(r)}<div><h2>${esc(r.material)}</h2>${esc(r.shade||r.color)}<p>${esc(r.location||'Kein Lagerort')}</p></div></div>
 <div class="row"><strong>${gram(r.net)}</strong>${pct==null?'':pct+' %'}</div><div class="bar"><div style="background:${r.color};width:${Math.min(100,pct??0)}%"></div></div>
 <div class="roll-actions">${btn('detail:'+r.id,'Details')+btn('edit:'+r.id,'Bearbeiten')+(!r.archived?btn('use:'+r.id,'Verbrauch buchen','accent'):'')}</div></article>`
 }).join(''):`<article class="empty">${spool()}<h2>${rolls.length?'Keine passenden Rollen':'Deine erste Rolle'}</h2><p>${rolls.length?'Ändere die Filter oder den Suchbegriff.':'Lege eine Rolle an, um Gewicht und Verbrauch zu verfolgen.'}</p>${rolls.length?'':btn('new','＋ Rolle anlegen','primary')}</article>`
 syncSelection()
}
const isPending=e=>e.issue&&!e.resolved&&e.review!=='skip'
function reviewActions(e){
 if(e.resolved)return e.review==='close'?' · Ohne Buchung abgeschlossen':' · Geprüft'
 const id=encodeURIComponent(e.id),later=e.review==='skip'
 return `${later?' · Zurückgestellt':''}<br>${btn('resolve:'+id,'Prüfen','accent')}
 ${later?btn('resume:'+id,'Zurück zu offenen Fällen'):btn('skip:'+id,'Überspringen')}
 ${btn('closeCase:'+id,'Ohne Buchung abschließen')}`
}
function pendingCases(){
 const list=events.filter(isPending)
 if(!list.length)return modal.close()
 show('Offene Prüffälle',`<div id="pendingCases">${historyHtml(list)}</div>`)
}
async function reviewCase(action,id){
 const queue=modal.open&&$('#pendingCases')
 if(action==='closeCase'&&!confirm('Prüffall endgültig ohne Buchung abschließen? Der Bestand bleibt unverändert.'))return
 await api('events/review',{id:decodeURIComponent(id),action:action==='closeCase'?'close':action})
 if(modal.open)modal.close()
 await refresh()
 if(queue&&events.some(isPending))pendingCases()
 else notice(action==='skip'?'Zurückgestellt. Unter Historie erneut prüfbar.':action==='resume'?'Prüffall wieder offen':'Ohne Buchung abgeschlossen')
}
function historyHtml(list){
 return list.map(e=>`<article class="event" data-event="${esc(e.id)}"><small>${new Date(e.stamp.replace(' ','T')+'Z').toLocaleString('de-DE')} · ${e.kind} ${e.kind==='Druck'?'· '+esc(e.payload.source||'Simulation')+' · '+esc(e.result):''}</small>
 <h3>${esc(e.title)}</h3>${e.issue?`<p class="warn">${esc(e.issue)} ${reviewActions(e)}</p>`:''}
 ${e.lines.map(l=>`<p>${roll(l.roll)?name(roll(l.roll)):'#'+l.roll+' (Papierkorb)'} · ${esc(e.payload.lines?.find(x=>x.roll===l.roll)?.slot)} ${l.delta==null?'':gram(l.delta)+' → '}${gram(l.balance)} ${e.kind==='Druck'?'(geschätzt)':''} ${l.cost==null?'':'· '+num(l.cost/100)+' €'} ${!roll(l.roll)||roll(l.roll).archived?'':btn('correct:'+l.roll,'Korrektur','quiet')}</p>`).join('')}
 <details><summary>Ereignis-ID</summary>${esc(e.id)} ${e.issue?esc(JSON.stringify(e.payload.lines)):''} ${esc(e.payload.resolves)}</details></article>`).join('')||'<p>Noch keine Einträge.</p>'
}
function show(title,html,form='',submit='Speichern'){
 modal.innerHTML=`<div class="row"><h2>${title}</h2>${btn('close','Schließen')}</div>${form?`<form id="${form}">${html}<button class="primary">${submit}</button></form>`:html}`
 if(!modal.open)modal.showModal()
 modal.scrollTop=0
}
function field(key,title,v='',type='text',attrs=''){
 const step=key==='diameter'?'0.001':key==='price'?'0.01':'1'
 return `<label>${title}<input name="${key}" type="${type}" value="${esc(v)}" ${type==='number'?'min="0" step="'+step+'"':''} ${attrs}></label>`
}
const units={initial:1000,net:1000,tare:1000,warn:1000,price:100}
// Preserve the measured milligrams when only unrelated fields were edited.
function readMass(input){
 if(input.value==='')return null
 const mg=input.originalMg
 return mg!=null&&Number(input.value)===wholeGrams(mg/1000)?mg:Number(input.value)*1000
}
function spoolView(){
 return `<div class="row"><p>Die Waagen übernehmen die Liste beim nächsten Abgleich.</p>${btn('spool-new','＋ Spulentyp anlegen','primary')}</div>
 <div class="grid">${catalog.spools.map(t=>`<article><small>Leergewicht · ${gram(t.tare)}</small>
 <h2>${esc(t.name)}</h2><p>${t.used} ${t.used===1?'zugeordnete Rolle':'zugeordnete Rollen'} inkl. Archiv</p>
 ${btn('spool-edit:'+t.id,'Bearbeiten')}${!t.used&&catalog.spools.length>1?btn('spool-delete:'+t.id,'Löschen','quiet'):''}</article>`).join('')}</div>`
}
async function spoolAction(action,id){
 const t=catalog.spools.find(s=>s.id==id)
 if(action==='spool-delete'){
  if(!confirm('Spulentyp „'+t.name+'“ vom Server und aus der Waagenauswahl entfernen?'))return
  await api('spools/'+id+'?version='+t.version,{},'DELETE')
  await refresh();notice('Spulentyp entfernt');return
 }
 show(t?'Spulentyp bearbeiten':'Spulentyp anlegen',
  field('name','Name',t?.name,'text','required maxlength="120"')+
  field('tare','Leergewicht (g)',t?wholeGrams(t.tare/1000):'','number','required max="1000000"')+
  (t?.used?'<p>Rollen mit dem bisherigen Standardgewicht übernehmen das neue Leergewicht. Individuelle Abweichungen und Nettobestände bleiben erhalten.</p>':''),'spoolEditor')
 if(t){$('#spoolEditor').dataset.id=t.id;$('#spoolEditor').dataset.version=t.version;$('#spoolEditor').elements.tare.originalMg=t.tare}
}
function setupChoice(input,entries){
 const key=input.name,current=input.value
 const select=document.createElement('select')
 const values=[...entries]
 if(current&&!values.includes(current))values.push(current)
 values.sort((a,b)=>a.localeCompare(b,'de',{numeric:true}))
 const customOption=new Option('＋ Neu eingeben','')
 select.add(customOption)
 for(const value of values)select.add(new Option(value,value))
 if(!current&&entries.length)select.insertBefore(new Option('Bitte auswählen',''),select.firstChild)
 select.selectedIndex=current?Array.from(select.options).findIndex(o=>o.value===current):0
 input.before(select)
 input.maxLength=120
 input.placeholder=key==='maker'?'Hersteller eingeben':'Material eingeben'
 const update=()=>{
  const custom=select.selectedOptions[0]===customOption
  input.hidden=input.disabled=!custom
  input.name=custom?key:''
  select.name=custom?'':key
  select.required=!custom
 }
 select.onchange=()=>{update();if(!input.hidden){input.focus();input.select()}}
 update()
}
function trashView(){
 if(!trash.length)return '<article class="empty">Der Papierkorb ist leer.</article>'
 return `<div id="bulk" class="trashBar"><label><input type="checkbox" id="pickAll"> Alle auswählen</label>
 <small id="pickCount" aria-live="polite"></small><div id="bulkActions"></div><span id="emptyTrash">${btn('purge','Papierkorb leeren','danger')}</span></div>
 <div class="grid">${trash.map(t=>`<article class="card"><label class="pickRoll"><input type="checkbox" data-pick-roll="${t.id}" aria-label="Spule #${t.id} auswählen"><small>Gelöscht am ${new Date(t.removed.replace(' ','T')+'Z').toLocaleString('de-DE')}</small></label>
 <h3>${name(t)}</h3><p>${esc(t.maker)} · ${gram(t.net)} · ${t.archived?'Archiv':'Bestand'}</p>
 ${t.tag?'<p>Tag-ID '+esc(t.tag)+(t.taken?' · bereits neu vergeben':'')+'</p>':''}
 ${btn('restore:'+t.id,t.taken?'Ohne Tag wiederherstellen':'Wiederherstellen','accent')}
 ${btn('purge:'+t.id,'Endgültig löschen','danger')}</article>`).join('')}</div>`
}
async function trashBulk(action){
 if(!picked.size||bulkBusy)return
 const items=trash.filter(t=>picked.has(t.id)),ids=items.map(t=>t.id)
 const used=new Set(),without_tag=[]
 const subject=ids.length===1?'Eine Spule':ids.length+' Spulen'
 let question=subject+' endgültig löschen? Die zugehörigen Buchungen und Fotos werden unwiderruflich entfernt.'
 if(action==='restore'){
  for(const t of items){
   if(t.tag&&(t.taken||used.has(t.tag)))without_tag.push(t.id)
   if(t.tag)used.add(t.tag)
  }
  question=subject+' im bisherigen Bestand oder Archiv wiederherstellen?'
  if(without_tag.length)question+='\n\nBereits vergebene oder mehrfach ausgewählte Tag-IDs. Ohne Tag zurückkehren werden #'+without_tag.join(', #')+'.'
 }
 if(!confirm(question))return
 bulkBusy=true
 syncSelection()
 try{
  await api('trash/bulk',{action,ids,revision,without_tag})
  picked.clear()
  notice(subject+(action==='restore'?' wiederhergestellt.':' endgültig gelöscht.'))
 }finally{
  bulkBusy=false
  await refresh()
 }
}
async function trashAction(action,id,button){
 const t=trash.find(item=>item.id==id)
 if(action==='discard'){
  if(!confirm('Spule #'+id+' in den Papierkorb verschieben? Die Tag-ID wird sofort frei.'))return
  await api('rolls/'+id+'?version='+button.dataset.version,{},'DELETE')
  modal.close()
  notice('Spule im Papierkorb. Dort kannst du sie wiederherstellen.')
 }else if(action==='restore'){
  await api('trash/'+id+'/restore?version='+t.version+'&without_tag='+Boolean(t.taken),{})
  notice('Spule im '+(t.archived?'Archiv':'Bestand')+' wiederhergestellt'+(t.taken?' (ohne Tag).':'.'))
 }else{
  const target=id?'Spule #'+id:'Gesamten Papierkorb ('+trash.length+')'
  if(!confirm(target+' endgültig löschen? Die zugehörigen Buchungen werden entfernt. Das lässt sich nicht rückgängig machen.'))return
  await api('trash?revision='+revision+(id?'&rid='+id:''),{},'DELETE')
  notice(id?'Spule endgültig gelöscht.':'Papierkorb geleert.')
 }
 await refresh()
}
function photoUrl(r,pid,small=false){
 return '/api/rolls/'+r.id+'/photos/'+pid+(small?'?small=true':'')
}
function rollPicture(r){
 return r?.photos?.length?'<img loading="lazy" class="rollPhoto" alt="Spulenfoto" src="'+photoUrl(r,r.photos[0],true)+'">':spool(r?.color)
}
function photoPanel(r,editing=false){
 const ids=r?.photos||[]
 const gallery=ids.length&&!editing?`<img class="fullPhoto" src="${photoUrl(r,ids[0])}" alt="Spulenfoto">
 <div class="thumbnails">${ids.map((id,i)=>`<button type="button" data-image="${id}" aria-label="Foto ${i+1}" aria-pressed="${!i}"><img src="${photoUrl(r,id,true)}" alt=""></button>`).join('')}</div>`:
 (r?rollPicture(r):'')
 return `<section class="photoPanel">${gallery}
 <canvas hidden></canvas><div class="photoButtons">
 ${ids.length<10?`<button type="button" data-pick="camera">Foto aufnehmen</button><button type="button" data-pick="library">Bild auswählen</button>
 <input hidden type="file" accept="image/*" capture="environment" class="camera"><input hidden type="file" accept="image/*" class="library">`:'<small>10 von 10 Fotos</small>'}
 ${editing?'<button type="button" hidden class="cancelPhoto">Auswahl entfernen</button>':ids.length?'<button type="button" class="danger removePhoto">Foto löschen</button>':''}
 </div><small role="status"></small></section>`
}
function bindPhotos(r,form=null){
 const panel=modal.querySelector('.photoPanel')
 const status=panel.querySelector('[role=status]'),canvas=panel.querySelector('canvas')
 let pid=r?.photos?.[0]
 for(const b of panel.querySelectorAll('[data-image]'))b.onclick=()=>{
  pid=Number(b.dataset.image)
  panel.querySelector('.fullPhoto').src=photoUrl(r,pid)
  for(const item of panel.querySelectorAll('[data-image]'))item.setAttribute('aria-pressed',String(item===b))
 }
 async function update(data){
  if(data)await api('rolls/'+r.id+'/photos',{photo:data})
  else await api('rolls/'+r.id+'/photos/'+pid,{},'DELETE')
  await refresh()
  if(panel.isConnected&&modal.open&&roll(r.id))rollDetails(roll(r.id))
 }
 const remove=panel.querySelector('.removePhoto')
 if(remove)remove.onclick=async()=>{
  if(confirm('Dieses Foto endgültig löschen?'))await update(null)
 }
 const cancel=panel.querySelector('.cancelPhoto')
 if(cancel)cancel.onclick=()=>{
  form.pendingPhoto=null
  canvas.hidden=cancel.hidden=true
  status.textContent=''
 }
 for(const btn of panel.querySelectorAll('[data-pick]')){
  const input=panel.querySelector('.'+btn.dataset.pick)
  btn.onclick=()=>input.click()
  input.onchange=async()=>{
   const file=input.files[0]
   if(!file)return
   input.value=''
   const controls=[...panel.querySelectorAll('button')]
   if(form)controls.push(form.querySelector('button.primary'))
   controls.forEach(b=>b.disabled=true)
   status.textContent='Foto wird vorbereitet …'
   try{
    if(file.size>32*1024*1024)throw Error('Das Original darf höchstens 32 MB groß sein.')
    const bitmap=await createImageBitmap(file).catch(()=>{throw Error('Foto nicht lesbar. Bitte JPEG oder PNG auswählen.')})
    const scale=Math.min(1,1600/Math.max(bitmap.width,bitmap.height))
    canvas.width=Math.max(1,Math.round(bitmap.width*scale))
    canvas.height=Math.max(1,Math.round(bitmap.height*scale))
    canvas.getContext('2d').drawImage(bitmap,0,0,canvas.width,canvas.height)
    bitmap.close()
    if(!panel.isConnected||!modal.open)return
    const data=canvas.toDataURL('image/jpeg',0.85).split(',')[1]
    if(!data||data.length>4000000)throw Error('Bitte ein kleineres Foto auswählen.')
    canvas.hidden=false
    if(form){
     form.pendingPhoto=data
     cancel.hidden=false
     status.textContent='Das Bild wird mit der Spule gespeichert.'
    }else{
     status.textContent='Foto wird gespeichert …'
     await update(data)
    }
   }catch(error){status.textContent=error.message}
   finally{controls.forEach(b=>b.disabled=false)}
  }
 }
}
function rollDetails(r){
 const id=r.id
 show(name(r),`${photoPanel(r)}<p>${esc(r.maker)} · ${gram(r.net)} / ${gram(r.initial)} · ${esc(r.nfc)} </p><p>${esc(r.notes)}</p>${(r.nfc?btn('nfc-link:'+id,'Handy-Link'):'')+btn('edit:'+id,'Bearbeiten')+btn('archive:'+id,r.archived?'Aktivieren':'Archivieren')+(r.archived?'':btn('correct:'+id,'Korrektur'))}<button type="button" class="danger" data-action="discard:${id}" data-version="${r.version}">🗑 Spule löschen</button><h2>Historie</h2>${historyHtml(events.filter(e=>e.lines.some(l=>l.roll===r.id)||e.payload.lines?.some(l=>l.roll===r.id)))}`)
 bindPhotos(r)
}
function editor(r){
 selected=r
 const f=(k,t,def='',type='text',attr='')=>{
  let value=r?r[k]:def
  if(r&&value!=null&&units[k])value=units[k]===1000?wholeGrams(value/1000):value/units[k]
  return field(k,t,value,type,attr)
 }
 show(r?'Rolle bearbeiten':'Neue Rolle',`${photoPanel(r,true)}<div class="grid">
 ${f('maker','Hersteller *','','text','required')+f('material','Material *','PLA','text','required')+f('shade','Farbname')+f('color','Farbe (HEX)','#36d3ae','color')+f('diameter','Durchmesser (mm) *',1.75,'number','required')+f('nfc','NFC-Kennung')+f('initial','Originalfüllung (g)','','number')+(r?'':f('net','Aktueller Rest (g)','','number'))+f('spool','Spulentyp')+f('tare','Leergewicht (g)','','number')+f('warn','Warnschwelle (g) *',100,'number','required')+f('location','Lagerort')+f('price','Kaufpreis (€)','','number')+f('bought','Kaufdatum','','date')}
 </div><label>Notizen<textarea name="notes">${esc(r?.notes)}</textarea></label><p>Leere Gewichte bleiben unbekannt. ${r?'Restbestand über Korrektur ändern.':''}</p>`,'editor')
 const form=$('#editor')
 if(r)for(const k of ['initial','tare','warn'])form.elements[k].originalMg=r[k]
 bindPhotos(r,form)
 form.elements.nfc.placeholder='Tag-ID oder UID-…'
 setupChoice(form.elements.maker,catalog.makers)
 setupChoice(form.elements.material,catalog.materials)
 const types=catalog.spools,select=document.createElement('select')
 select.name='spool'
 select.add(new Option('Ohne Zuordnung',''))
 for(const t of types)select.add(new Option(t.name+' · '+gram(t.tare),t.name))
 select.value=r?.spool||''
 form.elements.spool.replaceWith(select)
 select.onchange=()=>{
  const type=types.find(t=>t.name===select.value)
  if(type){
   form.elements.tare.originalMg=type.tare
   form.elements.tare.value=wholeGrams(type.tare/1000)
  }
 }
}
function picker(id){
 return `<label>Rolle<select name="roll"><option value="">Nicht zugeordnet</option>${rolls.filter(r=>!r.archived).map(r=>`<option value="${r.id}" ${r.id==id?'selected':''}>${name(r)} · ${esc(r.nfc)} · ${gram(r.net)}</option>`).join('')}</select></label>`
}
function booking(a,id){
 selected=roll(id)
 resolveId=a==='resolve'?decodeURIComponent(id):null
 const title=a==='use'?'Verbrauch':'Korrektur'
 show(title,field('title','Bezeichnung / Grund',title,'text','required')+
 (resolveId?'<p>Prüfe alle betroffenen Rollen. Korrigiere weitere Rollen einzeln in der Historie. Diese Buchung schließt den Prüffall.</p>':'')+picker(selected?.id)+
 field('amount',a==='use'?'Verbrauch (g)':'Neuer Nettobestand (g)','','number','required'),'booking','Verbindlich buchen')
 $('#booking').dataset.kind=title
 $('#booking').dataset.key=uid()
}
document.addEventListener('click',async e=>{
 const button=e.target.closest('[data-action]');if(!button)return
 const [a,id]=button.dataset.action.split(':'),r=roll(id)
 if(a==='bulk')return bulkAction(id)
 if(a==='trashBulk')return trashBulk(id)
 if(['discard','restore','purge'].includes(a))return trashAction(a,id,button)
 if(a.startsWith('printer-'))return printerAction(a,id,button)
 if(a.startsWith('spool-'))return spoolAction(a,id)
 if(a==='close')modal.close()
 else if(a==='logout'){await api('logout',{});location.reload()}
 else if(a==='new'||a==='edit')editor(r)
 else if(a==='stock-roll'){
  page='Bestand'
  await refresh()
  if(page!=='Bestand')return
  const current=roll(id)
  if(!current)return notice('Spule nicht mehr vorhanden.')
  if(current.archived){$('#status').value='Archiv';cards()}
  rollDetails(current)
 }
 else if(a==='detail')rollDetails(r)
 else if(a==='nfc-scan')nfcMenu()
 else if(a==='nfc-link')nfcMenu(r.nfc)
 else if(a==='archive'){
 const {id:rid,net,product,photos,...data}=r;data.archived=!r.archived
 await api('rolls/'+rid,data,'PUT');modal.close();await refresh()
 }else if(['use','correct','resolve'].includes(a))booking(a,id)
 else if(a==='pending')pendingCases()
 else if(['skip','resume','closeCase'].includes(a))await reviewCase(a,id)
 else{page=a==='Spulen'?'Bestand':a;await refresh()}
})
document.addEventListener('submit',async e=>{
 e.preventDefault()
 const form=e.target,fd=new FormData(form),d=Object.fromEntries(fd)
 const button=form.querySelector('button.primary');button.disabled=true
 try{
 if(form.id==='login'){
 if(setup&&d.password!==d.repeat)return notice('Passwörter stimmen nicht überein.')
 await api('auth',{setup,password:d.password})
 }else if(form.id==='spoolEditor'){
 const {id,version}=form.dataset
 const data={name:d.name,tare:readMass(form.elements.tare)}
 if(id)data.version=Number(version)
 await api(id?'spools/'+id:'spools',data,id?'PUT':'POST')
 modal.close();notice('Spulentyp gespeichert')
 }else if(form.id==='editor'){
 for(const [k,v] of Object.entries(units))if(k in d)d[k]=v===1000?readMass(form.elements[k]):d[k]===''?null:Math.round(Number(d[k])*v)
 d.bought=d.bought||null
 if(form.pendingPhoto)d.photo=form.pendingPhoto
 if(selected){d.version=selected.version;d.archived=!!selected.archived}
 await api(selected?'rolls/'+selected.id:'rolls',d,selected?'PUT':'POST')
 modal.close();notice('Rolle gespeichert')
 }else{
 const kind=form.dataset.kind
 if(!d.roll)return notice('Wähle eine Rolle.')
 const lines=[{roll:Number(d.roll),amount:Math.round(Number(d.amount)*1000)}]
 const res=await api('events',{id:form.dataset.key,kind,title:d.title,lines,resolves:resolveId})
 modal.close();notice(res.issue|| (res.duplicate?'Bereits gebucht':'Buchung gespeichert'))
 }
 modal.close();await refresh()
 }finally{button.disabled=false}
})
start()
