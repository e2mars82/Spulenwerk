let printers=[],liveReports={},printerTimer
function renderMqttLog(view,update){
 const options='<option value="">Alle Drucker</option>'+printers.map(p=>`<option value="${p.id}">${esc(p.name)}</option>`).join('')
 if(update&&$('#mqttPrinter')){
  const select=$('#mqttPrinter')
  if(select.saved!==options){
   const old=select.value
   select.innerHTML=select.saved=options
   select.value=old
   if(select.selectedIndex<0)select.selectedIndex=0
   select.onchange()
  }
  return
 }
 view.innerHTML=`<article id="mqttPanel">
 <div class="row"><label>Drucker<select id="mqttPrinter">${options}</select></label>
 <button id="mqttLatest" class="accent">Neueste anzeigen</button></div>
 <p id="mqttStatus" role="status">Lade Nachrichten …</p>
 <div id="mqttEntries"></div>
 <div class="row"><button id="mqttPrev" disabled>Neuere</button><button id="mqttNext" disabled>Ältere</button></div></article>`
 const select=$('#mqttPrinter'),entries=$('#mqttEntries'),status=$('#mqttStatus')
 const prev=$('#mqttPrev'),next=$('#mqttNext'),latest=$('#mqttLatest')
 select.saved=options
 const cursors=[]
 let timer,generation=0,last='',end
 const time=new Intl.DateTimeFormat('de-DE',{dateStyle:'short'})
 const clock=new Intl.DateTimeFormat('de-DE',{hour:'2-digit',minute:'2-digit',second:'2-digit',fractionalSecondDigits:3})
 const schedule=()=>{
  clearTimeout(timer)
  if(!cursors.length&&entries.isConnected)timer=setTimeout(()=>load(true),3000)
 }
 async function load(poll=false){
  if(!entries.isConnected)return
  if(poll&&(document.hidden||entries.querySelector('details[open]')))return schedule()
  const id=++generation
  clearTimeout(timer)
  const params=new URLSearchParams()
  if(select.value)params.set('printer',select.value)
  if(cursors.length)params.set('before',cursors.at(-1))
  if(!poll)prev.disabled=next.disabled=true
  try{
   const data=await api('mqtt-log?'+params)
   if(!entries.isConnected||id!==generation||poll&&entries.querySelector('details[open]'))return
   const signature=data.items.map(x=>x.id).join(',')
   if(!poll||signature!==last){
    entries.innerHTML=data.items.map(m=>`<details data-message="${m.id}"><summary>
     <time>${time.format(m.stamp)} · ${clock.format(m.stamp)}</time>
     <strong>${esc(m.name)}</strong><span>${esc(m.summary)}</span></summary>
     <small>${esc(m.topic)} · QoS ${m.qos} · ${m.size} Bytes${m.retained?' · Retained':''}</small>
     <pre>Lade Nachricht …</pre></details>`).join('')||'<p>Noch keine Nachrichten. Für laufende Meldungen die Live-Überwachung unter Geräte einschalten.</p>'
    last=signature
   }
   end=data.items.at(-1)?.id
   prev.disabled=!cursors.length
   next.disabled=!data.more
   status.textContent=(cursors.length?'Seite '+(cursors.length+1):'Live · Aktualisierung pausiert bei geöffneter Nachricht')+
    (data.limit?' · Letzte '+data.limit.toLocaleString('de-DE')+' Nachrichten je Drucker':' · Unbegrenzte Speicherung')
  }catch(error){if(generation===id)status.textContent=error.message}
  finally{if(generation===id)schedule()}
 }
 entries.addEventListener('toggle',async e=>{
  const item=e.target
  if(!item.open||item.dataset.loaded)return
  const body=item.querySelector('pre')
  item.dataset.loaded='1'
  try{body.textContent=(await api('mqtt-log/'+item.dataset.message)).text}
  catch(error){body.textContent=error.message;delete item.dataset.loaded}
 },true)
 select.onchange=latest.onclick=()=>{cursors.length=0;load()}
 prev.onclick=()=>{cursors.pop();load()}
 next.onclick=()=>{if(end){cursors.push(end);load()}}
 load()
}
function previewImage(p,live){
 if(!live?.online||!live.preview)return ''
 return btn('printer-preview:'+p.id,`<img alt="Druckvorschau vergrößern" src="/api/printers/${p.id}/preview/${encodeURIComponent(live.preview)}">`,'previewButton')
}
function updateLiveBox(box,html){
 if(box.lastHtml===html)return
 const template=document.createElement('template')
 template.innerHTML=html
 const before=box.querySelector('.previewButton img'),after=template.content.querySelector('.previewButton img')
 if(before&&after&&before.getAttribute('src')===after.getAttribute('src'))after.replaceWith(before)
 for(const img of template.content.querySelectorAll('.feedImages img')){
  const old=box.querySelector('img[data-feed="'+img.dataset.feed+'"]')
  if(old&&old.getAttribute('src')===img.getAttribute('src'))img.replaceWith(old)
 }
 box.replaceChildren(template.content)
 box.lastHtml=html
}
function devicesView(){
 clearTimeout(printerTimer)
 if(printers.some(p=>p.monitor))printerTimer=setTimeout(refreshPrinters,0)
 return `<div class="row"><h2>Bambu Lab</h2>${btn('printer-new','＋ Drucker einrichten','primary')}</div>
 <p>Nur Lesen · Bambu Cloud kann aktiv bleiben. Spulenwerk sendet keine Steuerbefehle.</p>
 ${printers.length?`<div class="grid">${printers.map(printerCard).join('')}</div>`:
 '<article><small>ERSTEINRICHTUNG</small><h2>Deinen ersten Drucker verbinden</h2><p>Der Assistent sucht automatisch nach Bambu-Druckern im Heimnetz. Den LAN-Code brauchst du erst für die Statusverbindung.</p></article>'}`
}
async function refreshPrinters(){
 if(!$('#printers,#amsBoard,#dashboardGrid,dialog[open] .rollDetail')||!printers.some(p=>p.monitor))return
 try{
  if(document.hidden)return
  liveReports=await api('printers/live')
  if($('#amsBoard'))paintAMS()
  if($('#dashboardGrid'))paintDashboard()
  for(const p of printers.filter(p=>p.monitor)){
   const box=$('#live-'+p.id)
   if(box)updateLiveBox(box,telemetry(p))
  }
 }catch{
  liveReports={}
  if($('#amsBoard'))paintAMS(true)
  if($('#dashboardGrid'))paintDashboard(true)
  for(const box of document.querySelectorAll('[id^="live-"]'))updateLiveBox(box,'Aktualisierung fehlgeschlagen.')
 }finally{
  const slots=$('dialog[open] #rollSlots')
  const current=slots&&roll(slots.closest('.rollDetail').dataset.roll)
  if(current)slots.innerHTML=rollSlots(current)
  clearTimeout(printerTimer)
  if($('#printers,#amsBoard,#dashboardGrid,dialog[open] .rollDetail'))printerTimer=setTimeout(refreshPrinters,3000)
 }
}
function slotLabel(key){
 if(key.startsWith('ext'))return 'Extern '+(Number(key.slice(3))+1)
 const [u,i]=key.split(':').map(Number)
 return (u>=128?'AMS HT '+(u-127):'AMS '+(u+1))+' · Fach '+(i+1)
}
function slotDetails(slot){
 if(!slot)return 'Keine Meldung'
 return [slot.material||'Unbekannt',slot.color,slot.remain!=null?slot.remain+' %':''].filter(Boolean).join(' · ')
}
function liveFeed(p,r){
 const side=id=>id===0?'rechts':id===1?'links':'unbekannt'
 const key=r.current_fresh!==false&&r.current
 const sw=r.feed_switch
 if(!key&&!sw&&r.active_nozzle==null&&p.model!=='H2C')return ''
 const spool=key&&roll(p.mapping?.slots?.[key])
 const nozzle=r.active_nozzle!=null?' · Düse '+side(r.active_nozzle):''
 const source=r.feed_conflict?'Weiche und Extruder widersprechen sich':key?
  slotLabel(key)+(spool?' · #'+spool.id+' '+esc(spool.material):''):'Kein eindeutiges Fach'
 const routes=(sw?.inputs||[]).map((input,i)=>input?
  'Eingang '+(i+1)+' · '+slotLabel(input)+' → '+side(sw.outputs?.[i]):'Eingang '+(i+1)+' · leer').join('<br>')
 return `<div class="liveFeed"><small>MQTT · ${r.feed_source||'Filament'}${nozzle}</small>
 <strong class="${r.feed_conflict?'warn':''}">${source}</strong>
 ${routes?'<div>Weiche<br>'+routes+'</div>':''}</div>`
}
function telemetry(p){
 const live=p.monitor?liveReports[p.id]:null
 const r=p.monitor?live?.report||{}:p.report
 const states={RUNNING:'Druck läuft',PAUSE:'Pausiert',PAUSED:'Pausiert',FINISH:'Abgeschlossen',FAILED:'Fehler',IDLE:'Bereit',PREPARE:'Vorbereitung',CANCELLED:'Abgebrochen'}
 const issue=p.monitor?live?.error:p.error
 const status=p.monitor?(live?.online?'Live · Nur Lesen':'Warte auf Verbindung'):p.error?'Verbindung fehlgeschlagen':!p.checked?'Noch nicht geprüft':r.received?'Status empfangen':'MQTT verbunden · kein Druckbericht'
 const details=[states[r.gcode_state]||r.gcode_state,r.subtask_name||r.gcode_file,r.mc_percent!=null?r.mc_percent+' %':'',r.mc_remaining_time!=null?'Restzeit '+r.mc_remaining_time+' min':'',r.nozzle_temper!=null?'Düse '+r.nozzle_temper+' °C':'',r.bed_temper!=null?'Bett '+r.bed_temper+' °C':''].filter(Boolean)
 const checked=p.monitor?live?.checked:p.checked?.replace(' ','T')+'Z'
 const slots=new Set([...Object.keys(r.slots||{}),...Object.keys(p.mapping?.slots||{})])
 return `<div class="liveSummary"><div><strong class="${issue?'warn':''}">${esc(status)}</strong>
 <p>${esc(issue||details.join(' · ')||(live?.online?'Warte auf einen Druckbericht.':''))}</p></div>${previewImage(p,live)}</div>
 ${live?.online?liveFeed(p,r):''}
 ${r.mc_percent!=null?`<progress max="100" value="${Math.max(0,Math.min(100,Number(r.mc_percent)||0))}"></progress>`:''}
 ${checked&&checked!=='undefinedZ'?`<p>Letzter Status · ${new Date(checked).toLocaleString('de-DE')}</p>`:''}
 ${[...slots].map(k=>{
  const id=p.mapping?.slots?.[k],sp=roll(id)
  return `<div class="trayRow"><b>${k===r.current?'● ':''}${slotLabel(k)}</b> · ${esc(slotDetails(r.slots?.[k]))}<br>${id?(sp&&!sp.archived?name(sp):'Zuordnung prüfen'):'Keine Zuordnung'}</div>`
 }).join('')}`
}
function printerCard(p){
 return `<article><small>${esc(p.model)} · ${esc(p.feed)}</small><h2>${esc(p.name)}</h2>
 <p>${esc(p.ip)} · SN ${esc(p.serial)} ${p.firmware?'· FW '+esc(p.firmware):''}</p>
 <div ${p.monitor?'id="live-'+p.id+'"':''}>${telemetry(p)}</div>
 ${p.mapping?.title?'<p>Einmaliger Plan · '+esc(p.mapping.title)+'</p>':''}
 ${p.monitor?(p.printing?'<p>Zuordnung während des Drucks gesperrt</p>':btn('printer-map:'+p.id,'Spulen zuordnen','accent')):btn('printer-status:'+p.id,'Status abrufen','accent')}
 ${btn('printer-studio:'+p.id,'HMS 05000500-00010031 '+(p.mute_studio?'wieder melden':'stummschalten'),'quiet')}
 ${btn('printer-edit:'+p.id,'Bearbeiten')+btn('printer-remove:'+p.id,'Entfernen','quiet')}</article>`
}
function printerSlotKeys(p,live){
 const keys=new Set([...Object.keys(live),...Object.keys(p.mapping?.slots||{})])
 const h2c=/(?:^|\s)H2C$/i.test(p.model.trim())
 if(p.feed==='Extern'||p.feed==='Kombiniert'||h2c)keys.add('ext0')
 if(h2c)keys.add('ext1')
 if(p.feed==='AMS HT'){
  if(![...keys].some(k=>Number(k.split(':')[0])>=128))keys.add('128:0')
 }
 else if(p.feed!=='Extern'&&![...keys].some(k=>k.includes(':')))keys.add('0:0')
 for(const key of keys){
  const unit=key.split(':')[0]
  if(Number(unit)<128)for(let i=0;i<4;i++)keys.add(unit+':'+i)
 }
 return [...keys].sort((a,b)=>a.localeCompare(b,'de',{numeric:true}))
}
function mapSlots(p){
 const m=p.mapping||{},live=(p.monitor?liveReports[p.id]?.report:p.report)?.slots||{}
 const keys=printerSlotKeys(p,live)
 show('Spulen zuordnen · '+esc(p.name),`<form id="mapping"><p>Ordne jedem Fach die eingelegte Spule zu. Bei einem Wechsel die Zuordnung vor dem nächsten Druck prüfen.</p>
 ${keys.map(k=>`
 <div class="trayRow" data-slot="${k}"><b>${slotLabel(k)}</b> · ${esc(slotDetails(live[k]))}
 ${picker(m.slots?.[k])}<label>Slicer-Menge (g, optional)<input type="number" min="1" max="1000000" step="1" value="${m.grams?.[k]||''}"></label></div>`).join('')}
 <h3>Einmaliger Slicer-Plan</h3><p>Für den nächsten Druck den exakten Drucknamen und die Gramm je benutztem Fach angeben. Bei passendem Namen und erfolgreichem Abschluss bucht Spulenwerk die geplanten Mengen ab.</p>
 <label>Druckname<input name="title" maxlength="100" value="${esc(m.title)}"></label>
 <label><input type="checkbox" name="estimate" ${m.estimate?'checked':''}> Ohne Plan AMS-Schätzwerte automatisch buchen</label>
 <p>Nur bei eindeutiger Tag-ID, bekannter Originalfüllung und fallendem Reststand. Die Prozentwerte sind grob. Fehlen Daten, wird der Druck zur Prüfung vorgemerkt.</p>
 <button class="primary">Zuordnung speichern</button></form>`)
 const form=$('#mapping')
 form.onsubmit=async e=>{
  e.preventDefault();e.stopPropagation()
  const data={revision:p.map_version,slots:{},grams:{},title:form.elements.title.value.trim(),estimate:form.elements.estimate.checked}
  for(const row of form.querySelectorAll('[data-slot]')){
   const k=row.dataset.slot,id=row.querySelector('select').value,g=row.querySelector('input').value
   if(id)data.slots[k]=Number(id)
   if(g)data.grams[k]=Number(g)
  }
  await api('printers/'+p.id+'/mapping',data,'PUT')
  modal.close();await refresh();notice('Spulen zugeordnet')
 }
}
async function printerAction(action,id,button){
 const p=printers.find(x=>x.id==id)
 if(action==='printer-studio'){
  button.disabled=true
  try{
   await api('printers/'+id+'/studio-mute',{muted:!p.mute_studio})
   await refresh()
  }finally{button.disabled=false}
  return
 }
 if(action==='printer-fold'){
  setFeedPref(id,'closed',button.getAttribute('aria-expanded')==='true'?'1':'0')
  paintAMS()
  return
 }
 if(action==='printer-picture'){
  const image=button.querySelector('img')
  if(image.naturalWidth)show(esc(image.alt),`<img class="printPreview" alt="${esc(image.alt)}" src="${esc(image.getAttribute('src'))}">`)
  return
 }
 if(action==='printer-preview'){
  const image=button.querySelector('img')
  if(p&&image)show(esc(p.name)+' · Druckvorschau',`<img class="printPreview" alt="Druckvorschau" src="${esc(image.getAttribute('src'))}">`)
  return
 }
 if(action==='printer-map')return mapSlots(p)
 if(action==='printer-browse')return browsePrintFiles(p)
 if(action==='printer-file')return choosePrintFile(p)
 if(action==='printer-retry'){
  const token=liveReports[id]?.consumption?.token
  if(!token)return notice('Druckauftrag geändert.')
  button.disabled=true
  try{
   await api('printers/'+id+'/retry-file/'+token,{})
   await refreshPrinters()
  }finally{button.disabled=false}
  return
 }
 if(action==='printer-layers')return layerDialog(p)
 if(action==='printer-new'||action==='printer-edit')return printerWizard(p)
 if(action==='printer-remove')return show('Drucker entfernen?',`<p>${esc(p.name)} und den gespeicherten LAN-Code aus Spulenwerk entfernen? Der Drucker selbst bleibt unverändert.</p>${btn('printer-delete:'+id,'Jetzt entfernen','warn')}`)
 const remove=action==='printer-delete'
 button.disabled=true
 button.textContent=remove?'Entferne …':'Verbinde …'
 try{
  await api('printers/'+id+(remove?'':'/status'),{},remove?'DELETE':'POST')
  if(remove)modal.close()
  await refresh()
 }finally{button.disabled=false;button.textContent=remove?'Jetzt entfernen':'Status abrufen'}
}
function searchPrinters(form,profile,choose){
 const hint=form.querySelector('#searchHint'),list=form.querySelector('#foundPrinters')
 const retry=form.querySelector('#searchAgain')
 let timer,signature='',closed=false
 modal.addEventListener('close',()=>{closed=true;clearTimeout(timer)},{once:true})
 async function poll(start=false){
  if(closed||!form.isConnected)return
  retry.hidden=true
  try{
   const data=await api('printers/discovery',start?{}:null)
   if(closed||!form.isConnected)return
   const rows=data.devices.filter(d=>!profile||d.serial===profile.serial)
   const current=JSON.stringify(rows)
   if(signature!==current){
    signature=current
    list.replaceChildren()
    for(const device of rows){
     const known=printers.some(item=>item.serial===device.serial)
     const b=document.createElement('button')
     b.type='button'
     b.disabled=known&&!profile
     b.textContent=[device.name,device.model!==device.name?device.model:'',device.ip,device.serial,b.disabled?'Bereits eingerichtet':''].filter(Boolean).join(' · ')
     b.onclick=()=>choose(device)
     list.append(b)
    }
   }
   hint.textContent=data.warning+(data.seconds?'Suche im Heimnetz · '+data.seconds+' s':
    rows.length?'Suche abgeschlossen.':'Keine passende Meldung. WLAN, Firewall und Bambu Studio prüfen oder IP manuell eingeben.')
   if(data.seconds)timer=setTimeout(()=>poll(),1500)
   else retry.hidden=false
  }catch(error){
   hint.textContent='Suche nicht verfügbar. '+error.message
   retry.hidden=false
  }
 }
 retry.onclick=()=>poll(true)
 poll(true)
}
function printerWizard(p){
 const models=['A1','A1 mini','P1S','H2C','P1P','P2S','X1','X1 Carbon','X1E','H2D','H2S']
 show(p?'Drucker bearbeiten':'Bambu Lab einrichten',`<form id="wizard" autocomplete="off">
 <div class="steps"><span>1 · Drucker</span><span>2 · Netzwerk</span><span>3 · Prüfen</span></div>
 <section><h3>${p?'Drucker im Netzwerk wiederfinden':'Drucker im Heimnetz'}</h3>
 <p id="searchHint" role="status">Suche wird gestartet …</p>
 <div id="foundPrinters"></div><button hidden id="searchAgain" type="button">Erneut suchen</button>
 <p id="chosenPrinter">Die Suche benötigt keinen Code. Du kannst die Daten auch manuell eintragen.</p>
 ${field('name','Anzeigename',p?.name,'text','required maxlength="70" placeholder="z. B. Werkstatt"')}
 ${field('model','Modell auswählen oder eingeben',p?.model,'text','list="models" maxlength="50" required placeholder="z. B. P1S"')}
 <datalist id="models">${options(models)}</datalist>
 <label>Filamentzuführung<select name="feed">${options(['Extern','AMS','AMS Lite','AMS 2 Pro','AMS HT','Kombiniert'])}</select></label>
 ${field('firmware','Firmware (optional)',p?.firmware,'text','maxlength="50"')}</section>
 <section><h3>Lokalen Zugriff einrichten</h3><p>Prüfe die IP-Adresse am Drucker. Die Bambu Cloud kann eingeschaltet bleiben.</p>
 ${field('ip','IP-Adresse im Heimnetz',p?.ip,'text','required placeholder="192.168.1.42" inputmode="decimal"')}
 ${p?'':'<button type="button" class="accent" id="identifyPrinter">Seriennummer erkennen</button><p id="identityHint" role="status">Bei leerem Feld versucht Spulenwerk die Erkennung beim Weitergehen. Dafür wird nur die eingegebene IP kontaktiert, ohne Zugangscode.</p>'}
 ${field('serial',p?'Seriennummer':'Seriennummer (optional eingeben)',p?.serial,'text','pattern="[a-zA-Z0-9]{6,32}" '+(p?'readonly':'placeholder="Automatisch erkennen"'))}
 ${field('code','LAN-Zugangscode'+(p?' · leer lassen zum Beibehalten':''),'','password','autocomplete="new-password" pattern="[a-zA-Z0-9]{8,64}" '+(p?'':'required'))}
 <p>Der LAN-Code ist das Passwort für die lokale MQTT-Anmeldung. Die Seriennummer wählt den Statuskanal. Verwende niemals dein Bambu-Kontopasswort.</p></section>
 <section><h3>Angaben bestätigen</h3><article id="summary"></article>
 <p>Vergleiche IP und Seriennummer mit deinem Drucker. Bei der Erkennung merkt sich Spulenwerk das Zertifikat, bei manueller Eingabe ab der ersten erfolgreichen Anmeldung.</p>
 <label><input name="monitor" type="checkbox" ${p?.monitor?'checked':''}> Live-Überwachung automatisch starten</label>
 <p>Bei aktiver Live-Überwachung fragt Spulenwerk beim Verbinden den Gesamtstatus per MQTT ab (pushall, Port 8883) und lädt während des Drucks die Druckdatei per FTPS (990) zur virtuellen Layeranalyse. Der lokale Zugriff hängt von der Firmware ab.</p>
 <label id="once"><input name="test" type="checkbox" checked> Nach dem Speichern Verbindung testen</label>
 <p>Bei aktiver Überwachung kannst du anschließend Spulen zuordnen. Ohne eindeutige Verbrauchsdaten entsteht ein Prüffall.</p></section>
 <div class="row"><button type="button" id="back">Zurück</button><button class="primary" id="next">Weiter →</button></div></form>`)
 const form=$('#wizard'),next=$('#next'),back=$('#back'),close=modal.querySelector('[data-action="close"]')
 const groups=[...form.querySelectorAll('section')],fields=form.elements
 fields.feed.value=p?.feed||'Extern'
 fields.monitor.onchange=()=>$('#once').hidden=fields.monitor.checked
 fields.monitor.onchange()
 let step=0,detected=null,checking=false,selectedDevice=null
 searchPrinters(form,p,device=>{
  if(checking)return
  selectedDevice=device
  detected=null
  fields.code.value=''
  fields.ip.value=device.ip
  fields.serial.value=device.serial
  if(!p){
   fields.namedItem('name').value=device.name
   fields.model.value=device.model
   fields.firmware.value=''
   $('#identityHint').textContent='Beim Weitergehen prüft Spulenwerk die gemeldete Seriennummer am Druckerzertifikat.'
  }
  $('#chosenPrinter').textContent='Ausgewählt · '+device.name+' · '+device.ip+' · '+device.serial
 })
 fields.ip.addEventListener('input',()=>{
  if(!selectedDevice)return
  selectedDevice=null
  fields.code.value=''
  if(!p)fields.serial.value=''
  $('#chosenPrinter').textContent='IP manuell geändert.'
 })
 if(!p){
  fields.ip.oninput=()=>{
   if(detected)fields.serial.value=''
   detected=null
   $('#identityHint').textContent='Bei leerer Seriennummer erfolgt die Erkennung beim Weitergehen.'
  }
  fields.serial.oninput=()=>{
   selectedDevice=null
   $('#chosenPrinter').textContent='Manuelle Eingabe'
   detected=null
   $('#identityHint').textContent=fields.serial.value?'Manuelle Seriennummer':'Automatische Erkennung beim Weitergehen'
  }
  $('#identifyPrinter').onclick=()=>identify()
 }
 async function identify(){
  const ip=fields.ip.value.trim(),hint=$('#identityHint')||$('#chosenPrinter'),button=$('#identifyPrinter')
  if(!fields.ip.reportValidity()||checking)return false
  if(button)button.disabled=true
  checking=next.disabled=back.disabled=true
  fields.ip.readOnly=fields.serial.readOnly=true
  hint.textContent='Lese Druckerzertifikat …'
  try{
   const result=await api('printers/identify',{ip})
   if(!form.isConnected||!modal.open)return false
   if(selectedDevice&&result.serial!==selectedDevice.serial){
    notice('Seriennummer und Zertifikat passen nicht zusammen. Bitte die IP am Drucker prüfen.')
    return false
   }
   detected=result
   fields.serial.value=result.serial
   hint.textContent='Seriennummer erkannt. Bitte am Drucker vergleichen.'
   return true
  }catch(error){
   hint.textContent=error.message
   if(p)notice(error.message)
   fields.serial.focus()
   return false
  }finally{
   if(button)button.disabled=false
   checking=next.disabled=back.disabled=false
   fields.ip.readOnly=false
   fields.serial.readOnly=!!p
  }
 }
 function display(n){
  step=n
  modal.querySelector('.error')?.remove()
  groups.forEach((g,i)=>{
   g.hidden=i!==n
   g.querySelectorAll('input,select').forEach(el=>el.disabled=i!==n)
   form.querySelectorAll('.steps span')[i].classList.toggle('current',i===n)
  })
  back.hidden=n===0
  next.textContent=n===2?'Drucker speichern':'Weiter →'
  if(n===2)$('#summary').innerHTML=`<strong>${esc(fields.namedItem('name').value)}</strong><p>${esc(fields.model.value)} · ${esc(fields.feed.value)} · ${esc(fields.firmware.value)}</p>${esc(fields.ip.value)} · SN ${esc(fields.serial.value)}`
  modal.scrollTop=0
 }
 display(0)
 back.onclick=()=>display(step-1)
 const clear=()=>{fields.code.value='';modal.oncancel=null}
 modal.addEventListener('close',clear,{once:true})
 form.onsubmit=async e=>{
  e.preventDefault();e.stopPropagation()
  if(checking)return
  if(step===1){
   const ip=fields.ip.value.trim()
   if(!/^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(ip)||ip.split('.').length!==4||ip.split('.').some(s=>! /^(0|[1-9]\d{0,2})$/.test(s)||Number(s)>255))return notice('Bitte eine private IPv4-Adresse eingeben.')
  }
  if(step===1&&(!fields.serial.value.trim()||(selectedDevice&&!detected))&&!await identify())return
  if(step<2)return display(step+1)
  const data={}
  for(const key of ['name','model','feed','firmware','ip','serial','code'])data[key]=fields.namedItem(key).value.trim()
  if(!data.code)delete data.code
  if(detected&&data.serial===detected.serial)data.detected_pin=detected.detected_pin
  data.monitor=fields.monitor.checked
  data.test=!data.monitor&&fields.test.checked
  next.disabled=back.disabled=close.disabled=true
  modal.oncancel=e=>e.preventDefault()
  next.textContent=data.test?'Speichere und teste …':'Speichere …'
  try{
   const result=await api(p?'printers/'+p.id:'printers',data,p?'PUT':'POST')
   modal.close()
   await refresh()
   notice(data.monitor?'Live-Überwachung gestartet':result.error?'Gespeichert · Verbindung fehlgeschlagen':result.report?.received?'Druckerstatus empfangen':data.test?'MQTT verbunden · noch kein Druckbericht':'Drucker gespeichert')
  }catch(error){display(1);notice(error.message)}
  finally{next.disabled=back.disabled=close.disabled=false;modal.oncancel=null}
 }
}
