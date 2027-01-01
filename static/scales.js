function scalePanel(panel){
  panel.innerHTML=`<small>ESP32 · LOKALES NETZ</small>
    <div class="row"><h2>Filamentwaagen</h2><button class="primary" id="startPair">Pairing starten</button></div>
    <div id="remoteScale" hidden></div>
    <p>Auf dem Touchscreen der Waage „Spulenwerk“ antippen und die Kopplung starten. Ab Firmware 7.2 wird das integrierte AMS-Terminal mitgekoppelt.
    Neue NFC-Rollen werden übernommen. Nach der Kopplung werden Änderungen in beide Richtungen übertragen.</p>
    <p id="capacity"></p><button id="previewScale">Daten für die Waage ansehen</button>
    <p role="status" id="pairInfo"></p><div id="nearby"></div><div id="linked"></div>`
  const info=panel.querySelector('#pairInfo'), start=panel.querySelector('#startPair')
  const near=panel.querySelector('#nearby'), linked=panel.querySelector('#linked')
  const updateScales=scaleController(panel.querySelector('#remoteScale'))
  panel.querySelector('#previewScale').onclick=async()=>{
    const data=await api('scales/inventory')
    show('Waagenbestand',`<p>Aktive Rollen mit NFC-Kennung und bekanntem Nettogewicht. Angezeigt wird der nächste Serverstand, keine Live-Messung.</p>
      ${data.rolls.map(r=>`<article><small>${esc(r.id)}</small><h3>${esc(r.maker)} · ${esc(r.material)}</h3>
      <p><span style="display:inline-block;background:${r.color};width:18px;height:12px"></span> ${esc(r.color)} · ${esc(r.spoolType)} · leer ${formatGrams(r.spoolWeight)}</p>
      <strong>${formatGrams(r.weight)} netto</strong> · vorher ${formatGrams(r.previous)}</article>`).join('')||'<p>Keine passenden Rollen vorhanden.</p>'}
      <h3>Spulenarten</h3><p>${data.spools.map(s=>esc(s.name)+' · '+formatGrams(s.weight)).join(' / ')}</p>
      <h3>Hersteller</h3><p>${esc(data.makers.join(', '))}</p>
      <h3>Materialien</h3><p>${esc(data.materials.join(', '))}</p>`)
  }
  pairingPanel(panel,'scales',info,start,near,linked,updateScales)
}

function terminalPanel(panel){
  panel.innerHTML=`<small>ESP32 · NFC</small>
    <div class="row"><h2>AMS-Terminals</h2><button class="primary" id="startTerminal">Terminal koppeln</button></div>
    <p>Waagen mit integriertem AMS unter „Filamentwaagen“ koppeln. Am eigenständigen Terminal „Koppeln“ antippen. Fingerabdruck vergleichen und die achtstellige PIN vom Display eingeben.</p>
    <p role="status"></p><div class="nearby"></div><div class="linked"></div>`
  pairingPanel(panel,'terminals',panel.querySelector('[role=status]'),panel.querySelector('button'),
    panel.querySelector('.nearby'),panel.querySelector('.linked'))
}

