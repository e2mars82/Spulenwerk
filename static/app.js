const $=s=>document.querySelector(s), root=$('#root'), modal=$('#modal')
const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const num=v=>v.toLocaleString('de-DE',{maximumFractionDigits:2})
const wholeGrams=g=>Math.sign(g)*Math.round(Math.abs(g))||0
const formatGrams=g=>num(wholeGrams(g))+' g'
const exactGram=mg=>mg==null?'unbekannt':(mg/1000).toLocaleString('de-DE',{maximumFractionDigits:3})+' g'
const gram=mg=>mg==null?'unbekannt':formatGrams(mg/1000)
const uid=()=>crypto.getRandomValues(new Uint32Array(4)).join('-')
let rolls=[],trash=[],events=[],catalog,page='Bestand',timer,setup,selected,resolveId
const roll=id=>rolls.find(r=>r.id==id)
const name=r=>r?'#'+r.id+' · '+esc(r.material+' '+r.shade):'Unbekannt'
const low=r=>r.net!=null&&r.net<=r.warn
// Missing NFC IDs are independent of stock/archived state.
const hasNfc=r=>String(r?.nfc??'').trim().length>0
const themeKey='spulenwerk.theme'
let theme='dark'
try{if(localStorage.getItem(themeKey)==='light')theme='light'}catch{}
document.documentElement.dataset.theme=theme
function setTheme(value){
 theme=value==='light'?'light':'dark'
 document.documentElement.dataset.theme=theme
 try{localStorage.setItem(themeKey,theme)}catch{}
 for(const field of document.querySelectorAll('[data-theme-select]'))field.value=theme
}
function themeControl(){
 return '<label class="themeSetting">Design<select data-theme-select aria-label="Design"><option value="dark" '+(theme==='dark'?'selected':'')+'>Dunkel</option><option value="light" '+(theme==='light'?'selected':'')+'>Hell</option></select></label>'
}
document.addEventListener('change',e=>{
 if(e.target.matches('[data-theme-select]'))setTheme(e.target.value)
})
let brand='',inbox={unread:0,latest:0}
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
 const headers=currentUser?{'X-Account':String(currentUser.id)}:{}
 const res=await fetch('/api/'+path,body?{method,headers:{...headers,'Content-Type':'application/json','X-Filament':'1'},body:JSON.stringify(body)}:{signal,headers})
 if(res.status===401&&path!=='auth'){location.reload();throw Error('Sitzung abgelaufen')}
 if(res.status===204)return null
 const data=await res.json()
 if(path==='auth'&&res.status===429)lockLogin(data.blocked_until)
 if(!res.ok)throw Error(typeof data.detail==='string'?data.detail:'Bitte Eingaben und Zahlenbereiche prüfen.')
 return data
}
window.addEventListener('unhandledrejection',e=>notice(e.reason.message))
let lastVisit=Date.now(),unlockTimer
function lockLogin(until){
 const form=$('#login')
 if(!form||!until)return
 clearTimeout(unlockTimer)
 form.elements.password.disabled=true
 form.querySelector('button').disabled=true
 $('#loginWarning').textContent='IP-Adresse gesperrt bis '+new Date(until*1000).toLocaleString('de-DE')+'.'
 unlockTimer=setTimeout(()=>location.reload(),Math.max(1000,until*1000-Date.now()+1000))
}
async function renewVisit(){
 if(document.hidden||$('#login')||Date.now()-lastVisit<900000)return
 lastVisit=Date.now()
 try{if(!(await api('auth')).logged)location.reload()}catch{lastVisit=0}
}
for(const event of ['pointerdown','keydown','visibilitychange'])document.addEventListener(event,renewVisit,{passive:true})
let currentUser,accounts=[]
function accountEditor(user){
 const own=user===currentUser
 show(own?'Mein Konto':user?'Konto bearbeiten':'Konto anlegen',`
 ${field('username','Benutzername',user?.username||'','text','required maxlength="64" autocomplete="username" '+(user&&!own?'readonly':''))}
 ${own?field('current','Aktuelles Passwort','','password','required autocomplete="current-password"'):''}
 ${user&&!own?'<p>Änderungen beenden alle Sitzungen dieses Kontos.</p>':
 field('password',own?'Neues Passwort (optional)':'Neues Passwort','','password','minlength="10" maxlength="256" autocomplete="new-password" '+(!user?'required':''))+
 field('repeat','Passwort wiederholen','','password','autocomplete="new-password"')+
 '<p>Mindestens 10 Zeichen für ein neues Passwort. '+(own?'Zum Umbenennen nur den Namen ändern und mit dem aktuellen Passwort bestätigen. Danach neu anmelden.':'')+'</p>'}
 ${own?'':`<label><input type="checkbox" name="admin" ${user?.admin?'checked':''}> Administrator</label>
 <label><input type="checkbox" name="enabled" ${!user||user.enabled?'checked':''}> Konto aktiv</label>`}
 ${own?'':btn('adminAccess','Zurück')}`,own?'ownPassword':'accountEditor')
 if(!own)$('#accountEditor').dataset.uid=user?.id||''
}
let hmsSettings
async function showHms(){
 hmsSettings=await api('admin/hms')
 const rules=hmsSettings.rules
 show('HMS-Benachrichtigungen',`<p>Diese Regeln gelten für alle Konten. Normal meldet die App wie bisher. Stumme HMS-Hinweise bleiben ausschließlich im separaten Verlauf der Glocke, ohne Handy- oder Uhr-Benachrichtigung.</p>
 <div class="row">${btn('adminAccess','Zurück')}${btn('hmsNew','＋ Regel anlegen','accent')}</div>
 <div id="hmsList">${rules.map(r=>`<article><strong>HMS ${esc(r.code)}</strong>
 <p>${esc(r.comment||'Standardbeschreibung')}</p>
 <div class="row"><b>${r.silent?'Stumm':'Normal'}</b><div>${btn('hmsEdit:'+r.code,'Bearbeiten')} ${btn('hmsRemove:'+r.code,'Löschen','warn')}</div></div></article>`).join('')||'<p>Noch keine Regeln angelegt.</p>'}</div>`)
}
function hmsEditor(code){
 const rule=hmsSettings.rules.find(r=>r.code===code)
 const known=hmsSettings.known.filter(c=>!hmsSettings.rules.some(r=>r.code===c))
 show(rule?'HMS-Regel bearbeiten':'HMS-Regel anlegen',`
 ${!rule&&known.length?`<label>Bekannten Code übernehmen<select id="knownHms"><option value="">Manuell eingeben</option>${options(known)}</select></label>`:''}
 ${field('code','HMS-Fehlercode',rule?.code||'','text','required maxlength="40" placeholder="05000500-00010031" '+(rule?'readonly':''))}
 <label>Android-Benachrichtigung<select name="mode">
 <option value="normal">Normal · App-Meldung</option><option value="silent" ${rule?.silent?'selected':''}>Stumm – nur Meldungsverlauf</option></select></label>
 ${field('comment','Kurzbeschreibung (optional)',rule?.comment||'','text','maxlength="160" placeholder="z. B. Bambu Studio prüfen"')}
 <p>Normal: Benachrichtigung auf dem Handy und in der Glocke. Stumm: nur unter Stumme HMS im Meldungsverlauf; keine Übertragung an den Android-Benachrichtigungsdienst.</p>
 ${btn('adminHms','Zurück')}`,'hmsEditor')
 if($('#knownHms'))$('#knownHms').onchange=e=>$('#hmsEditor [name=code]').value=e.target.value
}
async function showAccess(){
 const data=await api('admin/access')
 accounts=await api('admin/users')
 const stamp=t=>new Date(t*1000).toLocaleString('de-DE')
 show('Administrationseinstellungen',`<div class="row"><h3>Benutzerverwaltung</h3>${btn('adminAdd','＋ Konto anlegen','accent')}</div>
 <p>Jedes Konto verwaltet einen eigenen Bestand, Drucker und Waagen. Administratoren verwalten zusätzlich Konten und Sicherungen.</p>
 <div id="userList">${accounts.map(u=>`<article><strong>${esc(u.username)}</strong> · ${u.admin?'Administrator':'Benutzer'} · ${u.enabled?'Aktiv':'Deaktiviert'}
 ${u.id===currentUser.id?btn('ownPassword','Mein Konto bearbeiten'):`<div class="row">${btn('adminEdit:'+u.id,'Bearbeiten')}${btn('adminDelete:'+u.id,'Löschen','warn')}</div>`}</article>`).join('')}</div>
 <div class="row"><h3>HMS-Benachrichtigungen</h3>${btn('adminHms','Regeln verwalten','accent')}</div>
 <h3>Anmeldeprotokoll</h3>
 <p>30 Tage ab dem letzten Besuch · IP-Sperre für 2 Stunden nach 5 Fehlversuchen</p>
 ${data.blocked.map(x=>`<p class="warn">${esc(x.ip)} gesperrt bis ${stamp(x.blocked_until)}</p>`).join('')}
 ${btn('adminAccess','Aktualisieren','accent')}
 <div id="accessLog">${data.entries.map(x=>`<div><time>${stamp(x.stamp)}</time><strong>${esc(x.ip)}</strong><div>${esc(x.description)}</div></div>`).join('')||'Noch keine Anmeldungen.'}</div>`)
}
async function start(){
 const status=await api('auth');setup=status.setup;currentUser=status.user
 brand=`<div class="brand"><i></i>Spulenwerk <small>v${esc(status.version)}</small></div>`
 if(status.logged)return refresh()
 root.innerHTML=`<section class="login"><div class="art">${brand}${spool()}<small>FILAMENTVERWALTUNG &nbsp; / &nbsp; LOKAL</small></div>
 <form id="login"><small>${setup?'ERSTEINRICHTUNG':'LOKALER ZUGANG'}</small><h1>${setup?'Willkommen':'Anmelden'}</h1>
 <p>${setup?'Lege dein Administratorkonto mit mindestens 10 Zeichen im Passwort an.':'Melde dich mit deinem persönlichen Benutzernamen an.'}</p>
 <label>Benutzername<input name="username" value="admin" required maxlength="64" autocomplete="username"></label>
 <label>Passwort<input type="password" name="password" required minlength="${setup?10:1}" maxlength="256" autocomplete="${setup?'new':'current'}-password"></label>
 <div id="loginWarning" class="warn" role="alert"></div>
 ${setup?'<label>Passwort wiederholen<input required name="repeat" type="password" autocomplete="new-password"></label>':''}
 ${themeControl()}<button class="primary">${setup?'Zugang einrichten':'Anmelden'} →</button></form></section>`
 try{
  const loginName=sessionStorage.getItem('loginName')
  if(!setup&&loginName)$('#login').elements.username.value=loginName
  sessionStorage.removeItem('loginName')
 }catch{}
 if(status.blocked_until)lockLogin(status.blocked_until)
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
  const previousInbox=inbox
  inbox=state.inbox||{unread:0,latest:0}
  const printerChange=JSON.stringify(printers)!==JSON.stringify(state.printers)
  ;({rolls,trash,events,printers,revision,catalog}=state)
  const action=location.hash.match(/^#action=(reviews|printer-([0-9]+))$/)
  if(action){
   history.replaceState(null,'',location.pathname)
   if(action[2]&&printers.some(p=>String(p.id)===action[2])){
    page='AMS'
    try{localStorage.setItem('ams.printer',action[2])}catch{}
   }
  }
  render(renderedPage===page,printerChange)
  if(action?.[1]==='reviews'){
   if(events.some(isPending))pendingCases()
   else notice('Keine offenen Prüffälle mehr.')
  }
  renderedPage=page
  updateRollDetail()
  const list=$('#inboxList')
  if(modal.open&&list&&(previousInbox.latest!==inbox.latest||previousInbox.unread!==inbox.unread||previousInbox.silent_count!==inbox.silent_count||previousInbox.silent_unread!==inbox.silent_unread))loadInbox(list)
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
  Log:'M5 3h14v18H5zM8 7h8M8 11h8M8 15h5',
  'MQTT-Log':'M3 12h4l3-8 4 16 3-8h4',
  Historie:'M3 5v5h5M3 10a9 9 0 1 1 2 8M12 7v5l4 2',
  Administration:'M12 2 3 6v6q0 6 9 10 9-4 9-10V6z M8 12l3 3 5-6',
  Papierkorb:'M3 6h18M9 6V3h6v3m-10 0 1 15h12l1-15M10 10v7m4-7v7',
  Abmelden:'M10 3H4v18h6M10 12h11m-5-5 5 5-5 5'
 }
 return `<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`
}
const mainTabs=['Bestand','AMS','Dashboard']
let tabSwipe=null
function swipeBlocked(){
 return modal.open||$('#accountMenu[open],.materialMenu[open]')||!window.getSelection()?.isCollapsed
}
root.addEventListener('touchstart',e=>{
 tabSwipe=null
 if(!mainTabs.includes(page)||e.touches.length!==1||swipeBlocked())return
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
 const target=mainTabs[mainTabs.indexOf(page)+(dx<0?1:-1)]
 if(target&&page!==target)$('header nav [data-action="'+target+'"]')?.click()
},{passive:true})
function paintBell(){
 const bell=$('#bell')
 if(!bell)return
 bell.setAttribute('aria-label','Benachrichtigungen · '+inbox.unread+' ungelesen')
 const badge=bell.querySelector('span')
 badge.hidden=!inbox.unread
 badge.textContent=inbox.unread>99?'99+':inbox.unread
}
async function loadInbox(list,before=0){
 const request=list.request=Symbol()
 const scope=list.dataset.scope||'important'
 const data=await api('notifications/history?scope='+scope+(before?'&before='+before:''))
 if(!modal.open||!list.isConnected||request!==list.request)return
 inbox={latest:data.latest,unread:data.unread,silent_count:data.silent_count||0,silent_unread:data.silent_unread||0}
 paintBell()
 updateInboxTools(list)
 const items=data.items.map(n=>{
  const stamp=new Date(n.stamp*1000)
  return `<div class="noticeTrack"><div class="noticeRow">
   <button class="inboxItem ${n.unread?'unread':''}" data-action="inboxOpen:${n.id}" data-target="${esc(n.target)}">
   <span><b>${esc(n.title)}</b><time datetime="${stamp.toISOString()}">${stamp.toLocaleString('de-DE',{dateStyle:'short',timeStyle:'short'})}</time></span>
   <span>${esc(n.text)}</span>${n.silent?'<small>Stumm</small>':''}</button>
   <button class="noticeDelete" data-action="inboxDelete:${n.id}" aria-label="Benachrichtigung löschen · ${esc(n.title)}" title="Benachrichtigung löschen">${menuIcon('Papierkorb')}</button>
   </div></div>`
 }).join('')
 if(!before)list.innerHTML=items||(scope==='silent'?'<p>Keine stummen HMS-Meldungen im Verlauf.</p>':'<p>Keine Benachrichtigungen im Verlauf.</p>')
 else list.insertAdjacentHTML('beforeend',items)
 const more=$('#inboxMore')
 more.hidden=!data.more
 more.dataset.action='inboxMore:'+(data.items.at(-1)?.id||0)
}
function updateInboxTools(list){
 const scope=list.dataset.scope||'important'
 const unread=scope==='silent'?inbox.silent_unread||0:inbox.unread||0
 $('#inboxCount').textContent=unread?unread+' ungelesen':'Alles gelesen'
 const all=$('#readAll')
 all.disabled=!unread;all.dataset.action='inboxRead:'+inbox.latest
 $('#clearInbox').disabled=!inbox.latest;$('#clearInbox').dataset.action='inboxClear:'+inbox.latest
 const silent=$('#inboxSilentCount')
 if(silent)silent.textContent=inbox.silent_count?' ('+inbox.silent_count+')':''
 for(const button of document.querySelectorAll('[data-inbox-scope]'))button.setAttribute('aria-pressed',String(button.dataset.inboxScope===scope))
}
function bindInboxSwipe(list){
 let drag=null
 list.onpointerdown=e=>{
  const item=e.target.closest('.inboxItem')
  if(!item||!e.isPrimary||e.button!==0)return
  drag={id:e.pointerId,x:e.clientX,y:e.clientY,row:item.closest('.noticeRow'),moving:false}
 }
 list.onpointermove=e=>{
  if(!drag||drag.id!==e.pointerId)return
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y
  if(!drag.moving){
   if(Math.max(Math.abs(dx),Math.abs(dy))<10)return
   if(Math.abs(dx)<1.5*Math.abs(dy)){drag=null;return}
   list.setPointerCapture(e.pointerId)
   drag.moving=true
   drag.limit=Math.min(100,drag.row.offsetWidth*.28)
  }
  drag.row.style.transform='translateX('+dx+'px)'
  drag.row.parentElement.classList.toggle('deleting',Math.abs(dx)>=drag.limit)
 }
 list.onpointerup=list.onpointercancel=list.onlostpointercapture=e=>{
  if(!drag||e.pointerId!==drag.id||(e.type==='lostpointercapture'&&e.target!==list))return
  const {moving,row,limit,x}=drag
  drag=null
  if(!moving)return
  row.style.transform=''
  row.parentElement.classList.remove('deleting')
  if(e.type==='pointerup'&&Math.abs(e.clientX-x)>=limit)row.querySelector('.noticeDelete').click()
 }
}
async function deleteInboxItem(list,button,id){
 const track=button.closest('.noticeTrack')
 if(track.inert)return
 track.inert=true
 try{
  inbox=await api('notifications/history/'+id,{},'DELETE')
  paintBell()
  if(!modal.open||!list.isConnected)return
  track.remove()
  if(!list.childElementCount)return loadInbox(list)
  updateInboxTools(list)
 }finally{track.inert=false}
}
async function inboxAction(action,id,button){
 if(action==='inbox'){
  show('Benachrichtigungen',`<div class="inboxTabs" role="group" aria-label="Meldungsverlauf"><button type="button" data-inbox-scope="important" aria-pressed="true">Wichtige Meldungen</button><button type="button" data-inbox-scope="silent" aria-pressed="false">Stumme HMS<span id="inboxSilentCount"></span></button></div><div class="row inboxTools"><span id="inboxCount">Lade Meldungen …</span>
   <button id="readAll" disabled>Alle als gelesen markieren</button>
   <button id="clearInbox" class="warn" disabled>Alle löschen</button></div>
   <div id="inboxList" data-scope="important"></div><button id="inboxMore" hidden>Ältere anzeigen</button>`)
  const list=$('#inboxList')
  bindInboxSwipe(list)
  for(const tab of document.querySelectorAll('[data-inbox-scope]'))tab.onclick=()=>{
   if(tab.dataset.inboxScope===list.dataset.scope)return
   list.dataset.scope=tab.dataset.inboxScope
   list.innerHTML='<p>Lade Meldungen …</p>'
   $('#inboxMore').hidden=true
   updateInboxTools(list)
   loadInbox(list)
  }
  return loadInbox(list)
 }
 const list=$('#inboxList')
 if(action==='inboxClear'){
  if(!confirm('Alle Meldungen dieses Kontos löschen, einschließlich stummer HMS sowie älterer und ungelesener Meldungen? Offene Prüffälle bleiben erhalten.'))return
  button.disabled=true
  try{
   inbox=await api('notifications/history?through='+Number(id),{},'DELETE')
   paintBell()
   if(modal.open&&list.isConnected)return await loadInbox(list)
  }finally{button.disabled=!inbox.latest}
  return
 }
 if(action==='inboxDelete')return deleteInboxItem(list,button,id)
 if(action==='inboxMore')return loadInbox(list,Number(id))
 inbox=await api('notifications/read',{id:Number(id),through:action==='inboxRead',scope:action==='inboxRead'?(list?.dataset.scope||'important'):'all'})
 paintBell()
 if(!modal.open||!list?.isConnected)return
 if(action==='inboxRead')return loadInbox(list)
 modal.close()
 const target=button.dataset.target
 if(target==='reviews'){
  await refresh()
  if(events.some(isPending))pendingCases()
  else notice('Keine offenen Prüffälle mehr.')
  return
 }
 const pid=target.match(/^printer-(\d+)$/)?.[1]
 if(!printers.some(p=>String(p.id)===pid))return notice('Dieser Drucker wurde entfernt.')
 try{localStorage.setItem('ams.printer',pid)}catch{}
 page='AMS'
 renderedPage=null
 await refresh()
}
function navigation(){
 const tabs=mainTabs
 const links=items=>items.map(t=>btn(t,(items===tabs?'':menuIcon(t))+t,page===t?'active':'')).join('')
 const group=(id,title,icon,content)=>'<details class="settingsGroup" name="spulenwerk-settings" id="'+id+'"><summary>'+menuIcon(icon)+title+'</summary><div class="settingsGroupBody">'+content+'</div></details>' 
 return `<header>${brand}<nav aria-label="Hauptnavigation">${links(tabs)}</nav>
 <div class="headerActions">
 <button id="bell" data-action="inbox" title="Benachrichtigungen" aria-haspopup="dialog">
 <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 8a6 6 0 0 0-12 0c0 6-2.5 6-2.5 9h17C20.5 14 18 14 18 8ZM10 20a2.3 2.3 0 0 0 4 0"/></svg>
 <span hidden></span></button>
 <details id="accountMenu"><summary class="${tabs.includes(page)?'':'active'}">
 <svg width="18" height="18" viewBox="0 0 20 20" aria-hidden="true"><path stroke="currentColor" stroke-width="2" stroke-linecap="round" d="M2 4h16M2 10h16M2 16h16"/></svg>Menü</summary>
 <div id="accountPanel">
 <details id="settingsMenu"><summary>${menuIcon('Einstellungen')}Einstellungen</summary>
 <div class="settingsGroups">
 ${group('accountSettings','Darstellung & Konto','Einstellungen',themeControl()+btn('ownPassword',menuIcon('Einstellungen')+'Mein Konto · '+esc(currentUser.username)))}
 ${group('stockSettings','Spulen & Bestand','Spulen',links(['Spulen','Spulentypen','Historie']))}
 ${group('deviceSettings','Geräte & Diagnose','Geräte',links(['Geräte','MQTT-Log']))}
 ${group('dataSettings','Daten & Verwaltung','Daten',links(['Daten'])+(currentUser.admin?btn('adminAccess',menuIcon('Administration')+'Administrationseinstellungen'):''))}
 </div></details>
 <a class="androidLink" href="/api/android.apk" download><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="6" y="2" width="12" height="20" rx="2"/><path d="M10 18h4M12 5v9m-4-4 4 4 4-4"/></svg>App herunterladen</a>
 ${btn('Papierkorb',menuIcon('Papierkorb')+'<span id="trashLabel"></span>','trashMenuEntry')}
 ${btn('logout',menuIcon('Abmelden')+'Abmelden','quiet')}</div></details></div></header>`
}
// Reset the collapsed navigation after every close; the next opening stays compact.
document.addEventListener('toggle',e=>{
 if(e.target.id==='accountMenu'&&!e.target.open){
  for(const node of e.target.querySelectorAll('details[open]'))node.open=false
 }
},true)
document.addEventListener('click',e=>{
 const menu=$('#accountMenu[open]')
 if(menu&&(!menu.contains(e.target)||e.target.closest('button,a')))menu.open=false
})
document.addEventListener('keydown',e=>{
 const menu=$('#accountMenu[open]')
 if(menu&&e.key==='Escape'){
  menu.open=false
  menu.querySelector('summary').focus()
 }
})
const euros=cents=>(cents/100).toLocaleString('de-DE',{style:'currency',currency:'EUR'})
function stockValue(active){
 let cents=0,count=0
 for(const r of active){
  if(r.price==null||r.net==null||!(r.initial>0))continue
  cents+=r.price*Math.min(1,r.net/r.initial)
  count++
 }
 const value=count||!active.length?euros(cents):'–'
 const coverage=count<active.length?`<span>${count} von ${active.length} Rollen bewertet</span>`:''
 return `<article class="stockValue" title="Kaufpreis × Restgewicht ÷ Originalfüllung. Rollen ohne vollständige Angaben sind ausgenommen."><div>Lagerwert${coverage}</div><strong>${value}</strong></article>`
}
const dockSize=new ResizeObserver(([entry])=>{
 document.documentElement.style.scrollPaddingTop=Math.ceil(entry.contentRect.height+8)+'px'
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
  dockSize.disconnect()
  dockSize.observe($('#dock'))
  window.scrollTo(0,0)
 }
 paintBell()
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
 <select id="nfcFilter" aria-label="NFC-Status"><option value="">Alle NFC-Status</option><option value="with">Mit NFC</option><option value="without">Ohne NFC</option></select>
 <select id="order" aria-label="Sortierung">${options(['Neueste zuerst','Restmenge ↑','Hersteller A–Z','Hersteller Z–A','Lagerort','Restmenge ↓'])}</select>
 <div id="weightFilter">
 <label><input id="weightActive" type="checkbox"> Restgewicht</label>
 <output for="weightMin weightMax"></output>
 <div class="weightTrack">
 <input type="range" id="weightMin" min="0" max="1000" step="1" value="0" aria-label="Untergrenze in Gramm">
 <input type="range" id="weightMax" min="0" max="1000" step="1" value="1000" aria-label="Obergrenze in Gramm">
 </div></div></div>
 <div id="bulk"><label><input type="checkbox" id="pickAll"> Alle Treffer</label>
 <small id="pickCount" aria-live="polite"></small><div id="bulkActions"></div></div>`
 view.innerHTML='<div id="cards"></div><h2>Letzte Drucke</h2><div id="recent"></div>'
 bindSelection($('#cards'))
 bindStockPanels()
 bindWeightFilter()
 }
 $('#summaryStats').innerHTML=`<div class="stats">${[['Aktive Rollen',active.length],['Nettobestand',gram(known.reduce((s,r)=>s+r.net,0))],['Niedriger Bestand',active.filter(low).length],['Druckaufträge',jobs.length]].map(([t,v])=>`<article>${t}<strong>${v}</strong></article>`).join('')}${stockValue(active)}</div>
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
 else if(page==='Dashboard')renderDashboard(view,update,printerChange)
 else if(page==='Historie')view.innerHTML=historyHtml(events)
 else if(page==='MQTT-Log')renderMqttLog(view,update)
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
    view.innerHTML='<article id="scaleLink"></article><article id="terminalLink"></article><div id="printers"></div>'
    scalePanel($('#scaleLink'))
    terminalPanel($('#terminalLink'))
   }
   if(!update||printerChange)$('#printers').innerHTML=devicesView()
 }
 else view.innerHTML=`<article><h2>Bestand exportieren</h2><p>Alle Rollen inklusive Archiv. Gewichte in mg, Preise in Cent.</p><a href="/api/export">CSV herunterladen ↓</a></article><article><h2>Persönliche Sicherung</h2><p>Nur dein Bestand, deine Geräte, Buchungen und dein Passwortprüfwert. Sicher aufbewahren.</p><a href="/api/backup">Mein Konto sichern ↓</a></article>`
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
function bindWeightFilter(){
 const box=$('#weightFilter'),active=$('#weightActive'),min=$('#weightMin'),max=$('#weightMax')
 function update(event){
  if(event?.target===active&&!active.checked){
   min.value=0
   max.value=1000
  }else if(event){
   active.checked=true
   if(min.valueAsNumber>max.valueAsNumber){
    if(event.target===min)min.value=max.value
    else max.value=min.value
   }
  }
  box.style.setProperty('--from',min.valueAsNumber/1000)
  box.style.setProperty('--to',max.valueAsNumber/1000)
  box.querySelector('output').textContent=formatGrams(min.valueAsNumber)+' – '+formatGrams(max.valueAsNumber)
  for(const input of [min,max])input.setAttribute('aria-valuetext',formatGrams(input.valueAsNumber))
 }
 box.oninput=update
 update()
}
function rollAssignments(){
 const assigned=new Map()
 for(const p of printers)for(const [key,id] of Object.entries(p.mapping?.slots||{})){
  if(id)assigned.set(Number(id),p.name+' · '+slotLabel(key))
 }
 return assigned
}
function cards(){
 const assigned=rollAssignments()
 const q=$('#search').value.toLowerCase(),m=selectedMaterials($('#material'),rolls),s=$('#status').selectedIndex,o=$('#order').selectedIndex
 const maker=$('#makerFilter').value,nfc=$('#nfcFilter').value
 const byWeight=$('#weightActive').checked,min=$('#weightMin').valueAsNumber,max=$('#weightMax').valueAsNumber
 const filters=[q,m.size,s,maker,nfc,byWeight].filter(Boolean).length
 $('#filterCount').textContent=filters?' · '+filters+' aktiv':''
 const list=rolls.filter(r=>{
  if(nfc==='with'&&!hasNfc(r)||nfc==='without'&&hasNfc(r))return false
  if(byWeight){
   if(r.net==null)return false
   const grams=wholeGrams(r.net/1000)
   if(grams<min||grams>max)return false
  }
  return !!r.archived===(s===2)&&(s!==1||low(r))&&(!m.size||m.has(r.material))&&(!maker||maker===r.maker)&&('#'+r.id+' '+[r.material,r.maker,r.shade,r.nfc,r.location,r.color].join(' ')).toLowerCase().includes(q)
 })
 if(o===1)list.sort((a,b)=>(a.net??Infinity)-(b.net??Infinity))
 if(o===2||o===3)list.sort((a,b)=>(o===2?1:-1)*collator.compare(a.maker,b.maker))
 if(o===4)list.sort((a,b)=>collator.compare(a.location,b.location))
 if(o===5)list.sort((a,b)=>(b.net??-Infinity)-(a.net??-Infinity))
 visibleRolls=list
 trimSelection(list)
 $('#cards').innerHTML=list.length?list.map(r=>{
 const pct=r.initial&&r.net!=null?Math.round(100*r.net/r.initial):null
 return `<article class="card"><div class="row"><label class="pickRoll"><input type="checkbox" data-pick-roll="${r.id}" aria-label="Spule #${r.id} auswählen"><small>${esc(r.maker)} · #${r.id}</small></label>${low(r)?'<b class="warn">Niedrig</b>':''}</div>
 <div class="info">${rollMedia(r)}<div><h2>${esc(r.material)}</h2>${esc(r.shade||r.color)}<p>${esc(r.location||'Kein Lagerort')}</p></div></div>
 ${assigned.has(r.id)?`<div class="stockSlot" title="Zugeordneter Drucker">
 <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 8h18M9 8v4l3 2 3-2V8M7 17h10"/></svg>
 <span>${esc(assigned.get(r.id))}</span></div>`:''}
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
 ${e.payload.partial_observation&&!e.issue?'<p class="partialNote">Druck nur teilweise beobachtet. Der Drucker hat den Abschluss bestätigt. Der gesamte Verbrauch wurde anhand des G-Codes geschätzt und abgebucht.</p>':''}
 ${e.lines.map(l=>`<p>${roll(l.roll)?name(roll(l.roll)):'#'+l.roll+' (Papierkorb)'} · ${esc(e.payload.lines?.find(x=>x.roll===l.roll)?.slot)} ${l.delta==null?'':(e.kind==='Verbrauch'?exactGram:gram)(l.delta)+' → '}${gram(l.balance)} ${e.kind==='Druck'?'(geschätzt)':''} ${l.cost==null?'':'· '+num(l.cost/100)+' €'} ${!roll(l.roll)||roll(l.roll).archived?'':btn('correct:'+l.roll,'Korrektur','quiet')}</p>`).join('')}
 <details><summary>Ereignis-ID</summary>${esc(e.id)} ${e.issue?esc(JSON.stringify(e.payload.lines)):''} ${esc(e.payload.resolves)} ${e.payload.review_reason?' · Geprüft und gebucht · '+esc(e.payload.review_reason):''}</details></article>`).join('')||'<p>Noch keine Einträge.</p>'
}
function show(title,html,form='',submit='Speichern'){
 $('#editor')?.cancelNfcScan?.()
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
// Use known product colour names from this account. Free text remains valid.
function setupShadeAutocomplete(input,entries){
 const normalize=value=>String(value??'').trim().toLocaleLowerCase('de-DE')
 const unique=new Map()
 for(const name of entries||[])if(normalize(name)&&!unique.has(normalize(name)))unique.set(normalize(name),String(name).trim())
 const values=[...unique.values()].sort(collator.compare)
 const label=input.closest('label'),wrap=document.createElement('div'),list=document.createElement('div')
 wrap.className='shadeAutocomplete';label.before(wrap);wrap.append(label,list)
 list.id='shadeSuggestions';list.className='shadeSuggestions';list.setAttribute('role','listbox');list.setAttribute('aria-label','Bekannte Farbnamen');list.hidden=true
 input.autocomplete='off';input.setAttribute('role','combobox');input.setAttribute('aria-autocomplete','list');input.setAttribute('aria-controls',list.id);input.setAttribute('aria-expanded','false')
 input.placeholder='Farbname eingeben'
 let matches=[],active=-1
 function close(){
  list.hidden=true;input.setAttribute('aria-expanded','false');input.removeAttribute('aria-activedescendant');active=-1
 }
 function highlight(index){
  active=index
  const options=[...list.children]
  options.forEach((option,i)=>option.setAttribute('aria-selected',String(i===index)))
  if(index>=0){input.setAttribute('aria-activedescendant',options[index].id);options[index].scrollIntoView({block:'nearest'})}
  else input.removeAttribute('aria-activedescendant')
 }
 function choose(index){
  if(matches[index]===undefined)return
  input.value=matches[index];input.focus();close()
  input.dispatchEvent(new Event('change',{bubbles:true}))
 }
 function suggest(){
  const q=normalize(input.value)
  if(q.length<2){close();return}
  matches=values.filter(value=>normalize(value).startsWith(q)&&normalize(value)!==q).slice(0,12)
  if(!matches.length){close();return}
  list.replaceChildren()
  matches.forEach((value,i)=>{
   const option=document.createElement('button')
   option.type='button';option.tabIndex=-1;option.id='shadeOption'+i;option.setAttribute('role','option');option.setAttribute('aria-selected','false')
   option.textContent=value
   option.addEventListener('pointerdown',e=>{if(e.pointerType==='mouse')e.preventDefault()})
   option.onclick=()=>choose(i)
   list.append(option)
  })
  active=-1;list.hidden=false;input.setAttribute('aria-expanded','true');input.removeAttribute('aria-activedescendant')
 }
 input.addEventListener('input',suggest)
 input.addEventListener('focus',suggest)
 wrap.addEventListener('focusout',()=>{
  setTimeout(()=>{if(!wrap.contains(document.activeElement))close()},150)
 })
 input.addEventListener('keydown',e=>{
  if(list.hidden)return
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){
   e.preventDefault();highlight(e.key==='ArrowDown'?(active+1)%matches.length:(active<0?matches.length-1:(active-1+matches.length)%matches.length))
  }else if(e.key==='Enter'&&active>=0){e.preventDefault();choose(active)}
  else if(e.key==='Escape'){e.preventDefault();e.stopPropagation();close()}
 })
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
// Keep the badge separate from the photo and generated SVG; never change image files.
function rollMedia(r){
 return '<div class="rollMedia">'+rollPicture(r)+(hasNfc(r)?'':'<span class="noNfcBadge" title="Kein NFC-Tag hinterlegt">Ohne NFC</span>')+'</div>'
}
function photoPanel(r,editing=false){
 const ids=r?.photos||[]
 const gallery=ids.length?`<img class="fullPhoto" src="${photoUrl(r,ids[0])}" alt="Spulenfoto">
 <div class="thumbnails">${ids.map((id,i)=>`<button type="button" data-image="${id}" aria-label="Foto ${i+1}" aria-pressed="${!i}"><img src="${photoUrl(r,id,true)}" alt=""></button>`).join('')}</div>`:
 (r?rollPicture(r):'')
 return `<section class="photoPanel">${gallery}
 <canvas hidden></canvas><div class="photoButtons">
 ${ids.length<10?`<button type="button" data-pick="camera">Foto aufnehmen</button><button type="button" data-pick="library">Bild auswählen</button>
 <input hidden type="file" accept="image/*" capture="environment" class="camera"><input hidden type="file" accept="image/*" class="library">`:'<small>10 von 10 Fotos</small>'}
 ${editing?'<button type="button" hidden class="cancelPhoto">Auswahl entfernen</button>':ids.length?'<button type="button" class="danger removePhoto">Foto löschen</button>':''}
 </div><small role="status"></small></section>`
}
function bindEyedropper(panel,form,canvas){
 const color=form.elements.color
 const image=panel.querySelector('.fullPhoto')
 const tools=document.createElement('div')
 tools.className='photoPicker'
 tools.innerHTML=`<button type="button" aria-pressed="false">Pipette</button>
 <output aria-live="polite"></output><button type="button" hidden>Zurücksetzen</button>
 <small hidden>Tippe auf das Filament im Foto.</small>`
 panel.querySelector('.photoButtons').after(tools)
 const [pick,undo]=tools.querySelectorAll('button')
 const swatch=tools.querySelector('output'),hint=tools.querySelector('small')
 let previous=color.value
 function preview(){
  swatch.textContent=color.value.toUpperCase()
  swatch.style.backgroundColor=color.value
  swatch.style.color=amsInk(color.value)
 }
 function toggle(active){
  pick.setAttribute('aria-pressed',String(active))
  panel.classList.toggle('sampling',active)
  hint.hidden=!active
 }
 pick.onclick=()=>toggle(hint.hidden)
 undo.onclick=()=>{
  color.value=previous
  undo.hidden=true
  preview()
  toggle(false)
 }
 color.oninput=preview
 function sample(e){
  if(hint.hidden)return
  const target=e.currentTarget,box=target.getBoundingClientRect()
  const w=target===canvas?canvas.width:target.naturalWidth,h=target===canvas?canvas.height:target.naturalHeight
  if(!w||!h)return
  // object-fit: contain leaves margins on portrait and panoramic photos.
  const scale=Math.min(box.width/w,box.height/h)
  const x=Math.floor((e.clientX-box.left-(box.width-w*scale)/2)/scale)
  const y=Math.floor((e.clientY-box.top-(box.height-h*scale)/2)/scale)
  if(x<0||y<0||x>=w||y>=h){hint.textContent='Bitte direkt ins Foto tippen.';return}
  const pixel=document.createElement('canvas')
  pixel.width=pixel.height=1
  const ctx=pixel.getContext('2d')
  ctx.drawImage(target,x,y,1,1,0,0,1,1)
  const rgba=ctx.getImageData(0,0,1,1).data
  if(!rgba[3]){hint.textContent='Bitte eine sichtbare Farbe auswählen.';return}
  if(undo.hidden)previous=color.value
  color.value='#'+Array.from(rgba.slice(0,3),v=>v.toString(16).padStart(2,'0')).join('')
  undo.hidden=false
  preview()
  hint.textContent='Farbe übernommen. Zum Ändern erneut tippen.'
 }
 canvas.onclick=sample
 if(image)image.onclick=sample
 preview()
 return ()=>{
  for(const el of panel.querySelectorAll('.fullPhoto,.thumbnails,.spool'))el.hidden=!canvas.hidden
  tools.hidden=!image&&canvas.hidden
  if(tools.hidden)toggle(false)
 }
}
function bindPhotos(r,form=null){
 const panel=modal.querySelector('.photoPanel')
 const status=panel.querySelector('[role=status]'),canvas=panel.querySelector('canvas')
 let pid=r?.photos?.[0]
 const updatePicker=form?bindEyedropper(panel,form,canvas):null
 updatePicker?.()
 for(const b of panel.querySelectorAll('[data-image]'))b.onclick=()=>{
  pid=Number(b.dataset.image)
  panel.querySelector('.fullPhoto').src=photoUrl(r,pid)
  for(const item of panel.querySelectorAll('[data-image]'))item.setAttribute('aria-pressed',String(item===b))
 }
 async function update(data){
  if(data)await api('rolls/'+r.id+'/photos',{photo:data})
  else await api('rolls/'+r.id+'/photos/'+pid,{},'DELETE')
  await refresh()
  if(panel.isConnected&&modal.open&&roll(r.id))rollDetails(roll(r.id),true)
 }
 const remove=panel.querySelector('.removePhoto')
 if(remove)remove.onclick=async()=>{
  if(confirm('Dieses Foto endgültig löschen?'))await update(null)
 }
 const cancel=panel.querySelector('.cancelPhoto')
 if(cancel)cancel.onclick=()=>{
  form.pendingPhoto=null
  canvas.hidden=cancel.hidden=true
  updatePicker()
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
    const prepared=document.createElement('canvas')
    prepared.width=Math.max(1,Math.round(bitmap.width*scale))
    prepared.height=Math.max(1,Math.round(bitmap.height*scale))
    prepared.getContext('2d').drawImage(bitmap,0,0,prepared.width,prepared.height)
    bitmap.close()
    if(!panel.isConnected||!modal.open)return
    const data=prepared.toDataURL('image/jpeg',0.85).split(',')[1]
    if(!data||data.length>4000000)throw Error('Bitte ein kleineres Foto auswählen.')
    canvas.width=prepared.width
    canvas.height=prepared.height
    canvas.getContext('2d').drawImage(prepared,0,0)
    canvas.hidden=false
    if(form){
     form.pendingPhoto=data
     cancel.hidden=false
     updatePicker()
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
function rollSummary(r){
 const color=amsColor(r.color)
 const percent=r.initial>0&&r.net!=null?Math.round(100*r.net/r.initial):null
 const consumed=r.initial!=null&&r.net!=null&&r.initial>=r.net?gram(r.initial-r.net):'–'
 const field=(label,value)=>`<div><dt>${label}</dt><dd>${esc(value||'–')}</dd></div>`
 const price=r.price==null?'–':euros(r.price)
 return `<section class="rollHero">
 <div class="rollIdentity">${rollMedia(r)}<div>
 <small>${esc(r.maker||'–')}</small><strong>${esc(r.material||'–')}</strong>
 <div class="shadeChip"><i style="background:${color||'transparent'}"></i>${esc(r.shade||'–')} <code>${color.toUpperCase()||'–'}</code></div></div></div>
 <div class="row"><small>Füllgrad</small><b>${percent==null?'–':percent+' %'}</b></div>
 <div class="fillTrack"><div style="width:${Math.min(100,Math.max(0,percent||0))}%;background:${color||'var(--mint)'}"></div></div>
 <dl class="rollWeights">${field('Bestand',gram(r.net))+field('Originalfüllung',gram(r.initial))+field('Verbraucht',consumed)}</dl></section>
 <div id="rollSlots">${rollSlots(r)}</div>
 <dl class="rollFacts">${field('Spulentyp',r.spool)+field('Lagerort',r.location)+field('Kaufdatum',r.bought?.split('-').reverse().join('.'))+field('Kaufpreis',price)+field('NFC-Kennung',hasNfc(r)?r.nfc:'Ohne NFC')+field('Durchmesser',r.diameter?num(r.diameter)+' mm':'–')}</dl>
 <div class="rollNotes"><small>Notizen</small><div>${esc(r.notes||'–')}</div></div>`
}
function rollSlots(r){
 const slots=[]
 for(const p of printers)for(const [key,id] of Object.entries(p.mapping?.slots||{})){
  if(id!=r.id)continue
  const live=p.monitor&&liveReports[p.id]
  const usage=live?.online&&live.consumption
  const active=live?.online&&['RUNNING','PAUSE','PAUSED'].includes(live.report?.gcode_state)
  const rows=active&&!usage?.finished&&(usage?.slotRows||usage?.rows)?.filter(row=>row.slot===key)
  const used=rows?.length?rows.reduce((sum,row)=>sum+row.used,0):null
  const status=used!=null?`Laufender Druck · ${virtualMass(used)} verbraucht${r.net==null?'':' · '+gram(Math.max(0,r.net-used))+' Rest'} (virtuell)`:
    active?'Laufender Druck · Verbrauch unbekannt':!live?.online?'Keine Live-Daten':'Kein laufender Druck'
  slots.push(`<div><b>${esc(p.name)}</b> · ${esc(slotLabel(key))}<small>${status}</small></div>`)
 }
 return slots.join('')||'<small>Keinem Drucker zugeordnet</small>'
}
function rollEvents(r){
 return events.filter(e=>e.lines.some(l=>l.roll===r.id)||e.payload.lines?.some(l=>l.roll===r.id))
}
function rollHistory(r){
 const list=rollEvents(r)
 const recent=[]
 for(const e of list){
  if(e.kind!=='Druck')continue
  const used=e.lines.reduce((sum,l)=>l.roll===r.id&&l.delta<0?sum-l.delta:sum,0)
  if(!used)continue
  const date=new Date(e.stamp.replace(' ','T')+'Z').toLocaleDateString('de-DE',{day:'2-digit',month:'2-digit',year:'2-digit'})
  recent.push(`<div><time>${date}</time><span>${esc(e.title)}${e.result&&e.result!=='Fertig'?' · '+esc(e.result):''}${e.payload.partial_observation?'<small>Teilweise beobachtet · G-Code gesamt</small>':''}</span><b>${virtualMass(used)}</b></div>`)
  if(recent.length===5)break
 }
 return `<h3>Letzte Drucke</h3><div class="rollRecent">${recent.join('')||'<small>Noch kein Druckverbrauch gebucht.</small>'}</div>
 <details class="rollAll"><summary>Gesamte Historie (${list.length})</summary><div></div></details>`
}
modal.addEventListener('toggle',e=>{
 if(!e.target.matches('.rollAll[open]'))return
 const r=roll(e.target.closest('.rollDetail').dataset.roll)
 if(r)e.target.lastElementChild.innerHTML=historyHtml(rollEvents(r))
},true)
function updateRollDetail(){
 const panel=$('dialog[open] .rollDetail')
 if(!panel)return
 const r=roll(panel.dataset.roll)
 if(!r)return modal.close()
 const all=panel.querySelector('.rollAll').open
 panel.querySelector('.rollSummary').innerHTML=rollSummary(r)
 panel.querySelector('.rollHistory').innerHTML=rollHistory(r)
 panel.querySelector('.rollAll').open=all
}
function rollDetails(r,photosOpen=false){
 const id=r.id
 show('Spule #'+id,`<div class="rollDetail" data-roll="${id}">
 <div class="rollSummary">${rollSummary(r)}</div>
 <div class="rollHistory">${rollHistory(r)}</div>
 <details class="rollGallery" ${photosOpen?'open':''}><summary>Fotos (${r.photos?.length||0}) · Aufnehmen und verwalten</summary>${photoPanel(r)}</details>
 <div class="rollActions">${btn('edit:'+id,'Bearbeiten','accent')+(r.nfc?btn('nfc-link:'+id,'Handy-Link'):'')+btn('archive:'+id,r.archived?'Aktivieren':'Archivieren')+(r.archived?'':btn('correct:'+id,'Korrektur')+btn('manual:'+id,'Manueller Verbrauch buchen','accent'))}<button type="button" class="danger" data-action="discard:${id}" data-version="${r.version}">Spule löschen</button></div></div>`)
 bindPhotos(r)
 if(!$('#amsBoard,#printers')&&printers.some(p=>p.monitor)){
  clearTimeout(printerTimer)
  refreshPrinters()
 }
}
function editor(r){
 selected=r
 const f=(k,t,def='',type='text',attr='')=>{
  let value=r?r[k]:def
  if(r&&value!=null&&units[k])value=units[k]===1000?wholeGrams(value/1000):value/units[k]
  return field(k,t,value,type,attr)
 }
 show(r?'Rolle bearbeiten':'Neue Rolle',`${photoPanel(r,true)}<div class="grid">
 ${f('maker','Hersteller *','','text','required')+f('material','Material *','PLA','text','required')+f('shade','Farbname')+f('color','Farbe (HEX)','#36d3ae','color')+f('diameter','Durchmesser (mm) *',1.75,'number','required')+editorNfcField(r)+f('initial','Originalfüllung (g)',1000,'number')+(r?'':f('net','Aktueller Rest (g)','','number'))+f('spool','Spulentyp')+f('tare','Leergewicht (g)','','number')+f('warn','Warnschwelle (g) *',100,'number','required')+f('location','Lagerort')+f('price','Kaufpreis (€)','','number')+f('bought','Kaufdatum','','date')}
 </div><label>Notizen<textarea name="notes">${esc(r?.notes)}</textarea></label><p>Leere Gewichte bleiben unbekannt. ${r?'Restbestand über Korrektur ändern.':''}</p>`,'editor')
 const form=$('#editor')
 if(r)for(const k of ['initial','tare','warn'])form.elements[k].originalMg=r[k]
 bindPhotos(r,form)
 bindEditorNfc(form,r)
 setupChoice(form.elements.maker,catalog.makers)
 setupChoice(form.elements.material,catalog.materials)
 setupShadeAutocomplete(form.elements.shade,catalog.shades||rolls.map(item=>item.shade))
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
function reviewPrint(item){
 const lines=item.payload.lines||[]
 show('Druck prüfen',`<strong>${esc(item.title)}</strong><p>${esc(item.issue)}</p>
 <p>Prüfe Spulen und Verbrauch. Mit der Bestätigung werden alle angezeigten Mengen vom aktuellen Bestand abgezogen.</p>
 <div id="reviewLines"></div>
 <button type="button" id="addReviewLine">＋ Spule</button>
 ${btn('correctCase:'+encodeURIComponent(item.id),'Restbestand korrigieren','quiet')}`,'reviewPrint','Geprüft – alles okay')
 const form=$('#reviewPrint'),list=$('#reviewLines')
 form.dataset.id=item.id
 function add(line={}){
  const row=document.createElement('div')
  row.className='reviewLine'
  row.dataset.slot=line.slot||''
  row.innerHTML=`<small>${esc(line.slot||'Spule')}</small>${picker(line.roll)}
    <label>Verbrauch (g)<input name="amount" type="number" step="0.001" min="0.001" max="1000000" required value="${line.amount?line.amount/1000:''}"></label>
    <button type="button" class="quiet">Entfernen</button>`
  row.querySelector('select').required=true
  row.querySelector('button').onclick=()=>{if(list.children.length>1)row.remove()}
  list.append(row)
 }
 if(lines.length)lines.forEach(add)
 else add()
 $('#addReviewLine').onclick=()=>{if(list.children.length<32)add()}
}
function consumptionAmount(value){
 const text=value.trim()
 return /^\d+(?:[.,]\d{1,3})?$/.test(text)?Math.round(Number(text.replace(',','.'))*1000):0
}
function consumptionError(r,amount){
 if(!r||r.archived)return 'Bitte eine aktive Spule wählen.'
 if(!amount||amount>1000000000)return 'Bitte eine positive Grammzahl eingeben, z. B. 14,7.'
 if(r.net==null)return 'Restbestand unbekannt. Bitte zuerst über Korrektur eintragen.'
 return amount>r.net?'Verbrauch übersteigt den Restbestand von '+exactGram(r.net)+'.':''
}
function booking(a,id){
 selected=roll(id)
 resolveId=a==='resolve'?decodeURIComponent(id):null
 const use=a==='use'||a==='manual'
 if(use&&(!selected||selected.archived))return notice('Spule nicht mehr aktiv.')
 const title=use?'Verbrauch':'Korrektur'
 const target=a==='manual'?`<p><b>${name(selected)}</b> · ${esc(selected.maker)} · ${exactGram(selected.net)} verfügbar</p><input type="hidden" name="roll" value="${selected.id}">`:picker(selected?.id)
 show(use?'Manueller Verbrauch buchen':title,
 (resolveId?'<p>Prüfe alle betroffenen Rollen. Korrigiere weitere Rollen einzeln in der Historie. Diese Buchung schließt den Prüffall.</p>':'')+target+
 (use?'<label>Verbrauch (g)<input name="amount" type="text" inputmode="decimal" placeholder="z. B. 14,7" required autofocus maxlength="16"></label><p id="afterConsumption" aria-live="polite"></p>':field('amount','Neuer Nettobestand (g)','','number','required'))+
 field('title','Bezeichnung / Grund',use?'Manueller Verbrauch':title,'text','required'),'booking','Verbindlich buchen')
 const form=$('#booking')
 form.dataset.kind=title
 form.dataset.key=uid()
 if(use)form.oninput=()=>{
  const r=roll(form.elements.roll.value),amount=consumptionAmount(form.elements.amount.value)
  $('#afterConsumption').textContent=consumptionError(r,amount)||'Rest nach Buchung · '+exactGram(r.net-amount)
 }
}
document.addEventListener('click',async e=>{
 const button=e.target.closest('[data-action]');if(!button)return
 const [a,id]=button.dataset.action.split(':'),r=roll(id)
 if(a.startsWith('inbox'))return inboxAction(a,id,button)
 if(a==='bulk')return bulkAction(id)
 if(a==='trashBulk')return trashBulk(id)
 if(['discard','restore','purge'].includes(a))return trashAction(a,id,button)
 if(a==='dashboard-ams'){
  if(!printers.some(p=>String(p.id)===id))return notice('Drucker nicht mehr vorhanden.')
  try{localStorage.setItem('ams.printer',id)}catch{}
  page='AMS';renderedPage=null;return refresh()
 }
 if(a.startsWith('printer-'))return printerAction(a,id,button)
 if(a.startsWith('spool-'))return spoolAction(a,id)
 if(a==='close')modal.close()
 else if(a==='adminAccess')await showAccess()
 else if(a==='adminHms')await showHms()
 else if(a==='hmsNew'||a==='hmsEdit')hmsEditor(id)
 else if(a==='hmsRemove'){
  if(confirm('Regel für HMS '+id+' löschen und die Standardmeldung wiederherstellen?')){
   await api('admin/hms/'+id,{},'DELETE')
   await showHms()
  }
 }
 else if(a==='ownPassword')accountEditor(currentUser)
 else if(a==='adminAdd')accountEditor()
 else if(a==='adminEdit')accountEditor(accounts.find(u=>u.id===Number(id)))
 else if(a==='adminDelete'){
  const u=accounts.find(u=>u.id===Number(id))
  if(confirm('Konto „'+u.username+'“ endgültig löschen? Konten mit Spulen oder Geräten können nur deaktiviert werden.')){
   await api('admin/users/'+id,{},'DELETE');await showAccess()
  }
 }
 else if(a==='logout'){await api('logout',{});location.reload()}
 else if(a==='new'||a==='edit')editor(r)
 else if(a==='detail'){
  if(!r)return notice('Spule nicht mehr vorhanden.')
  rollDetails(r)
 }
 else if(a==='nfc-scan')nfcMenu()
 else if(a==='nfc-link')nfcMenu(r.nfc)
 else if(a==='archive'){
 const {id:rid,net,product,photos,...data}=r;data.archived=!r.archived
 await api('rolls/'+rid,data,'PUT');modal.close();await refresh()
 }else if(a==='resolve'&&events.find(e=>e.id===decodeURIComponent(id))?.kind==='Druck'){
  reviewPrint(events.find(e=>e.id===decodeURIComponent(id)))
 }else if(a==='correctCase')booking('resolve',id)
 else if(['use','manual','correct','resolve'].includes(a))booking(a,id)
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
 await api('auth',{setup,username:d.username,password:d.password})
 currentUser=(await api('auth')).user
 }else if(form.id==='hmsEditor'){
  await api('admin/hms',{code:d.code,comment:d.comment,silent:d.mode==='silent'})
  return await showHms()
 }else if(form.id==='accountEditor'||form.id==='ownPassword'){
  if(d.password!==d.repeat)return notice('Passwörter stimmen nicht überein.')
  if(form.id==='ownPassword'){
   await api('password',{current:d.current,username:d.username,password:d.password})
   try{sessionStorage.setItem('loginName',d.username)}catch{}
   return location.reload()
  }
  const uid=form.dataset.uid
  await api('admin/users'+(uid?'/'+uid:''),{username:d.username,password:d.password,admin:fd.has('admin'),enabled:fd.has('enabled')},uid?'PUT':'POST')
  return await showAccess()
 }else if(form.id==='reviewPrint'){
  const lines=Array.from(form.querySelectorAll('.reviewLine'),row=>({
   roll:Number(row.querySelector('select').value),slot:row.dataset.slot,
   amount:Math.round(Number(row.querySelector('input').value)*1000)
  }))
  await api('events/review',{id:form.dataset.id,action:'approve',lines})
  modal.close()
  await refresh()
  if(events.some(isPending))pendingCases()
  else notice('Geprüft · '+virtualMass(lines.reduce((sum,line)=>sum+line.amount,0))+' abgebucht')
  return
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
 const amount=kind==='Verbrauch'?consumptionAmount(d.amount):Math.round(Number(d.amount)*1000)
 if(kind==='Verbrauch'){
  const error=consumptionError(roll(d.roll),amount)
  if(error)return notice(error)
 }
 const lines=[{roll:Number(d.roll),amount}]
 const res=await api('events',{id:form.dataset.key,kind,title:d.title,lines,resolves:resolveId})
 modal.close();notice(res.issue||(res.duplicate?'Bereits gebucht':kind==='Verbrauch'?exactGram(amount)+' von Spule #'+d.roll+' abgebucht':'Buchung gespeichert'))
 }
 modal.close();await refresh()
 }finally{button.disabled=form.id==='login'&&form.elements.password.disabled}
})
start()
