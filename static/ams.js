let amsSelected=null,amsDrag=null,amsSaving=false
function amsColor(value){
 return /^#[a-f\d]{6}$/i.test(value)?value:''
}
function amsInk(hex){
 if(!hex)return 'var(--text)'
 const rgb=hex.slice(1).match(/../g).map(s=>parseInt(s,16)/255)
 const [r,g,b]=rgb.map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4)
 return .2126*r+.7152*g+.0722*b>.18?'#101820':'#fff'
}
function amsSlot(p,key,report){
 const id=p.mapping.slots?.[key],sp=roll(id),tray=report.slots?.[key]
 const color=amsColor(tray?.color)||amsColor(sp?.color)
 const [unit,index]=key.split(':').map(Number)
 const label=unit>=128?'HT '+(unit-127):key.includes(':')?'Fach '+(index+1):slotLabel(key)
 const material=tray?.material||sp?.material||'–'
 const locked=p.printing||p.mapping.grams?.[key]
 const info=id?`#${id} ${sp&&!sp.archived?sp.shade:'prüfen'}`:'Zuordnen'
 return `<button type="button" class="amsSlot" data-key="${key}" data-printer="${p.id}" data-version="${p.map_version}" ${locked?'disabled':''}
 title="${esc(slotLabel(key)+' · '+slotDetails(tray)+' · '+info)}">
 <span class="amsTile ${color?'':'blank'}" style="background-color:${color||'var(--bg)'};color:${amsInk(color)}">
 <b>${esc(material)}</b>
 <svg viewBox="0 0 24 24" width="17" height="17" fill="currentColor" aria-hidden="true"><path d="M4 13.8V18h4.2L20 6.2 15.8 2zM3 21h18v2H3z"/></svg></span>
 <b>${report.current===key?'● ':''}${label}</b>
 <span>${sp?`<i style="background:${amsColor(sp.color)}"></i>`:''}${esc(info)}</span>
 ${p.mapping.grams?.[key]?'<small>Plan · '+p.mapping.grams[key]+' g</small>':''}</button>`
}
function amsPrinter(p,failed){
 const live=p.monitor?liveReports[p.id]:null
 const report=(p.monitor?live?.report:p.report)||{}
 if(!p.monitor&&['PREPARE','RUNNING','PAUSE','PAUSED'].includes(report.gcode_state))p={...p,printing:true}
 const groups=new Map()
 for(const key of printerSlotKeys(p,report.slots||{})){
  const group=Number(key.split(':')[0])>=128?'AMS HT':key.includes(':')?slotLabel(key).split(' · ')[0]:'Externe Spulen'
  if(!groups.has(group))groups.set(group,[])
  groups.get(group).push(amsSlot(p,key,report))
 }
 const status=p.monitor?(failed?'Abruf fehlgeschlagen':live?.online?'Live':'Offline'):(p.error?'Abruf fehlgeschlagen':p.checked?'Letzter Abruf':'Manuell')
 return `<article><div class="row"><small>${esc(p.model)} · ${esc(p.feed)}</small><small>${status}</small></div>
 <h2>${esc(p.name)}</h2>${p.printing?'<p>Druck läuft · Zuordnung gesperrt</p>':''}
 ${[...groups].map(([label,slots])=>`<section class="amsUnit"><h3>${label}</h3><div>${slots.join('')}</div></section>`).join('')}
 ${p.printing?'':btn('printer-map:'+p.id,'Spulen zuordnen')}${p.monitor?'':btn('printer-status:'+p.id,'Status abrufen')}</article>`
}
function paintAMS(failed=false){
 const board=$('#amsBoard')
 if(!board||amsDrag)return
 const html=printers.map(p=>amsPrinter(p,failed)).join('')||'<article><p>Noch kein Drucker eingerichtet.</p>'+btn('printer-new','＋ Drucker einrichten','primary')+'</article>'
 if(board.lastHtml!==html){
  board.innerHTML=html
  board.lastHtml=html
 }
}
function amsInventory(){
 const list=$('#amsList')
 if(!list||amsDrag)return
 const query=$('#amsSearch').value.toLowerCase().trim()
 const used=new Map()
 for(const p of printers)for(const [key,id] of Object.entries(p.mapping.slots||{}))used.set(id,p.name+' · '+slotLabel(key))
 const items=rolls.filter(r=>!r.archived&&`#${r.id} ${r.maker} ${r.material} ${r.shade} ${r.nfc||''} ${r.location||''}`.toLowerCase().includes(query))
 if(!items.some(r=>r.id===amsSelected))amsSelected=null
 const html=items.map(r=>`<button class="amsRoll" draggable="true" data-roll="${r.id}" aria-pressed="${amsSelected===r.id}">
 <i style="--filament:${amsColor(r.color)||'var(--muted)'}"></i><span>${esc(r.material+' '+r.shade)}
 <small>#${r.id} · ${esc(r.maker)} · ${gram(r.net)}</small>${used.has(r.id)?`<small>${esc(used.get(r.id))}</small>`:''}</span></button>`).join('')||'<p>Keine passende aktive Spule.</p>'
 if(list.lastHtml!==html){
  list.innerHTML=html
  list.lastHtml=html
 }
}
async function assignAMS(p,key,id,dialog=false,nfc=null){
 if(amsSaving)return
 const old=p.mapping.slots?.[key]
 if(!dialog&&old&&old!==id&&!confirm(`Spule #${old} in ${p.name} · ${slotLabel(key)} durch #${id} ersetzen?`))return
 amsSaving=true
 try{
  const activeDialog=dialog?$('#amsSave'):null
  const result=await api('printers/'+p.id+'/slot',{revision:p.map_version,slot:key,roll:id,nfc},'PUT')
  amsSelected=null
  if(activeDialog?.isConnected)modal.close()
  await refresh()
  notice(nfc?'Spule #'+result.roll+' · '+p.name+' · '+slotLabel(key):id?'Spule zugeordnet':'Zuordnung gelöst')
 }catch(error){notice(error.message)}
 finally{amsSaving=false}
}
function amsTarget(button,id){
 if(!button||button.disabled)return
 const p=printers.find(p=>p.id==button.dataset.printer),key=button.dataset.key
 if(!p)return
 if(p.map_version!=button.dataset.version)return notice('Zuordnung geändert. Bitte erneut auswählen.')
 if(id)return assignAMS(p,key,id)
 amsPicker(p,key)
}
function amsPicker(p,key){
 const old=p.mapping.slots?.[key]
 const tray=(p.monitor?liveReports[p.id]?.report:p.report)?.slots?.[key]
 const items=rolls.filter(r=>!r.archived)
 const shade=r=>r.shade||r.color
 const choices=values=>options([...new Set(values)].sort(collator.compare))
 show(esc(p.name+' · '+slotLabel(key)),`<div id="amsNfc"><strong>NFC-Tag scannen</strong>
 <p>In der Android-App den Tag ans Handy halten. Die Spule wird sofort zugeordnet${old?' und ersetzt #'+old:''}.</p>
 ${!navigator.userAgent.includes('SpulenwerkNFC/')&&canScan()?'<button id="amsRead">Im Browser scannen</button>':''}</div>
 <div id="amsPicker">
 <section id="amsStock"><h3>Bestand</h3>
 <label>Hersteller<select id="amsMaker"><option value="">Alle Hersteller</option>${choices(items.map(r=>r.maker))}</select></label>
 <label>Farbe<select id="amsShade"></select></label>
 <div id="amsMatches"></div></section>
 <section><h3>${slotLabel(key)}</h3>
 <label>Spule<select id="amsChoice"></select></label>
 <div id="amsDrop"></div>
 <button class="primary" id="amsSave">Speichern</button>
 ${old?'<button id="amsClear">Zuordnung lösen</button>':''}</section></div>
 <p class="amsHint">Spule zum Fach ziehen oder auswählen und speichern. Zum Lösen die zugeordnete Spule zurück in den Bestand ziehen.</p>`)
 bindAmsTag(id=>assignAMS(p,key,null,true,id))
 const maker=$('#amsMaker'),color=$('#amsShade'),select=$('#amsChoice')
 const stock=$('#amsStock'),matches=$('#amsMatches'),drop=$('#amsDrop'),save=$('#amsSave')
 function swatch(r){
  return `<i style="--filament:${amsColor(r.color)||'var(--muted)'}"></i>`
 }
 function preview(){
  const r=roll(select.value)
  save.disabled=!r
  drop.innerHTML=r?`<div class="amsMini" draggable="${r.id===old}">${swatch(r)}<b>${name(r)}</b><span>${esc(r.maker)} · ${gram(r.net)}</span></div>`:'Spule hier ablegen'
  if(old){
   const current=roll(old)
   drop.insertAdjacentHTML('beforeend',`<div id="amsAssigned" draggable="true" title="Zurück in den Bestand ziehen">↤ Belegt · #${old} ${esc(current?.material)}</div>`)
  }
  if(tray?.material||tray?.color)drop.insertAdjacentHTML('beforeend',`<small class="amsReported">${amsColor(tray.color)?swatch(tray):''}Gemeldet · ${esc(tray.material||tray.color)}</small>`)
  for(const item of matches.children)item.setAttribute('aria-pressed',String(item.dataset.id===select.value))
 }
 function filter(){
  const before=select.value||String(old||'')
  const byMaker=items.filter(r=>!maker.value||maker.value===r.maker)
  const previous=color.value
  color.innerHTML='<option value="">Alle Farben</option>'+choices(byMaker.map(shade))
  if(byMaker.some(r=>shade(r)===previous))color.value=previous
  const filtered=byMaker.filter(r=>!color.value||shade(r)===color.value)
  select.innerHTML=filtered.length?'<option value="">Spule wählen</option>'+filtered.map(r=>`<option value="${r.id}">${name(r)} · ${esc(r.maker)} · ${gram(r.net)}</option>`).join(''):'<option value="">Keine Treffer</option>'
  if(filtered.some(r=>r.id==before))select.value=before
  matches.innerHTML=filtered.map(r=>`<button draggable="true" data-id="${r.id}">${swatch(r)}<span>${name(r)}<small>${esc(r.maker)} · ${gram(r.net)}</small></span></button>`).join('')||'<p>Keine aktive Spule.</p>'
  preview()
 }
 maker.onchange=color.onchange=filter
 select.onchange=preview
 matches.onclick=e=>{
  const item=e.target.closest('[data-id]')
  if(item){select.value=item.dataset.id;preview()}
 }
 save.onclick=()=>{if(select.value)assignAMS(p,key,Number(select.value),true)}
 if(old)$('#amsClear').onclick=()=>assignAMS(p,key,null,true)
 filter()
 bindAmsDrag($('#amsPicker'),stock,drop,id=>assignAMS(p,key,id,true))
}
function bindAmsDrag(panel,stock,drop,commit){
 let target,id
 function begin(item){
  if(!item)return false
  id=item.dataset.id?Number(item.dataset.id):null
  target=id?drop:stock
  target.classList.add('ready')
  return true
 }
 function finish(inside){
  if(!target)return
  target.classList.remove('ready')
  target=null
  if(inside)commit(id)
 }
 const source='[data-id],#amsAssigned,.amsMini[draggable=true]'
 panel.ondragstart=e=>{
  if(!begin(e.target.closest(source)))return e.preventDefault()
  e.dataTransfer.effectAllowed='move'
  e.dataTransfer.setData('text/plain',String(id||''))
 }
 panel.ondragover=e=>{if(target?.contains(e.target))e.preventDefault()}
 panel.ondrop=e=>{e.preventDefault();finish(target?.contains(e.target))}
 panel.ondragend=()=>finish(false)
 // Nur der Farbkreis und der Rückgabegriff übernehmen Ziehgesten. Die Liste bleibt scrollbar.
 panel.onpointerdown=e=>{
  if(e.pointerType==='mouse'||!e.isPrimary||!e.target.matches('#amsMatches i,#amsAssigned,.amsMini[draggable=true] i'))return
  const item=e.target.closest(source)
  if(!begin(item))return
  item.setPointerCapture(e.pointerId)
  item.onpointerup=ev=>finish(target?.contains(document.elementFromPoint(ev.clientX,ev.clientY)))
  item.onpointercancel=()=>finish(false)
 }
}
function renderAMS(view,update){
 if(!update){
  amsSelected=amsDrag=null
  view.innerHTML=`<p>Ziehe eine Spule auf ein Fach oder tippe erst die Spule und dann das Fach an. Über den Stift kannst du die Zuordnung ändern oder lösen.</p>
  <div class="amsLayout"><article class="amsShelf"><h2>Aktive Spulen</h2>
  <input id="amsSearch" type="search" aria-label="Spulen suchen" placeholder="Nummer, Hersteller, Farbe …">
  <div id="amsList"></div></article><div><div id="amsBoard"></div>
  <p>Die Fläche zeigt die vom Drucker gemeldete Farbe, ersatzweise die Spulenfarbe. Der Punkt zeigt die Farbe im Bestand. Änderungen gelten nur in Spulenwerk.</p></div></div>`
  $('#amsSearch').oninput=amsInventory
  const list=$('#amsList'),board=$('#amsBoard')
  list.onclick=e=>{
   const item=e.target.closest('.amsRoll')
   if(!item)return
   const id=Number(item.dataset.roll)
   amsSelected=amsSelected===id?null:id
   amsInventory()
   list.querySelector(`[data-roll="${id}"]`)?.focus({preventScroll:true})
  }
  board.onclick=e=>amsTarget(e.target.closest('.amsSlot'),amsSelected)
  list.ondragstart=e=>{
   const item=e.target.closest('.amsRoll')
   if(!item)return
   amsDrag=Number(item.dataset.roll)
   e.dataTransfer.effectAllowed='move'
   e.dataTransfer.setData('text/plain',String(amsDrag))
  }
  board.ondragover=e=>{
   const slot=e.target.closest('.amsSlot:not(:disabled)')
   if(!amsDrag||!slot)return
   e.preventDefault()
   slot.classList.add('over')
  }
  board.ondragleave=e=>e.target.closest('.amsSlot')?.classList.remove('over')
  board.ondrop=e=>{
   e.preventDefault()
   if(amsDrag)amsTarget(e.target.closest('.amsSlot'),amsDrag)
  }
  list.ondragend=()=>{
   amsDrag=null
   board.querySelectorAll('.over').forEach(el=>el.classList.remove('over'))
   paintAMS()
   amsInventory()
  }
 }
 amsInventory()
 paintAMS()
 clearTimeout(printerTimer)
 if(printers.some(p=>p.monitor))printerTimer=setTimeout(refreshPrinters,0)
}