function pairingPanel(panel,base,info,start,near,linked,updateScales){
  const terminal=base==='terminals'
  let timer, busy=false, result=''
  async function poll(){
    clearTimeout(timer)
    if(!panel.isConnected)return
    if(!busy)try{
      const data=await api(base)
      updateScales?.(data.enabled?data.devices:[])
      start.disabled=!data.enabled||data.seconds>0
      const stats=data.stats
      if(!terminal)panel.querySelector('#capacity').textContent=stats?
        stats.count+' Rollen · '+stats.size+' / '+stats.limit+' Bytes'+(stats.size>stats.limit?' · Bestand zu groß':''):
        'Ungültige NFC-Daten. Bitte Namen und Kennungen prüfen.'
      info.textContent=!data.enabled?(data.problem||'Gerätedienst deaktiviert. Zum Aktivieren SCALES=1 setzen und Spulenwerk neu starten.'):
        data.seconds?'Suche im LAN · noch '+data.seconds+' Sekunden':result
      for(const form of [...near.children]){
        if(!data.candidates.some(c=>form.id===base+c.fingerprint))form.remove()
      }
      for(const c of data.candidates){
        if(document.getElementById(base+c.fingerprint))continue
        const form=document.createElement('form')
        form.id=base+c.fingerprint
        form.innerHTML=`<h3>${terminal?'AMS-Terminal':c.integrated?'Waage + AMS':'Waage'} · ${esc(c.ip)}</h3>
          <p>SHA-256 mit dem LCD vergleichen. Nur bei Übereinstimmung die PIN eingeben.</p>
          <code style="overflow-wrap:anywhere">${esc(c.fingerprint.match(/.{16}/g).join(' '))}</code>
          ${terminal?'':`<label>Bei gleicher NFC-ID beim Erstabgleich<select>
            <option value="server">Spulenwerk hat Vorrang</option>
            <option value="scale">Waage hat Vorrang</option>
          </select></label><p>Archivierte Rollen bleiben geschützt. Bei Vorrang der Waage werden bestehende Rollendaten einschließlich Nettogewicht aktualisiert.</p>`}
          <label>LCD-PIN<input type="password" maxlength="8" required pattern="[0-9]{8}" inputmode="numeric" autocomplete="off"></label>
          <button class="primary">${terminal?'AMS-Terminal koppeln':c.integrated?'Waage + AMS koppeln und synchronisieren':'Koppeln und synchronisieren'}</button>`
        form.onsubmit=async e=>{
          e.preventDefault();e.stopPropagation()
          if(busy)return
          busy=true
          const pin=form.querySelector('input')
          try{
            const r=await api(base+'/approve',{pin:pin.value,fingerprint:c.fingerprint,priority:form.querySelector('select')?.value})
            result=r.device+' gekoppelt. Das Gerät startet neu.'
            near.replaceChildren()
          }catch(err){notice(err.message)}
          finally{pin.value='';busy=false;poll()}
        }
        near.append(form)
      }
      linked.replaceChildren()
      for(const d of data.devices){
        const row=document.createElement('div')
        row.className='row'
        const label=document.createElement('p'), revoke=document.createElement('button')
        const status={412:'Versionskonflikt · inventory.pending sichern',413:'Bestand zu groß',422:'Ungültige Daten',503:'Dienst nicht verfügbar'}[d.last_status]
        const devicePath=base+'/'+encodeURIComponent(d.device)
        if(terminal && !d.integrated){
          const rename=document.createElement('button')
          rename.textContent='Umbenennen'
          rename.onclick=async()=>{
            const name=prompt('Name des AMS-Terminals (maximal 50 Zeichen)',d.label||'')
            if(name===null)return
            try{await api(devicePath+'/label',{name:name.trim()},'PUT');poll()}catch(err){notice(err.message)}
          }
          row.append(rename)
        }
        if(!terminal || d.integrated){
          const toggle=document.createElement('button')
          const enabled=!!(d.integrated || d.ams_enabled)
          toggle.textContent=enabled?'AMS deaktivieren':'AMS aktivieren'
          toggle.onclick=async()=>{
            if(!confirm(enabled?'AMS-Zugriff entfernen? Die Waage bleibt gekoppelt.':'Dieser Waage Zugriff auf AMS-Fächer erlauben? Firmware ab 7.2 erforderlich.'))return
            try{
              await api('scales/'+encodeURIComponent(d.device)+'/ams',{enabled:!enabled},'PUT')
              poll()
            }catch(err){notice(err.message)}
          }
          row.append(toggle)
        }
        label.textContent=(d.integrated||d.ams_enabled?'Waage + AMS · ':'')+(d.label?d.label+' · ':'')+d.device+
          (terminal?(d.last_seen?'':' · Noch kein Scan'):' · '+(status||(d.imported?'Bestand übernommen':'Erstimport ausstehend')))+
          (d.last_seen?' · Letzter Kontakt '+d.last_seen+' UTC':'')
        revoke.textContent='Zugriff entziehen'
        revoke.onclick=async()=>{
          if(!confirm('Geräteschlüssel sperren? Die Rollen bleiben erhalten.'))return
          try{await api(devicePath,{},'DELETE');poll()}catch(err){notice(err.message)}
        }
        row.prepend(label);if(!d.integrated)row.append(revoke);linked.append(row)
      }
    }catch(err){info.textContent=err.message}
    clearTimeout(timer)
    timer=setTimeout(poll,3000)
  }
  start.onclick=async()=>{
    start.disabled=true
    try{await api(base+'/discover',{});poll()}catch(err){info.textContent=err.message;start.disabled=false}
  }
  poll()
}
