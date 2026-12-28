
// Read-only overview of every configured printer. Uses the same live reports
// and layer analysis as AMS; never books stock or sends printer commands.
const dashboardActiveStates=new Set(['PREPARE','RUNNING','PAUSE','PAUSED'])
const dashboardStates={PREPARE:'Vorbereitung',RUNNING:'Druck läuft',PAUSE:'Pausiert',PAUSED:'Pausiert',FINISH:'Fertig',FAILED:'Fehler',CANCELLED:'Abgebrochen',IDLE:'Bereit'}
const dashboardNumber=value=>typeof value==='number'&&Number.isFinite(value)&&value>=0
const dashboardMass=mg=>!dashboardNumber(mg)?'–':mg>0&&mg<1000?num(mg)+' mg':(mg/1000).toLocaleString('de-DE',{maximumFractionDigits:1})+' g'
function dashboardAllocation(v){
 if(!Array.isArray(v?.rows)||!v.rows.length)return null
 const slots=new Map()
 const add=(slot,used,total,label,key=slot)=> {
  const result=slots.get(key)||{slot,used:0,total:0,label}
  result.used+=used;result.total+=total;slots.set(key,result)
 }
 for(const [index,row] of v.rows.entries()){
  if(!dashboardNumber(row.used)||!dashboardNumber(row.total)||row.used>row.total)return null
  const slot=typeof row.slot==='string'&&row.slot&&row.via!=='Widerspruch'?row.slot:null
  add(slot,row.used,row.total,row.material||'Werkzeug T'+(row.tool??index),slot||'unknown:'+index)
 }
 // Same conservation rule as split_refills in layer_watch.py: allocate the
 // amount from a tool exactly once, exhausting earlier spools before the last.
 const links=new Map(),dest=new Set()
 let valid=true
 for(const x of v.refills||[]){
  if(!x.old||!x.new||x.old===x.new||links.has(x.old)||dest.has(x.new)||!dashboardNumber(x.amount)){valid=false;break}
  links.set(x.old,x);dest.add(x.new)
 }
 const unresolved=(keys)=>{
  for(const k of keys){
   const item=slots.get(k)
   if(item){item.slot=null;item.label='Spulenwechsel nicht eindeutig'}
  }
 }
 if(!valid)unresolved([...slots.keys()])
 else{
  const visited=new Set()
  for(const start of links.keys()){
   if(dest.has(start))continue
   const chain=[],keys=[start]
   let k=start
   while(links.has(k)&&!visited.has(k)){
    visited.add(k);const x=links.get(k);chain.push(x);k=x.new;keys.push(k)
   }
   const present=keys.filter(key=>slots.has(key))
   if(present.length!==1){unresolved(keys);continue}
   const item=slots.get(present[0]);slots.delete(present[0])
   let used=item.used,total=item.total
   for(const x of chain){
    const u=Math.min(used,x.amount),t=Math.min(total,x.amount)
    add(x.old,u,t,item.label);used-=u;total-=t
   }
   add(k,used,total,item.label)
  }
  if(visited.size!==links.size)unresolved([...slots.keys()])
 }
 const result=[...slots.values()]
 if(dashboardNumber(v.used)&&Math.abs(result.reduce((sum,r)=>sum+r.used,0)-v.used)>1)return null
 if(dashboardNumber(v.total)&&Math.abs(result.reduce((sum,r)=>sum+r.total,0)-v.total)>1)return null
 return result
}
function dashboardCost(p,v){
 const allocations=dashboardAllocation(v)
 if(!allocations)return null
 const sum={used:0,total:0,unknownUsed:0,unknownTotal:0}
 const rows=allocations.map(row=>{
  const item=row.slot&&roll(p.mapping?.slots?.[row.slot])
  const costPerMg=item&&!item.archived&&dashboardNumber(item.price)&&dashboardNumber(item.initial)&&item.initial>0?item.price/item.initial:null
  const usedCost=row.used===0?0:costPerMg==null?null:row.used*costPerMg
  const totalCost=row.total===0?0:costPerMg==null?null:row.total*costPerMg
  if(usedCost===null)sum.unknownUsed+=row.used
  else sum.used+=usedCost
  if(totalCost===null)sum.unknownTotal+=row.total
  else sum.total+=totalCost
  const tray=row.slot&&liveReports[p.id]?.report?.slots?.[row.slot]
  return {...row,item,usedCost,totalCost,material:item?.material||tray?.material||row.label,color:amsColor(item?.color)||amsColor(tray?.color)}
 })
 return {...sum,rows}
}
function dashboardMoney(value,unknown=0){
 if(!dashboardNumber(value))return '–'
 if(unknown>0)return value>0?'≥ '+euros(value):'–'
 return euros(value)
}
function dashboardStatus(p,failed){
 if(!p.monitor)return {label:p.error?'Abruf fehlgeschlagen':'Manuell',kind:p.error?'error':'manual',report:p.report||{},live:null}
 const live=liveReports[p.id]
 if(failed)return {label:'Abruf fehlgeschlagen',kind:'error',report:{},live:null}
 if(!live)return {label:'Warte auf Live-Daten',kind:'manual',report:{},live:null}
 if(!live.online)return {label:'Offline',kind:'offline',report:{},live:null}
 const report=live.report||{},state=report.gcode_state
 const kind=state==='RUNNING'?'running':state==='PREPARE'||state==='PAUSED'||state==='PAUSE'?'paused':state==='FAILED'||state==='CANCELLED'?'error':state==='IDLE'||state==='FINISH'?'ready':'manual'
 return {label:dashboardStates[state]||'Live · warte auf Druckbericht',kind,report,live}
}
function dashboardMetric(label,value,key,detail=''){
 return '<div class="dashboardMetric" data-metric="'+key+'"><span>'+label+'</span><strong>'+esc(value)+'</strong>'+(detail?'<small>'+esc(detail)+'</small>':'')+'</div>'
}
function dashboardMaterialDetails(cost){
 if(!cost)return ''
 const missing=cost.unknownUsed||cost.unknownTotal
 return '<details class="dashboardMaterial"><summary>Materialaufteilung ('+cost.rows.length+')</summary>'+
  '<div class="dashboardMaterials">'+cost.rows.map(r=>'<div class="dashboardMaterialRow"><div class="dashboardMaterialName">'+
   (r.color?'<i style="background:'+r.color+'"></i>':'')+'<b>'+esc(r.material||'Unbekannt')+'</b><small>'+esc(r.slot?slotLabel(r.slot)+(r.item?' · #'+r.item.id:' · keine Spule'):r.label)+'</small></div>'+
   '<div><small>Bisher / geplant</small><span>'+dashboardMass(r.used)+' / '+dashboardMass(r.total)+'</span><span>'+dashboardMoney(r.usedCost)+' / '+dashboardMoney(r.totalCost)+'</span></div></div>').join('')+'</div>'+
  (missing?'<p class="dashboardHint">Bei '+dashboardMass(cost.unknownTotal)+' der geplanten Menge fehlt eine eindeutige Spulenzuordnung oder der Preis bzw. die Originalfüllung.</p>':'')+'</details>'
}
function dashboardCard(p,failed){
 const s=dashboardStatus(p,failed),r=s.report,live=s.live
 const active=!!live&&dashboardActiveStates.has(r.gcode_state)
 const finished=!!live&&r.gcode_state==='FINISH'
 const hasJob=active||finished
 const v=hasJob?live.consumption:null
 const cost=dashboardCost(p,v)
 const progress=hasJob&&r.mc_percent!=null&&Number.isFinite(Number(r.mc_percent))?Math.max(0,Math.min(100,Number(r.mc_percent))):null
 const layer=hasJob?(r.layer_num??v?.current??null):null
 const count=hasJob?(r.total_layer_num||v?.count||null):null
 const checked=live?.checked||(!p.monitor?p.checked:null)
 const timestamp=checked?new Date(String(checked).includes('T')?checked:String(checked).replace(' ','T')+'Z'):null
 const preview=hasJob?previewImage(p,live):''
 const filename=hasJob?(r.subtask_name||v?.file||r.gcode_file||'Druckdaten werden geladen'):''
 const hint=!live?(p.monitor?'Keine aktuellen Live-Daten.':'Live-Überwachung unter Geräte aktivieren.'):hasJob&&!v?.rows?'Verbrauchsdaten noch nicht verfügbar.':''
 const reportLabel=!p.monitor&&r.gcode_state?'<small>Letzter Abruf: '+esc(dashboardStates[r.gcode_state]||r.gcode_state)+'</small>':''
 return '<div class="dashboardCardHead"><div><h2>'+esc(p.name)+'</h2><small>'+esc(p.model||'3D-Drucker')+'</small></div>'+
  '<span class="dashboardBadge '+s.kind+'">'+esc(s.label)+'</span></div>'+
  '<div class="dashboardPreview">'+(preview||'')+'<div class="dashboardPreviewPlaceholder" '+(preview?'hidden':'')+'>'+
  '<svg viewBox="0 0 48 48" width="48" height="48" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><rect x="7" y="6" width="34" height="36" rx="4"/><path d="M7 14h34M14 35h20M16 28l8-12 8 12zM24 28v5"/></svg>'+
  '<span>'+esc(hasJob?'Keine Druckvorschau':s.kind==='ready'?'Kein laufender Druck':s.label)+'</span></div></div>'+
  '<div class="dashboardJob"><small>'+esc(finished?'Letzter Druck':active?'Aktueller Druck':'Druckauftrag')+'</small><b>'+esc(filename||'–')+'</b></div>'+
  '<div class="dashboardProgress"><div><span>Fortschritt</span><strong>'+(progress==null?'–':num(progress)+' %')+'</strong></div>'+
  '<progress max="100" value="'+(progress??0)+'" aria-label="Druckfortschritt"></progress><div><span>Layer</span><b data-metric="layer">'+esc(layer??'–')+' / '+esc(count??'–')+'</b></div></div>'+
  (hasJob?printTime(r,r.remaining_checked||live.checked):'')+
  '<div class="dashboardMetrics">'+
  dashboardMetric('Material bisher',dashboardMass(v?.used),'used')+
  dashboardMetric('Material geplant',dashboardMass(v?.total),'total')+
  dashboardMetric('Materialkosten bisher',dashboardMoney(cost?.used,cost?.unknownUsed),'cost-used',cost?.unknownUsed?'Preis oder Zuordnung fehlt':'')+
  dashboardMetric('Materialkosten geplant',dashboardMoney(cost?.total,cost?.unknownTotal),'cost-total',cost?.unknownTotal?'Preis oder Zuordnung fehlt':'')+'</div>'+
  dashboardMaterialDetails(cost)+
  (hint?'<p class="dashboardHint">'+esc(v?.message||hint)+'</p>':'')+reportLabel+
  '<div class="dashboardCardFoot"><small>'+esc(timestamp&&!Number.isNaN(timestamp.getTime())?'Stand '+timestamp.toLocaleTimeString('de-DE',{hour:'2-digit',minute:'2-digit'}):'Noch kein Status')+'</small>'+
  btn('dashboard-ams:'+p.id,'AMS öffnen','accent')+(!p.monitor?btn('printer-status:'+p.id,'Status abrufen'):'')+'</div>'
}
function paintDashboard(failed=false){
 const board=$('#dashboardGrid')
 if(!board)return
 const statuses=printers.map(p=>dashboardStatus(p,failed))
 const stats=[['Drucker',printers.length],['Aktiv',statuses.filter(s=>['running','paused'].includes(s.kind)).length],['Bereit / fertig',statuses.filter(s=>s.kind==='ready').length],['Ohne Live',statuses.filter(s=>!s.live).length]]
 const summary=$('#dashboardStats')
 const html=stats.map(([label,value])=>'<article><span>'+label+'</span><strong>'+value+'</strong></article>').join('')
 if(summary.lastHtml!==html){summary.innerHTML=html;summary.lastHtml=html}
 const signature=JSON.stringify(printers.map(p=>p.id))
 if(board.dataset.printers!==signature){
  board.dataset.printers=signature
  board.replaceChildren()
  for(const p of printers){const el=document.createElement('article');el.className='dashboardCard';el.dataset.printer=String(p.id);board.append(el)}
  if(!printers.length)board.innerHTML='<article class="empty"><h2>Noch keine Drucker eingerichtet</h2><p>Verbinde einen Drucker unter Einstellungen → Geräte & Diagnose.</p>'+btn('printer-new','Drucker einrichten','primary')+'</article>'
 }
 for(const p of printers){
  const card=board.querySelector('[data-printer="'+p.id+'"]')
  const expanded=card.querySelector('.dashboardMaterial')?.open
  updateLiveBox(card,dashboardCard(p,failed))
  const detail=card.querySelector('.dashboardMaterial')
  if(detail&&expanded)detail.open=true
 }
}
function renderDashboard(view,update,printerChange){
 if(!update)view.innerHTML='<p class="dashboardIntro">Live-Status aller Drucker. Materialverbrauch aus der Layeranalyse; Kosten aus Kaufpreis und Originalfüllung zugeordneter Spulen. Fehlende Daten bleiben offen.</p><div id="dashboardStats" class="dashboardStats"></div><div id="dashboardGrid" class="dashboardGrid"></div>'
 paintDashboard()
 if(!update||printerChange){
  clearTimeout(printerTimer)
  if(printers.some(p=>p.monitor))printerTimer=setTimeout(refreshPrinters,0)
 }
}
document.addEventListener('error',e=>{
 if(e.target.matches?.('#dashboardGrid .previewButton img')){
  const button=e.target.closest('.previewButton')
  button.hidden=true
  const placeholder=button.nextElementSibling
  if(placeholder)placeholder.hidden=false
 }
},true)

