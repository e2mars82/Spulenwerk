// Kein Zugriff auf den Leser ohne ausdrücklichen Klick.
function phoneOrigin(){
 return /^(localhost|127\.|0\.0\.0\.0|\[::1\])/i.test(location.hostname)?'':location.origin
}
function phoneUrl(id){return phoneOrigin()+'/#nfc='+encodeURIComponent(id)}
function validTag(id){
 return typeof id==='string'&&id.length>0&&id.length<=120&&id===id.trim()&&!/[<>\x00-\x1f]/.test(id)
}
function tagFromUrl(value){
 const url=new URL(value)
 if(!['http:','https:'].includes(url.protocol)||url.pathname!=='/'||!url.hash.startsWith('#nfc='))return ''
 const id=decodeURIComponent(url.hash.slice(5))
 return validTag(id)?id:''
}
function eventTag(event){
 for(const record of event.message.records){
  if(!['url','absolute-url','text'].includes(record.recordType))continue
  const str=new TextDecoder(record.encoding||'utf-8').decode(record.data)
  if(/^https?:\/\//i.test(str)){
   const id=tagFromUrl(str)
   if(id)return id
  }
  if(str.startsWith('FS1:')||str.startsWith('FS2|')){
   const id=str.slice(4).split('|')[0]
   if(validTag(id))return id
  }
 }
 const serial=(event.serialNumber||'').replace(/[:-]/g,'').toLowerCase()
 if(!/^(?:[a-f0-9]{2}){4,10}$/.test(serial))throw Error('Keine eindeutige Kennung. Nutze die Waage, um einen Handy-Link zu schreiben.')
 return 'UID-'+serial
}
function openTag(id){
 if(!validTag(id))return notice('Ungültige NFC-Kennung.')
 const found=rolls.find(r=>r.nfc===id)
 if(found){
  if(found.maker==='Unbekannt'&&found.material==='Unbekannt'&&!found.archived)editor(found)
  else rollDetails(found)
 }else{
  editor()
  $('#editor').elements.nfc.value=id
  $('#editor').revealNfcInput?.()
  $('#editor').insertAdjacentHTML('afterbegin','<p>Neue NFC-Kennung erkannt. Ergänze die Rollendaten und speichere die Rolle.</p>')
 }
}
function bindAmsTag(assign){
 const target=$('#amsNfc'),button=$('#amsRead')
 target.onscan=id=>validTag(id)?assign(id):notice('Ungültige NFC-Kennung.')
 if(!button)return
 const abort=new AbortController()
 modal.addEventListener('close',()=>abort.abort(),{once:true})
 button.onclick=async()=>{
  button.disabled=true
  try{
   const reader=new NDEFReader()
   reader.onreading=event=>{
    if(!modal.open||!target.isConnected||abort.signal.aborted)return
    try{target.onscan(eventTag(event))}catch(err){notice(err.message)}
   }
   reader.onreadingerror=()=>notice('Tag nicht lesbar. Bitte erneut scannen.')
   await reader.scan({signal:abort.signal})
   button.textContent='Bereit für NFC-Tag …'
  }catch(err){
   if(!abort.signal.aborted){button.disabled=false;notice('NFC-Zugriff fehlgeschlagen. '+err.message)}
  }
 }
}
// Spulenwerk Android already forwards a read tag as #nfc=<identifier>.
// Explicitly arm the existing editor so that this scan fills that spool instead
// of opening (or creating) a different spool. No database write until Save.
const nativeNfc=()=>navigator.userAgent.includes('SpulenwerkNFC/')
function editorNfcField(r){
 const canAssign=nativeNfc()||canScan(), showInput=hasNfc(r)||!canAssign
 return '<div class="nfcEditor"><label for="editorNfcUid">NFC-Kennung</label>'+
  '<input id="editorNfcUid" name="nfc" type="text" maxlength="180" placeholder="Tag-ID oder UID-..." value="'+esc(r?.nfc)+'" '+(showInput?'':'hidden')+'>'+
  (canAssign?'<div class="nfcEditorActions" '+(showInput?'hidden':'')+'><button type="button" class="accent" id="editorNfcScan">NFC-Tag zuweisen</button><button type="button" class="quiet" id="editorNfcManual">Manuell eingeben</button></div><p id="editorNfcStatus" role="status" hidden></p>':'')+'</div>'
}
function bindEditorNfc(form,r){
 const button=form.querySelector('#editorNfcScan'),input=form.elements.nfc
 if(!button)return
 const manual=form.querySelector('#editorNfcManual'),actions=form.querySelector('.nfcEditorActions'),status=form.querySelector('#editorNfcStatus')
 let controller=null
 function message(text,error=false){
  status.hidden=!text
  status.textContent=text
  status.classList.toggle('warn',error)
 }
 function stop(){
  form.nfcScanActive=false
  controller?.abort()
  controller=null
  button.textContent='NFC-Tag zuweisen'
 }
 function reveal(){
  stop()
  actions.hidden=true
  input.hidden=false
 }
 form.cancelNfcScan=stop
 modal.addEventListener('close',stop,{once:true})
 // Also handle prefilled fields created by the regular scan-to-new-roll flow.
 form.revealNfcInput=reveal
 if(input.value.trim())reveal()
 manual.onclick=()=>{reveal();message('');input.focus()}
 form.onscan=id=>{
  if(!form.nfcScanActive||!form.isConnected||!modal.open)return
  if(!validTag(id)){message('Ungültige NFC-Kennung. Bitte erneut scannen.',true);return}
  const other=rolls.find(item=>item.nfc===id&&item.id!==r?.id)
  if(other){message('Dieser NFC-Tag gehört bereits zu Spule #'+other.id+'. Bitte einen freien Tag scannen.',true);return}
  input.value=id
  reveal()
  message('NFC-Tag erkannt. Zum Zuordnen speichern.')
 }
 button.onclick=async()=>{
  if(form.nfcScanActive){stop();message('Scan abgebrochen.');return}
  form.nfcScanActive=true
  button.textContent='Scan abbrechen'
  message('Halte den NFC-Tag an die Rückseite des Handys.')
  if(nativeNfc())return
  const scan=new AbortController()
  controller=scan
  try{
   const reader=new NDEFReader()
   reader.onreading=e=>{
    if(scan.signal.aborted||!form.nfcScanActive||!form.isConnected||!modal.open)return
    try{form.onscan(eventTag(e))}catch(err){message(err.message,true)}
   }
   reader.onreadingerror=()=>{if(!scan.signal.aborted)message('Tag nicht lesbar. Bitte erneut scannen.',true)}
   await reader.scan({signal:scan.signal})
  }catch(err){
   if(!scan.signal.aborted){stop();message('NFC-Zugriff fehlgeschlagen. '+err.message,true)}
  }
 }
}
function activeEditorNfc(){
 const form=modal.open&&$('#editor')
 return form?.nfcScanActive?form:null
}
function handleTagLink(){
 if(!revision||!location.hash.startsWith('#nfc='))return
 let id
 try{id=tagFromUrl(location.href)}catch{}
 history.replaceState(null,'',location.pathname+location.search)
 if(modal.open&&$('#amsNfc'))return $('#amsNfc').onscan(id)
 const editor=activeEditorNfc()
 if(editor)return editor.onscan(id)
 // Repeated native reads of the tag already shown in this editor need no prompt.
 if(modal.open&&$('#editor')&&id&&$('#editor').elements.nfc.value===id)return
 if(modal.open&&!confirm('Aktuellen Dialog schließen und gescannte Rolle öffnen?'))return
 openTag(id)
}
window.addEventListener('hashchange',()=>{
 if(!revision||!location.hash.startsWith('#nfc='))return
 if(modal.open&&($('#amsNfc')||activeEditorNfc()))handleTagLink()
 else refresh()
})
const canScan=()=>window.isSecureContext&&'NDEFReader' in window
function nfcMenu(id){
 if(!id && navigator.userAgent.includes('SpulenwerkNFC/')){
  notice('Halte den Tag an die Rückseite des Handys. Die App liest ihn automatisch.')
  return
 }
 const origin=phoneOrigin()
 const link=id&&origin?phoneUrl(id):''
 const available=canScan()
 show(id?'Handy-Link':'NFC scannen',`<p>Halte das Handy an einen vorbereiteten Tag und öffne den angezeigten Link. Auf dem iPhone erfolgt das Lesen außerhalb von Safari.</p>
 ${!id&&available?'<button id="readTag" class="primary">Scan starten</button>':''}
 ${!available?'<p>Für den direkten Scan im Browser verwende Chrome auf Android mit vertrauenswürdigem HTTPS. Links funktionieren auch ohne Scan-Button.</p>':''}
 ${!origin?'<p>Öffne Spulenwerk über eine Adresse, die das Handy im WLAN erreicht.</p>':''}
 ${link?`<label>Link als ersten NDEF-URL-Eintrag speichern<input readonly id="tagUrl" value="${esc(link)}"></label><p>Die Kennung verweist auf die Daten in Spulenwerk. Der Tag enthält keine Zugangsdaten.</p>
 <button id="copyTag">Link kopieren</button> ${available?'<button id="writeBlank">Auf leeren Tag schreiben</button>':''}`:''}
 ${!id&&origin?'<p>Für einen neuen Tag kannst du eine eindeutige Kennung vorbereiten. Nach dem ersten Öffnen des Links legst du die Rolle an.</p><button id="prepareTag">Neuen Tag vorbereiten</button>':''}
 <p>Ältere FS1-/FS2-Tags über Menü → Einstellungen → Geräte → Spule und NFC → Handy-Link schreiben umstellen.</p><p id="nfcStatus" role="status"></p>`)
 const output=$('#nfcStatus')
 if($('#prepareTag'))$('#prepareTag').onclick=()=>nfcMenu('SW-'+uid())
 if($('#copyTag'))$('#copyTag').onclick=async()=>{
  $('#tagUrl').select()
  try{await navigator.clipboard.writeText(link);output.textContent='Link kopiert.'}
  catch{output.textContent='Markierten Link über das Kontextmenü kopieren.'}
 }
 const abort=new AbortController()
 modal.addEventListener('close',()=>abort.abort(),{once:true})
 const signal=abort.signal
 function error(err){
  if(!signal.aborted)output.textContent=err.name==='NotAllowedError'?'NFC-Zugriff nicht erlaubt. Berechtigung und NFC-Einstellung prüfen.':'NFC nicht verfügbar oder Tag nicht kompatibel. '+err.message
 }
 if($('#readTag'))$('#readTag').onclick=async e=>{
  const button=e.currentTarget
  button.disabled=true
  if($('#prepareTag'))$('#prepareTag').disabled=true
  try{
   const reader=new NDEFReader()
   reader.onreadingerror=()=>{output.textContent='Tag nicht lesbar. Für alte Tags die Waage verwenden.'}
   reader.onreading=async event=>{
    if(signal.aborted)return
    let scanned
    try{scanned=eventTag(event)}catch(err){output.textContent=err.message;return}
    abort.abort()
    output.textContent='Rolle wird gesucht …'
    try{
     await refresh()
     if(output.isConnected&&modal.open)openTag(scanned)
    }catch{output.textContent='Verbindung fehlgeschlagen. Bitte erneut öffnen.'}
   }
   await reader.scan({signal})
   output.textContent='Leser aktiv. Halte den NFC-Tag an die Rückseite des Handys.'
  }catch(err){error(err);button.disabled=false;if($('#prepareTag'))$('#prepareTag').disabled=false}
 }
 if($('#writeBlank'))$('#writeBlank').onclick=async e=>{
  const button=e.currentTarget
  button.disabled=true
  try{
   output.textContent='Halte einen leeren, beschreibbaren NDEF-Tag an das Handy.'
   await new NDEFReader().write({records:[{recordType:'url',data:link}]},{overwrite:false,signal})
   output.textContent='Handy-Link geschrieben. Zum Öffnen den Tag erneut an das Handy halten.'
  }catch(err){error(err);button.disabled=false}
 }
}
