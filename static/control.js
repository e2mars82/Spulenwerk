function scaleController(box){
 const q=s=>box.querySelector(s)
 const labels={measure:'Wiegen',tare:'Tara setzen',scan:'NFC lesen',save:'Nettogewicht speichern',write:'NFC beschreiben',sync:'Bestand synchronisieren',wake:'Display wecken',spool:'Spulentyp übernehmen',minutes:'Displayzeit setzen',decimals:'Nachkommastellen',factor:'Kalibrierfaktor',time:'Uhrzeit abgleichen',led:'Status-LED'}
 const command=k=>`<button type="button" data-scale="${k}" ${k==='save'?'class="primary"':''}>${labels[k]}</button>`
 box.innerHTML=`<div class="row"><label>Gekoppelte Waage<select id="chooseScale"></select></label><button id="scaleName">Umbenennen</button></div>
 <p id="online"></p><div id="controls" hidden>
 <div class="grid readings"><div>Brutto<strong id="gross"></strong></div><div>Netto<strong id="net"></strong></div></div>
 <p id="chip"></p><p id="currentRoll"></p>
 <div class="commands">${['measure','tare','scan','save'].map(command).join('')}</div>
 <p id="outcome" role="status"></p>
 <details><summary>Spule und NFC</summary>
 <label>Spulentyp und Leergewicht<select id="type"></select></label>
 ${command('spool')}${command('write')}<button type="button" class="accent" data-scale="link">Handy-Link schreiben</button>
 <p>Handy-Links öffnen die Rolle auf Android und iPhone. Die Waage benötigt Firmware 6.5. Ein vorhandener Link bleibt beim Wiegen erhalten.</p></details>
 <p id="clockStatus"></p>
 <details><summary>Uhrzeit, Anzeige und Sensor</summary><div class="commands">${['time','wake','minutes','decimals','factor','led'].map(command).join('')}</div></details>
 <div class="commands">${command('sync')}<a id="local" target="_blank" rel="noopener noreferrer">Waagen-WebUI ↗</a></div>
 </div>`
 const choice=q('#chooseScale'),controls=q('#controls'),type=q('#type')
 let list='',last=null,timer,epoch=0,sending=false
 const path=id=>'scales/'+encodeURIComponent(id)
 const weight=v=>v==null?'–':formatGrams(v)
 async function poll(){
  clearTimeout(timer)
  const id=choice.value,seq=++epoch
  if(!id||!box.isConnected)return
  try{
   const s=await api(path(id)+'/control')
   if(epoch!==seq)return
   last=s
   controls.hidden=!s.online
   q('#online').textContent=s.online?`Verbunden · Firmware ${s.firmware} · Akku ${s.battery} % · ${s.ip}`:
    'Keine aktuellen Daten. Waage einschalten und Verbindung prüfen. Fernsteuerung ab Firmware 6.3.'
   if(s.online){
    const r=s.roll,valid=r&&s.current&&s.writable,net=r&&s.gross!=null?s.gross-r.spoolWeight:null
    q('#gross').textContent=weight(s.gross)
    q('#clockStatus').textContent='Waagenuhr · '+(s.clock||'–')+(s.syncAge==null?' · Zeitabgleich ausstehend':' · Abgleich vor '+Math.floor(s.syncAge/60)+' Min.')
    q('[data-scale=led]').textContent=s.led?'Status-LED ausschalten':'Status-LED einschalten'
    q('#net').textContent=weight(net)
    q('#chip').textContent=s.nfc?'NFC · '+s.nfc:s.reader?'Kein NFC-Tag erkannt':'NFC-Leser nicht bereit'
    q('#currentRoll').textContent=r?`${r.maker} · ${r.material} · ${r.spoolType} · Leergewicht ${weight(r.spoolWeight)} · Bestand ${weight(r.weight)}`:'Zum Speichern eine synchronisierte NFC-Rolle auflegen.'
    q('#outcome').textContent=s.pending?(labels[s.pending]||'Handy-Link')+' · warte auf Bestätigung …':s.feedback||''
    if(!s.current||!s.writable)q('#outcome').textContent+=' · Bestand noch nicht synchronisiert'
    q('#local').href='http://'+s.ip+'/'
    const key=JSON.stringify([s.nfc,s.spools])
    if(type.dataset.key!==key){
     type.replaceChildren(...s.spools.map(t=>new Option(t.name+' · '+weight(t.weight),t.name,false,t.name===r?.spoolType)))
     type.dataset.key=key
    }
    for(const b of controls.querySelectorAll('button')){
     const a=b.dataset.scale
     b.disabled=!!(s.pending||sending||(!['wake','time'].includes(a)&&!s.writable)||
       (['save','write','link','spool'].includes(a)&&!valid)||(a==='link'&&!s.phoneLinks)||
       (a==='save'&&(net==null||net<0||s.gross>=5000))||
       (a==='tare'&&(s.nfc||s.gross==null)))
    }
   }
  }catch(err){
   if(epoch===seq){last=null;controls.hidden=true;q('#online').textContent=err.message}
  }finally{if(epoch===seq&&box.isConnected)timer=setTimeout(poll,1500)}
 }
 choice.onchange=()=>{
  last=null;controls.hidden=true;type.dataset.key=''
  q('#scaleName').disabled=!choice.value
  q('#online').textContent=choice.value?'Verbindung wird geprüft …':'Bitte eine Waage auswählen.'
  poll()
 }
 q('#scaleName').onclick=async()=>{
  const id=choice.value,name=prompt('Anzeigename für '+id+' (leer zum Zurücksetzen)')
  if(name===null)return
  await api(path(id)+'/label',{name},'PUT')
  notice('Anzeigename gespeichert')
 }
 controls.onclick=async e=>{
  const action=e.target.dataset.scale,s=last,id=choice.value
  if(!action||!s?.online||sending)return
  const data={action,boot:s.boot,nfc:s.nfc,revision:s.revision}
  if(action==='link'){
   if(!phoneOrigin())return notice('Öffne Spulenwerk über die LAN-Adresse des Servers, nicht über localhost.')
   data.origin=phoneOrigin()
   if(!confirm(title+'Handy-Link für '+s.nfc+' schreiben?\n'+phoneUrl(s.nfc)+'\nVorhandene Tag-Daten werden ersetzt. Nur eigene beschreibbare Tags verwenden.'))return
  }
  if(action==='led')data.value=s.led?0:1
  const title=choice.selectedOptions[0].text+' · '
  if(['tare','save'].includes(action))data.value=s.gross
  if(action==='tare'&&!confirm(title+'Ist die Plattform leer? Nullpunkt jetzt setzen?'))return
  if(action==='save'&&!confirm(title+weight(s.gross-s.roll.spoolWeight)+' netto für '+s.nfc+' übernehmen?'))return
  if(action==='write'&&!confirm(title+'Gespeicherte Daten auf Tag '+s.nfc+' schreiben? Bisherige Tag-Daten werden überschrieben.'))return
  if(action==='spool'){
   data.spool=type.value
   if(!confirm(title+type.selectedOptions[0].text+' für '+s.nfc+' einstellen? Danach erneut wiegen.'))return
  }
  if(['minutes','decimals','factor'].includes(action)){
   const hint={minutes:'Minuten bis zum Abschalten (0–1440, 0 = immer an)',decimals:'Nachkommastellen (0 oder 1)',factor:'HX711-Kalibrierfaktor (nur bei bekannter Kalibrierung ändern)'}
   const input=prompt(title+hint[action],s[action])
   if(!input?.trim())return
   data.value=Number(input.replace(',','.'))
  }
  sending=true
  try{
   await api(path(id)+'/control',data)
   if(id===choice.value)q('#outcome').textContent='Auftrag übermittelt …'
  }catch(err){notice(err.message)}
  finally{sending=false;poll()}
 }
 return devices=>{
  const key=JSON.stringify(devices.map(d=>[d.device,d.label]))
  if(key===list)return
  list=key;box.hidden=!devices.length
  const old=choice.value
  choice.replaceChildren(new Option('Waage auswählen',''),...devices.map(d=>new Option(d.label?d.label+' · '+d.device:d.device,d.device)))
  choice.value=devices.some(d=>d.device===old)?old:(!old&&devices.length===1?devices[0].device:'')
  choice.onchange()
 }
}
