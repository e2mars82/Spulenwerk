let printers=[]
function devicesView(){
 return `<div class="row"><h2>Bambu Lab</h2>${btn('printer-new','＋ Drucker einrichten','primary')}</div>
 <p>Status auf Abruf über das lokale Netzwerk. Die Abfrage verändert keinen Filamentbestand.</p>
 ${printers.length?`<div class="grid">${printers.map(printerCard).join('')}</div>`:
 '<article><small>ERSTEINRICHTUNG</small><h2>Deinen ersten Drucker verbinden</h2><p>Halte IP-Adresse, Seriennummer und LAN-Zugangscode vom Drucker bereit. Der Assistent führt dich in drei Schritten durch die Einrichtung.</p></article>'}`
}
function printerCard(p){
 const r=p.report
 const states={RUNNING:'Druck läuft',PAUSE:'Pausiert',FINISH:'Abgeschlossen',FAILED:'Fehler',IDLE:'Bereit',PREPARE:'Vorbereitung'}
 const status=p.error?'Verbindung fehlgeschlagen':!p.checked?'Noch nicht geprüft':r.received?'Status empfangen':'MQTT verbunden · kein Druckbericht'
 const details=[states[r.gcode_state]||r.gcode_state,r.subtask_name,r.mc_percent!=null?r.mc_percent+' %':'',r.nozzle_temper!=null?'Düse '+r.nozzle_temper+' °C':'',r.bed_temper!=null?'Bett '+r.bed_temper+' °C':''].filter(Boolean)
 return `<article><small>${esc(p.model)} · ${esc(p.feed)}</small><h2>${esc(p.name)}</h2>
 <p>${esc(p.ip)} · SN ${esc(p.serial)} ${p.firmware?'· FW '+esc(p.firmware):''}</p>
 <strong class="${p.error?'warn':''}">${status}</strong>
 <p>${esc(p.error||details.join(' · ')||(p.checked&&!r.received?'Seriennummer und LAN-Freigabe prüfen oder später erneut abrufen.':''))}</p>
 ${p.checked?`<p>Letzte Abfrage · ${new Date(p.checked.replace(' ','T')+'Z').toLocaleString('de-DE')}</p>`:''}
 ${btn('printer-status:'+p.id,'Status abrufen','accent')+btn('printer-edit:'+p.id,'Bearbeiten')+btn('printer-remove:'+p.id,'Entfernen','quiet')}</article>`
}
async function printerAction(action,id,button){
 const p=printers.find(x=>x.id==id)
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
function printerWizard(p){
 const models=['A1','A1 mini','P1P','P1S','P2S','X1','X1 Carbon','X1E','H2D','H2S','H2C']
 show(p?'Drucker bearbeiten':'Bambu Lab einrichten',`<form id="wizard" autocomplete="off">
 <div class="steps"><span>1 · Drucker</span><span>2 · Netzwerk</span><span>3 · Prüfen</span></div>
 <section><h3>Drucker benennen</h3><p>Wähle einen eindeutigen Namen, damit du mehrere Geräte unterscheiden kannst.</p>
 ${field('name','Anzeigename',p?.name,'text','required maxlength="70" placeholder="z. B. Werkstatt"')}
 ${field('model','Modell auswählen oder eingeben',p?.model,'text','list="models" maxlength="50" required placeholder="z. B. P1S"')}
 <datalist id="models">${options(models)}</datalist>
 <label>Filamentzuführung<select name="feed">${options(['Extern','AMS','AMS Lite','AMS 2 Pro','AMS HT','Kombiniert'])}</select></label>
 ${field('firmware','Firmware (optional)',p?.firmware,'text','maxlength="50"')}</section>
 <section><h3>Lokalen Zugriff einrichten</h3><p>Öffne am Drucker die Netzwerk- und Geräteinformationen. Übernimm die private IPv4-Adresse, die Seriennummer des Druckers und den LAN-Code. Die Menünamen variieren je nach Modell.</p>
 ${field('ip','IP-Adresse im Heimnetz',p?.ip,'text','required placeholder="192.168.1.42" inputmode="decimal"')}
 ${field('serial','Seriennummer',p?.serial,'text','required pattern="[a-zA-Z0-9]{6,32}" '+(p?'readonly':''))}
 ${field('code','LAN-Zugangscode'+(p?' · leer lassen zum Beibehalten':''),'','password','autocomplete="new-password" pattern="[a-zA-Z0-9]{8,64}" '+(p?'':'required'))}
 <p>Verwende den Gerätecode, kein Bambu-Kontopasswort. Richte den Drucker nur in einem vertrauenswürdigen Netzwerk ein.</p></section>
 <section><h3>Angaben bestätigen</h3><article id="summary"></article>
 <p>Beim ersten Test vertraut Spulenwerk dem Zertifikat an dieser IP. Prüfe die Adresse direkt am Drucker. Spätere Verbindungen prüfen das gespeicherte Zertifikat.</p>
 <label><input name="test" type="checkbox" checked> Nach dem Speichern Verbindung testen</label>
 <p>Spulenwerk liest über MQTT/TLS auf Port 8883. Der Test dauert bis zu 15 Sekunden. Auch bei einem Fehler bleibt das Profil gespeichert.</p></section>
 <div class="row"><button type="button" id="back">Zurück</button><button class="primary" id="next">Weiter →</button></div></form>`)
 const form=$('#wizard'),next=$('#next'),back=$('#back'),close=modal.querySelector('[data-action="close"]')
 const groups=[...form.querySelectorAll('section')],fields=form.elements
 fields.feed.value=p?.feed||'Extern'
 let step=0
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
  if(step===1){
   const ip=fields.ip.value.trim()
   if(!/^(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)/.test(ip)||ip.split('.').length!==4||ip.split('.').some(s=>! /^(0|[1-9]\d{0,2})$/.test(s)||Number(s)>255))return notice('Bitte eine private IPv4-Adresse eingeben.')
  }
  if(step<2)return display(step+1)
  const data={}
  for(const key of ['name','model','feed','firmware','ip','serial','code'])data[key]=fields.namedItem(key).value.trim()
  if(!data.code)delete data.code
  data.test=fields.test.checked
  next.disabled=back.disabled=close.disabled=true
  modal.oncancel=e=>e.preventDefault()
  next.textContent=data.test?'Speichere und teste …':'Speichere …'
  try{
   const result=await api(p?'printers/'+p.id:'printers',data,p?'PUT':'POST')
   modal.close()
   await refresh()
   notice(result.error?'Gespeichert · Verbindung fehlgeschlagen':result.report?.received?'Druckerstatus empfangen':data.test?'MQTT verbunden · noch kein Druckbericht':'Drucker gespeichert')
  }catch(error){display(1);notice(error.message)}
  finally{next.disabled=back.disabled=close.disabled=false;modal.oncancel=null}
 }
}
