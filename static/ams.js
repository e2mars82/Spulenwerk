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
function amsSlot(p,key,report,usage){
 const id=p.mapping.slots?.[key],sp=roll(id),tray=report.slots?.[key]
 const color=amsColor(tray?.color)||amsColor(sp?.color)
 const [unit,index]=key.split(':').map(Number)
 const label=unit>=128?'HT '+(unit-127):key.includes(':')?'Fach '+(index+1):slotLabel(key)
 const material=tray?.material||sp?.material||'–'
 const locked=p.printing||p.mapping.grams?.[key]
 const info=id?`#${id} ${sp&&!sp.archived?sp.shade:'prüfen'}`:'Zuordnen'
 const rows=usage?.rows?.filter(row=>row.slot===key)||[]
 const sum=k=>virtualMass(rows.reduce((total,row)=>total+row[k],0))
 const virtual=!!(rows.length&&!usage.finished&&['RUNNING','PAUSE','PAUSED'].includes(report.gcode_state))
 const used=virtual?rows.reduce((total,row)=>total+row.used,0):0
 const remaining=sp?.net==null?'unbekannt':gram(Math.max(0,sp.net-used))
 return `<div class="amsCell"><button type="button" class="amsSlot" data-key="${key}" data-printer="${p.id}" data-version="${p.map_version}" ${locked?'disabled':''}
 title="${esc(slotLabel(key)+' · '+slotDetails(tray)+' · '+info)}">
 <span class="amsTile ${color?'':'blank'}" style="background-color:${color||'var(--bg)'};color:${amsInk(color)}">
 <b>${esc(material)}</b>
 <svg viewBox="0 0 24 24" width="17" height="17" fill="currentColor" aria-hidden="true"><path d="M4 13.8V18h4.2L20 6.2 15.8 2zM3 21h18v2H3z"/></svg></span>
 <b>${report.current===key?'● ':''}${label}</b>
 ${sp?'':'<span>'+esc(info)+'</span>'}
 </button>
 ${sp?`<button type="button" class="stockLink" data-action="stock-roll:${sp.id}" title="Spule #${sp.id} im Bestand öffnen">
 <span><i style="background:${amsColor(sp.color)}"></i>${esc(info)}</span>
 <b>${remaining}</b><small>${virtual?'Virtuell':'Bestand'}</small></button>`:''}
 ${rows.length?`<small class="vSlot">Verbraucht<br>${sum('used')}${usage.finished?'':'<br>Layer<br>'+sum('current')}</small>`:''}
 ${p.mapping.grams?.[key]?'<small>Plan · '+p.mapping.grams[key]+' g</small>':''}</div>`
}
function virtualMass(mg){
 return mg>0&&mg<1000?mg+' mg':gram(mg)
}
function toolMaterial(p,row){
 const tray=liveReports[p.id]?.report?.slots?.[row.slot]
 const spool=roll(p.mapping.slots?.[row.slot])
 const color=amsColor(row.color)||amsColor(tray?.color)||amsColor(spool?.color)
 const material=row.material||tray?.material||spool?.material||'Unbekannt'
 return `${color?`<i style="background:${color}"></i>`:''}${esc(material)} · T${row.tool}`
}
function printUsage(p,live){
 if(!live?.online)return ''
 const r=live.report||{},v=live.consumption
 const status={RUNNING:'Druck läuft',PAUSE:'Pausiert',PAUSED:'Pausiert',PREPARE:'Vorbereitung',FINISH:'Fertig',FAILED:'Fehler',IDLE:'Bereit'}[r.gcode_state]
 if(!status)return ''
 if(!v&&['FINISH','IDLE','FAILED'].includes(r.gcode_state))return `<p>${status}</p>`
 const layer=v?.finished?v.count:r.layer_num,count=r.total_layer_num||v?.count
 return `<section class="virtual"><div class="liveSummary"><div><div class="row"><strong>● ${status}</strong><b>${layer!=null?'Layer '+layer+(count?' / '+count:''):''}</b></div>
 <div>${esc(r.subtask_name||v?.file||r.gcode_file)} ${r.mc_percent!=null?' · '+esc(r.mc_percent)+' %':''}</div></div>${previewImage(p,live)}</div>
 ${v?.rows?`<progress value="${v.done}" max="${v.count}"></progress>
 <div class="vStats"><span>Bisher<b>${virtualMass(v.used)}</b></span><span>Dieser Layer<b>${v.current&&!v.finished?virtualMass(v.layerMg):'–'}</b></span><span>Gesamtplan<b>${virtualMass(v.total)}</b></span></div>
 <small>Virtuell bis Layer ${v.done} · Ø ${virtualMass(Math.round(v.total/v.count))} je Layer</small>
 ${v.current&&!v.finished?`<div>Nach Layer ${v.current} geplant · ${virtualMass(v.used+v.layerMg)}</div>`:''}
 ${v.rows.map(row=>{
  const id=p.mapping.slots?.[row.slot]
  return `<div class="vTool"><b>${toolMaterial(p,row)}</b>
  <span>${row.slot?slotLabel(row.slot)+(id?' · #'+id:''):'Fach offen'}</span>
  <div>${virtualMass(row.used)} von ${virtualMass(row.total)}${v.current&&!v.finished?' · Layer '+virtualMass(row.current):''}</div></div>`
 }).join('')}
 ${btn('printer-layers:'+p.id,'Layer und Fächer','accent')}`:`<p>${esc(v?.message||'Warte auf Druckdaten …')}</p>`}</section>`
}
function layerDialog(p){
 const live=liveReports[p.id],v=live?.consumption
 if(!v?.rows)return notice('Druckdaten nicht mehr verfügbar.')
 const slots=printerSlotKeys(p,live.report?.slots||{})
 show('Virtueller Verbrauch · '+esc(p.name),`<p>${esc(v.file)} · ${v.count} Layer</p>
 <label>Layer ansehen<input id="inspectLayer" type="number" min="1" max="${v.count}" value="${v.finished?v.count:v.current||1}"></label>
 <div id="layerResult"></div>
 <h3>Fächer für diesen Druck</h3><p>Die Auswahl bestimmt, welcher Spule der berechnete Verbrauch bei Druckende oder Abbruch zugeordnet wird. Ein passender Slicer-Plan hat bei erfolgreichem Abschluss Vorrang.</p>
 ${v.rows.map(row=>`<label class="vTool">${toolMaterial(p,row)} · ${esc(row.source)}
 <select data-tool="${row.tool}"><option value="">Automatisch${row.via==='Manuell'?'':' · '+esc(row.via)}</option>
 ${slots.map(k=>`<option value="${k}" ${row.slot===k&&row.via==='Manuell'?'selected':''}>${slotLabel(k)} · ${esc(live.report.slots?.[k]?.material||'')}${p.mapping.slots?.[k]?' #'+p.mapping.slots[k]:''}</option>`).join('')}</select>
 <small>${row.slot?slotLabel(row.slot)+' · '+esc(row.via):'Keine eindeutige Zuordnung'}</small></label>`).join('')}
 <button id="saveTools" class="primary">Zuordnung übernehmen</button>`)
 const input=$('#inspectLayer'),result=$('#layerResult')
 input.onchange=async()=>{
  const number=Number(input.value)
  if(!number||!input.checkValidity())return
  try{
   const data=await api('printers/'+p.id+'/layer/'+number+'?token='+encodeURIComponent(v.token))
   if(number!==Number(input.value))return
   if(!data.rows)return notice(data.message)
   result.innerHTML=data.rows.map(row=>`<div class="vTool">${toolMaterial(p,row)} · ${row.slot?slotLabel(row.slot):'Fach offen'}
    <div>Layer ${number} · <b>${virtualMass(row.last)}</b> · bisher ${virtualMass(row.used)} · Ø ${virtualMass(row.average)}</div></div>`).join('')
  }catch(err){notice(err.message)}
 }
 input.onchange()
 $('#saveTools').onclick=async()=>{
  const selected={}
  for(const field of modal.querySelectorAll('[data-tool]'))if(field.value)selected[field.dataset.tool]=field.value
  await api('printers/'+p.id+'/tools',{token:v.token,slots:selected},'PUT')
  modal.close()
  await refreshPrinters()
  notice('Filamente für diesen Druck zugeordnet')
 }
}
function amsPrinter(p,failed){
 const live=p.monitor?liveReports[p.id]:null
 const report=(p.monitor?live?.report:p.report)||{}
 if(['PREPARE','RUNNING','PAUSE','PAUSED'].includes(report.gcode_state))p={...p,printing:true}
 const groups=new Map()
 for(const key of printerSlotKeys(p,report.slots||{})){
  const group=Number(key.split(':')[0])>=128?'AMS HT':key.includes(':')?slotLabel(key).split(' · ')[0]:'Externe Spulen'
  if(!groups.has(group))groups.set(group,[])
  groups.get(group).push(amsSlot(p,key,report,!failed&&live?.online?live.consumption:null))
 }
 const status=p.monitor?(failed?'Abruf fehlgeschlagen':live?.online?'Live':'Offline'):(p.error?'Abruf fehlgeschlagen':p.checked?'Letzter Abruf':'Manuell')
 return `<article><div class="row"><small>${esc(p.model)} · ${esc(p.feed)}</small><small>${status}</small></div>
 <h2>${esc(p.name)}</h2>${failed?'':printUsage(p,live)}
 ${p.printing?'<p>Spulenzuordnung während des Drucks gesperrt</p>':''}
 ${[...groups].map(([label,slots])=>`<section class="amsUnit"><h3>${label}</h3><div>${slots.join('')}</div></section>`).join('')}
 ${p.printing?'':btn('printer-map:'+p.id,'Spulen zuordnen')}${p.monitor?'':btn('printer-status:'+p.id,'Status abrufen')}</article>`
}
function amsSplitter(container,key,start,min,max){
 const handle=document.createElement('div')
 handle.className='splitHandle'
 handle.tabIndex=0
 handle.setAttribute('role','separator')
 handle.setAttribute('aria-orientation','vertical')
 handle.setAttribute('aria-label','Spaltenbreite ändern')
 handle.setAttribute('aria-valuemin',min)
 handle.setAttribute('aria-valuemax',max)
 handle.title='Ziehen oder Pfeiltasten verwenden · Doppelklick zum Zurücksetzen'
 container.firstElementChild.after(handle)
 let width=start
 const set=value=>{
  width=Math.min(max,Math.max(min,Math.round(value)))
  container.style.setProperty('--left',width+'%')
  handle.setAttribute('aria-valuenow',width)
 }
 const save=()=>{try{localStorage.setItem(key,String(width))}catch{}}
 try{set(Number(localStorage.getItem(key))||start)}catch{set(start)}
 handle.onpointerdown=e=>{
  if(!e.isPrimary||e.button!==0)return
  e.preventDefault()
  handle.setPointerCapture(e.pointerId)
  handle.focus({preventScroll:true})
 }
 handle.onpointermove=e=>{
  if(!handle.hasPointerCapture(e.pointerId))return
  const rect=container.getBoundingClientRect()
  set(100*(e.clientX-rect.left-handle.offsetWidth/2)/rect.width)
 }
 handle.onlostpointercapture=save
 handle.ondblclick=()=>{set(start);save()}
 handle.onkeydown=e=>{
  if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return
  e.preventDefault()
  set(({ArrowLeft:width-3,ArrowRight:width+3,Home:min,End:max})[e.key])
  save()
 }
}
function selectedPrinter(failed){
 const select=$('#amsPrinterSelect')
 const status=p=>{
  const live=p.monitor&&!failed&&liveReports[p.id]
  if(!live?.online)return p.monitor?'Offline':'Manuell'
  return ({RUNNING:'Druck läuft',PREPARE:'Vorbereitung',PAUSE:'Pausiert',PAUSED:'Pausiert',IDLE:'Bereit',FINISH:'Fertig',FAILED:'Fehler'})[live.report?.gcode_state]||'Live'
 }
 const options=printers.map(p=>`<option value="${p.id}">${esc(p.name)} · ${esc(p.model)} · ${status(p)}</option>`).join('')
 if(!printers.length){
  select.closest('label').hidden=true
  select.innerHTML=''
  return
 }
 select.closest('label').hidden=false
 let saved=select.dataset.choice
 if(!saved)try{saved=localStorage.getItem('ams.printer')}catch{}
 const current=printers.find(p=>p.id==saved)||printers.find(p=>status(p)==='Druck läuft')||printers[0]
 if(select.lastHtml!==options||!select.options.length){
  select.innerHTML=options
  select.lastHtml=options
 }
 select.value=String(current.id)
 return current
}
function paintAMS(failed=false){
 const board=$('#amsBoard')
 if(!board||amsDrag)return
 const current=selectedPrinter(failed)
 const html=current?amsPrinter(current,failed):'<article><p>Noch kein Drucker eingerichtet.</p>'+btn('printer-new','＋ Drucker einrichten','primary')+'</article>'
 updateLiveBox(board,html)
}
function amsInventory(){
 const list=$('#amsList')
 if(!list||amsDrag)return
 const query=$('#amsSearch').value.toLowerCase().trim()
 const used=new Map()
 for(const p of printers)for(const [key,id] of Object.entries(p.mapping.slots||{}))used.set(id,p.name+' · '+slotLabel(key))
 const active=rolls.filter(r=>!r.archived)
 const materials=selectedMaterials($('#amsMaterials'),active)
 const filters=[...document.querySelectorAll('#amsFilters select')]
 const value=(r,key)=>key==='shade'?r.shade||r.color:r[key]
 for(const field of filters){
  const previous=field.value,values=[...new Set(active.map(r=>value(r,field.dataset.key)))].sort(collator.compare)
  const html='<option value="">'+field.getAttribute('aria-label')+'</option>'+options(values)
  if(field.lastHtml!==html){
   field.innerHTML=html
   field.lastHtml=html
   if(values.includes(previous))field.value=previous
  }
 }
 const items=active.filter(r=>(!materials.size||materials.has(r.material))&&filters.every(f=>!f.value||value(r,f.dataset.key)===f.value)&&
  `#${r.id} ${r.maker} ${r.material} ${r.shade} ${r.color} ${r.nfc||''} ${r.location||''}`.toLowerCase().includes(query))
 $('#amsCount').textContent=items.length+' / '+active.length
 $('#amsReset').disabled=!query&&!materials.size&&!filters.some(f=>f.value)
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
 amsSplitter($('#amsPicker'),'ams.pickerWidth',50,35,60)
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
  <div class="amsLayout"><article class="amsShelf"><div class="row"><h2>Aktive Spulen</h2><small id="amsCount"></small></div>
  <div id="amsFilters"><input id="amsSearch" type="search" aria-label="Spulen suchen" placeholder="Nummer, NFC, Lagerort …">
  ${materialMenu('amsMaterials')}
  <select data-key="shade" aria-label="Alle Farben"></select>
  <select data-key="maker" aria-label="Alle Hersteller"></select>
  <button id="amsReset">Zurücksetzen</button></div>
  <div id="amsList"></div></article><div><label class="printerSelect">Drucker<select id="amsPrinterSelect"></select></label><div id="amsBoard"></div>
  <p>Die Fläche zeigt die vom Drucker gemeldete Farbe, ersatzweise die Spulenfarbe. Der Punkt zeigt die Farbe im Bestand. Änderungen gelten nur in Spulenwerk.</p></div></div>`
  amsSplitter($('.amsLayout'),'ams.shelfWidth',34,22,60)
  $('#amsFilters').oninput=amsInventory
  $('#amsReset').onclick=()=>{
   for(const field of document.querySelectorAll('#amsSearch,#amsFilters select'))field.value=''
   $('#amsMaterials').querySelectorAll('input').forEach(box=>box.checked=false)
   amsInventory()
  }
  $('#amsPrinterSelect').onchange=e=>{
   e.target.dataset.choice=e.target.value
   try{localStorage.setItem('ams.printer',e.target.value)}catch{}
   amsSelected=null
   amsInventory()
   paintAMS()
  }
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
