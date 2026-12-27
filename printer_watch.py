"""Bambu status streams and conservative, per-print accounting."""
import copy
import json
import logging
import math
import re
import secrets
import threading
import time
from datetime import datetime, timezone

from pydantic import BaseModel, Field
import bambu
import mqtt_log
from layer_watch import Layers, slot, split_refills
from printer_files import local_path, mqtt_path


class Mapping(BaseModel):
    revision: int
    slots: dict[str, int] = Field(max_length=32)
    estimate: bool = False
    title: str = Field(default="", max_length=100)
    grams: dict[str, int] = Field(default_factory=dict, max_length=32)


def slot_name(key):
    if key.startswith("ext"):
        return "Extern " + str(int(key[3:])+1)
    unit, tray = map(int,key.split(":"))
    return f"AMS {unit+1} · Fach {tray+1}" if unit<128 else f"AMS HT {unit-127} · Fach {tray+1}"


def integer(value, limit=255):
    if type(value) in (str,int) and re.fullmatch("[0-9]{1,6}",str(value)):
        n=int(value)
        if n<=limit:
            return n


def tray_data(t):
    tag = str(t.get("tray_uuid") or "").upper()
    if not re.fullmatch("[A-F0-9]{16,64}",tag) or not tag.strip("0"):
        tag=str(t.get("tag_uid") or "").upper()
    if not re.fullmatch("[A-F0-9]{8,64}",tag) or not tag.strip("0"):
        tag=""
    color=str(t.get("tray_color",""))
    return dict(tag=tag, material=str(t.get("tray_type") or "")[:40],
                color="#"+color[:6] if re.fullmatch("[a-fA-F0-9]{6,8}",color) else "",
                remain=integer(t.get("remain"),100))


def mapped_tray(entry):
    if not isinstance(entry,dict):
        return None
    unit=integer(entry.get("ams_id"))
    index=integer(entry.get("slot_id"),3)
    if unit is None or index is None:
        return None
    if unit<32:
        return unit*4+index
    if index==0 and (128<=unit<=143 or unit in (254,255)):
        return unit


def packed_tray(value):
    """H2: high byte identifies the AMS, low byte its local tray."""
    code=integer(value,65535)
    if code is not None:
        return mapped_tray(dict(ams_id=code>>8,slot_id=code&255))


def merge_feed(state,device):
    # MQTT deltas can update the nozzle, switch and sensor separately.
    ext=device.get("extruder")
    if isinstance(ext,dict):
        if "state" in ext:
            raw=ext["state"]
            active=(int(raw)>>4)&15 if re.fullmatch(r"\d{1,10}",str(raw)) else None
            state["active_nozzle"]=active if active in (0,1) else None
        info=ext.get("info")
        if isinstance(info,list):
            for entry in info:
                if not isinstance(entry,dict) or integer(entry.get("id"),1) is None:
                    continue
                nozzle=str(int(entry["id"]))
                if "snow" in entry:
                    state.setdefault("nozzle_slots",{})[nozzle]=slot(packed_tray(entry["snow"]))
                if "info" in entry and re.fullmatch(r"\d{1,10}",str(entry["info"])):
                    state.setdefault("loaded",{})[nozzle]=bool(int(entry["info"])&2)
    if "fila_switch" in device:
        switch=device["fila_switch"]
        if not isinstance(switch,dict) or not switch:
            state.pop("feed_switch",None)
        else:
            route=state.setdefault("feed_switch",{})
            if isinstance(switch.get("in"),list):
                route["inputs"]=[slot(packed_tray(v)) for v in switch["in"][:2]]
            if isinstance(switch.get("out"),list):
                route["outputs"]=[integer(v,1) for v in switch["out"][:2]]
    if "active_nozzle" not in state or not ("nozzle_slots" in state or "feed_switch" in state):
        return
    active=state["active_nozzle"]
    route=state.get("feed_switch",{})
    routed={key for key,out in zip(route.get("inputs",[]),route.get("outputs",[]))
            if key and out==active and active is not None}
    sources=state.get("nozzle_slots",{})
    direct=sources.get(str(active))
    if direct:
        routed.add(direct)
    state["feed_conflict"]=len(routed)>1
    state["current"]=""
    state["current_fresh"]=True
    state["feed_source"]=""
    if active is None or state.get("loaded",{}).get(str(active)) is False:
        return
    if str(active) in sources and not direct:
        return
    if len(routed)==1:
        state["current"]=next(iter(routed))
        state["feed_source"]="Extruder" if direct else "Weiche"


HMS_CLEAR_SECONDS=120
STUDIO_HMS="05000500-00010031"
STUDIO_QUIET_SECONDS=24*60*60


def hms_codes(entries):
    # Ignore ordering and changing telemetry such as counts and timestamps.
    def part(value):
        if type(value) is int and 0<=value<=0xffffffff:
            return f"{value:08X}"
        if isinstance(value,str):
            if re.fullmatch(r"[0-9]{1,10}",value) and int(value)<=0xffffffff:
                return f"{int(value):08X}"
            if re.fullmatch(r"0[xX][0-9a-fA-F]{1,8}",value):
                return f"{int(value,16):08X}"
            if re.fullmatch(r"[0-9a-fA-F-]{1,32}",value):
                return value.upper()
        return ""
    codes=set()
    for entry in entries[:64]:
        if isinstance(entry,dict):
            attr,code=part(entry.get("attr")),part(entry.get("code"))
            codes.add("-".join(filter(None,(attr,code))) or "unknown")
        else:
            codes.add(part(entry) or "unknown")
    return sorted(codes)


def hms_update(saved,codes,now=None):
    if codes is None:
        return saved
    now=int(time.time()) if now is None else now
    active=json.loads(saved)
    for code in codes:
        if code not in active:
            active[code]={"id":secrets.token_hex(12)}
        active[code].pop("missing",None)
    # Only explicit HMS lists can confirm that a previously seen code cleared.
    for code in set(active)-set(codes):
        since=active[code].setdefault("missing",now)
        # Group intermittent Studio compatibility reports until a full quiet day.
        interval=STUDIO_QUIET_SECONDS if code==STUDIO_HMS else HMS_CLEAR_SECONDS
        if now-since>=interval:
            del active[code]
    return json.dumps(active,sort_keys=True,separators=(",",":"))


def merge(state, msg):
    """Keep only display and accounting fields. Omitted delta fields stay intact."""
    # Empty fields in a full report do not revoke earlier file hints.
    msg={k:v for k,v in msg.items() if k not in ("gcode_file","subtask_name","subtask_id")
         or (v is not None and str(v).strip())}
    # Zero in a delta or completion is a missing ID, not a task switch.
    if str(msg.get("subtask_id"))=="0" and (msg.get("gcode_state") in (
            "FINISH","FAILED","CANCELLED","CANCELED") or (
            state.get("gcode_state") in ("RUNNING","PAUSE","PAUSED") and state.get("subtask_id"))):
        msg.pop("subtask_id")
    if (msg.get("gcode_state") in ("PREPARE","RUNNING") and state.get("gcode_state") in (
            "IDLE","FINISH","FAILED","CANCELLED","CANCELED")) or (
            msg.get("subtask_id") and state.get("subtask_id") not in (None,"","0") and str(msg["subtask_id"])!=state["subtask_id"]):
        for key in ("subtask_name","subtask_id","gcode_file","mc_percent","mc_remaining_time","remaining_checked","print_error",
                    "layer_num","total_layer_num","ams_mapping","job_path","plate_path","stg_cur","job_start","start_estimated",
                    "active_nozzle","nozzle_slots","loaded","feed_switch","feed_conflict","feed_source","refills"):
            state.pop(key,None)
        state["current_fresh"]=False
    # The first report after reconnect may already be halfway through a job.
    # Only use a locally witnessed transition as an estimated start.
    if (state.get("gcode_state") in ("IDLE","FINISH","FAILED","CANCELLED","CANCELED")
            and msg.get("gcode_state") in ("PREPARE","RUNNING")):
        state["job_start"]=int(time.time())
        state["start_estimated"]=True
    for field in ("mc_print_start_time","start_time"):
        raw=str(msg.get(field,""))
        if re.fullmatch(r"\d{10}(?:\d{3})?",raw):
            start=int(raw[:10])
            if 946684800<=start<=time.time()+300:
                state["job_start"]=start
                state["start_estimated"]=False
                break
    if str(msg.get("stg_cur"))=="-1":
        state["stg_cur"]=-1
    elif (stage:=integer(msg.get("stg_cur"))) is not None:
        state["stg_cur"]=stage
    for field in ("gcode_file","url","file","param"):
        path=local_path(msg.get(field))
        if re.search(r"/plate_\d+\.gcode$",path,re.I):
            state["plate_path"]=path
        elif field!="gcode_file" and re.search(r"\.(?:3mf|gcode)$",path,re.I):
            candidate=path if "/" in msg[field] or "\\" in msg[field] else path.lstrip("/")
            if not state.get("job_path") or (mqtt_path({"job_path":candidate}) and
                    (field=="url" or not mqtt_path({"job_path":state["job_path"]}))):
                state["job_path"]=candidate
    old_file=state.get("gcode_file","")
    new_file=msg.get("gcode_file")
    if old_file and isinstance(new_file,str):
        # A plate path describes a member inside the archive, not its FTP name.
        if (mqtt_path({"gcode_file":old_file}) and new_file==old_file.rsplit("/",1)[-1]) or (
                old_file.lower().endswith(".3mf") and re.search(r"(?:^|/)plate_\d+\.gcode$",new_file,re.I)):
            msg.pop("gcode_file")
    for k in ("layer_num","total_layer_num"):
        if (value:=integer(msg.get(k),100000)) is not None:
            state[k]=value
    mapping=msg.get("ams_mapping")
    if isinstance(mapping,str) and len(mapping)<1024 and re.fullmatch(r"\[[\d,\s-]*\]",mapping):
        try:
            mapping=json.loads(mapping)
        except ValueError:
            pass
    if isinstance(mapping,list):
        state["ams_mapping"]=[integer(v) for v in mapping[:64]]
    detailed=msg.get("ams_mapping2")
    if isinstance(detailed,str) and len(detailed)<8192:
        try:
            detailed=json.loads(detailed)
        except ValueError:
            detailed=None
    if isinstance(detailed,list) and detailed:
        state["ams_mapping"]=[mapped_tray(entry) for entry in detailed[:64]]
    packed=msg.get("mapping")
    if isinstance(packed,list) and packed and all(isinstance(v,(int,str)) for v in packed):
        state["ams_mapping"]=[packed_tray(v) for v in packed[:64]]
    for k in ("gcode_state","subtask_name","subtask_id","mc_percent","mc_remaining_time",
              "nozzle_temper","bed_temper","gcode_file"):
        value=msg.get(k)
        if type(value) in (str,int,float) and (type(value)!=float or math.isfinite(value)):
            if k=="mc_remaining_time":
                state["remaining_checked"]=datetime.now(timezone.utc).isoformat()
            state[k]=str(value)[:1024 if k in ("gcode_file","subtask_name") else 100]
    if "print_error" in msg:
        state["print_error"]=str(msg["print_error"])[:32]
    if isinstance(msg.get("hms"),list):
        state["hms"]=bool(msg["hms"])
        state["hms_codes"]=hms_codes(msg["hms"])
    slots=state.setdefault("slots",{})
    ams=msg.get("ams")
    if isinstance(ams,dict):
        if "tray_now" in ams:
            n=integer(ams["tray_now"])
            state["current"]=(slot(n) or "") if n!=255 else ""
            state["current_fresh"]=True
        units=ams.get("ams")
        if isinstance(units,list):
            if not units:
                for key in list(slots):
                    if ":" in key:
                        del slots[key]
            for unit in units[:32]:
                if not isinstance(unit,dict) or not isinstance(unit.get("tray"),list):
                    continue
                uid=integer(unit.get("id"),143)
                if uid is None:
                    continue
                if not unit["tray"]:
                    slots.setdefault(f"{uid}:0",tray_data({}))
                for tray in unit["tray"][:4]:
                    if not isinstance(tray,dict):
                        continue
                    # AMS HT has a single tray, even when the unit ID is repeated.
                    i=0 if uid>=128 and len(unit["tray"])==1 else integer(tray.get("id"),3)
                    if i is not None:
                        key=f"{uid}:{i}"
                        item=tray_data(tray)
                        prior=slots.get(key,{})
                        for field,reported in (("tag",("tray_uuid","tag_uid")),("remain",("remain",)),
                                               ("color",("tray_color",)),("material",("tray_type",))):
                            if field in prior and not any(k in tray for k in reported):
                                item[field]=prior[field]
                        slots[key]=item
        bits=ams.get("tray_exist_bits")
        if isinstance(bits,str) and re.fullmatch("[0-9a-fA-F]{1,32}",bits):
            for key in list(slots):
                if ":" in key:
                    u,i=map(int,key.split(":"))
                    if u<32 and not int(bits,16)&(1<<(u*4+i)):
                        slots[key]=dict(tray_data({}),empty=True)
    device=msg.get("device")
    merge_feed(state,device if isinstance(device,dict) else {})
    external=msg.get("vir_slot",msg.get("vt_tray"))
    if isinstance(external,dict):
        key="ext1" if integer(external.get("id"))==255 else "ext0"
        slots[key]=tray_data(external)
    elif isinstance(external,list):
        for i,t in enumerate(external[:2]):
            if isinstance(t,dict):
                ident=integer(t.get("id"))
                slots["ext"+str(ident-254 if ident in (254,255) else i)]=tray_data(t)


def title(state):
    return state.get("subtask_name") or state.get("gcode_file") or ""


def start_job(db, row, state, session, complete):
    settings=json.loads(row["mapping"])
    mapped=settings.get("slots",{})
    versions={}
    balances={}
    materials={}
    for key,rid in mapped.items():
        roll=db.execute("""SELECT r.version,r.net,p.material FROM rolls r JOIN products p ON p.id=r.product
                           WHERE r.owner=current_owner() AND r.id=? AND r.archived=0""",(rid,)).fetchone()
        if roll:
            versions[key]=roll[0]
            balances[key]=roll[1]
            materials[key]=roll[2].strip().casefold()
    plan=settings.get("grams",{})
    if plan:
        # A plan belongs only to the next start, never to a later reprint.
        db.execute("UPDATE printers SET mapping=?,map_version=map_version+1 WHERE id=?",
                   (json.dumps(dict(settings,title="",grams={})),row["id"]))
    return dict(id="bambu-"+secrets.token_hex(16),session=session,complete=complete,
                name=title(state),task=state.get("subtask_id",""),file=state.get("gcode_file"),settings=settings,
                start=copy.deepcopy(state.get("slots",{})),versions=versions,used=[],invalid=False,
                balances=balances,materials=materials,refills=[],
                remaining={k:t["remain"] for k,t in state.get("slots",{}).items() if t.get("tag")})


def observe_refill(job,state,session):
    if job["session"]!=session or "balances" not in job:
        return
    old=job.get("last_feed")
    current=state.get("current")
    tray=state["slots"].get(old,{})
    if old and (tray.get("empty") or tray.get("remain")==0):
        job["empty_feed"]=old
    if not current or state.get("gcode_state")!="RUNNING" or not state.get("current_fresh",True) or not state.get("layer_num",1):
        return
    if old and old!=current and job.pop("empty_feed",None)==old:
        amount=job["balances"].get(old)
        material=job["materials"].get(old)
        if (amount and material and material==job["materials"].get(current)
                and job["balances"].get(current) and not state.get("feed_conflict")
                and not any(current in (x["old"],x["new"]) for x in job["refills"])):
            job["refills"].append(dict(old=old,new=current,amount=amount,layer=state.get("layer_num")))
    job["last_feed"]=current


def observe(job,state,session=None):
    observe_refill(job,state,session)
    current=state.get("current")
    if state.get("gcode_state")=="RUNNING" and state.get("layer_num",1) and state.get("stg_cur") in (None,0,-1,255):
        job["feed_conflict"]=bool(state.get("feed_conflict"))
    if current and current not in job["used"]:
        job["used"].append(current)
    if current and state.get("current_fresh",True) and state.get("layer_num",1) and state.get("gcode_state")=="RUNNING" and state.get("stg_cur") in (None,0,-1,255):
        observed=job.setdefault("print_slots",[])
        if current not in observed:
            observed.append(current)
    same_session=session is None or session==job["session"]
    # A full report may refine a basename to an absolute path, or supply
    # the outer archive after the internal plate was reported first.
    prior=job.get("file") or ""
    actual=state.get("gcode_file") or ""
    if (same_session and prior and mqtt_path({"gcode_file":actual}) and
            (actual.rsplit("/",1)[-1]==prior or re.search(r"(?:^|/)plate_\d+\.gcode$",prior,re.I))):
        if job["name"]==prior:
            job["name"]=title(state)
        job["file"]=actual
    if same_session and job["task"]=="0" and state.get("subtask_id"):
        job["task"]=state["subtask_id"]
    if same_session and job["name"]==job.get("file") and state.get("subtask_name") and job["file"]==state.get("gcode_file"):
        job["name"]=state["subtask_name"]
    if same_session and not job["name"]:
        job["name"]=title(state)
    if job["task"] and state.get("subtask_id") not in (None,"",job["task"]):
        job["invalid"]=True
    if job.get("file") and state.get("gcode_file") and job["file"]!=state["gcode_file"]:
        job["invalid"]=True
    if same_session and not job.get("file"):
        job["file"]=state.get("gcode_file")
    if same_session and not job["task"]:
        job["task"]=state.get("subtask_id","")
    if job["name"] and title(state) and job["name"]!=title(state):
        job["invalid"]=True
    for k,t in job["start"].items():
        if k not in state["slots"] and not same_session:
            continue
        now=state["slots"].get(k,{})
        if t["tag"] and t["tag"]!=now.get("tag") and not (now.get("empty") and
                (job.get("empty_feed")==k or any(x["old"]==k for x in job.get("refills",[])))):
            job["invalid"]=True
        last=job["remaining"].get(k)
        if last is not None and not job["settings"].get("grams"):
            if now.get("remain") is None or now["remain"]>last:
                job["estimate_invalid"]=True
            job["remaining"][k]=now.get("remain")


def review_proposal(job,analysis,completed):
    """Keep the original slot assignment for human review, never debit here."""
    settings=job["settings"]
    slots=settings.get("slots",{})
    amounts={}
    source="MQTT"
    if analysis and analysis.get("rows"):
        source="G-Code"
        for row in analysis["rows"]:
            amount=row.get("total" if completed else "used")
            if amount:
                key=row.get("slot") or "T"+str(row.get("tool","?"))
                amounts[key]=amounts.get(key,0)+amount
    elif completed and settings.get("grams"):
        source="Slicer"
        amounts={key:g*1000 for key,g in settings["grams"].items()}
    if not amounts:
        amounts={key:None for key in job["used"]}
    return dict(source=source,lines=[
        dict(roll=slots.get(key),slot=key if key.startswith("T") else slot_name(key),amount=amount)
        for key,amount in amounts.items()])


def incomplete(job,session):
    return not job["complete"] or job["session"]!=session


def usage(db,job,state,session,analysis=None,completed=True):
    settings=job["settings"]
    slots=settings.get("slots",{})
    if job["invalid"]:
        return [],"Druckauftrag oder Spule hat sich geändert."
    if job["task"] and state.get("subtask_id") not in ("",None,job["task"]):
        return [],"Auftragskennung hat sich geändert."
    partial=incomplete(job,session)
    if partial:
        if not completed or state.get("gcode_state")!="FINISH":
            return [],"Druck nur teilweise beobachtet und kein erfolgreicher Abschluss bestätigt."
        if job["session"]!=session and not (
                (job["task"] and job["task"]!="0" and job["task"]==state.get("subtask_id")) or
                (job.get("file") and job["file"]==state.get("gcode_file")) or
                (job["name"] and job["name"]==title(state))):
            return [],"Druckauftrag nach Verbindungsunterbrechung nicht eindeutig."
        if not analysis or not analysis.get("rows") or not analysis.get("count") or (
                analysis.get("done")!=analysis["count"] or not analysis.get("total") or
                analysis.get("used")!=analysis["total"] or
                sum(item.get("total",0) for item in analysis["rows"])!=analysis["total"] or
                any(item.get("total")!=item.get("used") for item in analysis["rows"])):
            return [],"Druck nur teilweise beobachtet. Vollständige G-Code-Auswertung fehlt."
    grams=settings.get("grams",{}) if completed and not partial else {}
    refills=job.get("refills",[])
    spent={x["old"] for x in refills}
    replacements={x["new"] for x in refills}
    if job.get("feed_conflict") and (grams or not analysis or not analysis.get("used") or
            any(item.get("via")!="Manuell" for item in analysis["rows"] if item.get("used"))):
        return [],"Weiche und Extruder melden unterschiedliche Fächer. Verbrauch prüfen."
    if grams:
        if (title(state) or job["name"])!=settings["title"] or job["name"]!=settings["title"] or not set(job["used"])<=grams.keys()|replacements:
            return [],"Druckname oder verwendete Fächer passen nicht zum Slicer-Plan."
        for key in grams:
            tag=settings.get("tags",{}).get(key)
            if tag and state["slots"].get(key,{}).get("tag")!=tag and key not in spent:
                return [],"Spule seit Erstellung des Slicer-Plans gewechselt."
        amounts={k:g*1000 for k,g in grams.items()}
    elif analysis and analysis.get("used",0)>0:
        amounts={}
        for item in analysis["rows"]:
            amount=item["used"]
            if not amount:
                continue
            key=item["slot"]
            if not key or key not in slots:
                return [],"Verbrauchtes Filament keinem belegten Fach zugeordnet."
            tag=settings.get("tags",{}).get(key)
            if tag and state["slots"].get(key,{}).get("tag")!=tag and key not in spent:
                return [],"AMS-Tag stimmt nicht mit der gespeicherten Zuordnung überein."
            amounts[key]=amounts.get(key,0)+amount
        if completed and not set(job.get("print_slots",[]))<=amounts.keys()|spent|replacements and not all(
                item.get("via")=="Manuell" for item in analysis["rows"] if item.get("used")):
            return [],"Beobachtete Fächer passen nicht zum G-Code."
        if not amounts or max(amounts.values())>1_000_000_000:
            return [],"G-Code-Verbrauch unplausibel."
    elif settings.get("estimate") and job["used"]:
        if job.get("estimate_invalid"):
            return [],"AMS-Reststand fehlt oder ist während des Drucks gestiegen."
        amounts={}
        for k in job["used"]:
            first=job["start"].get(k,{})
            last=state["slots"].get(k,{})
            if not first.get("tag") or first["tag"]!=last.get("tag") or not (
                    first.get("remain") and last.get("remain") and first["remain"]>last["remain"]):
                return [],"Keine eindeutige Änderung des AMS-Reststands."
            if first["tag"]!=settings.get("tags",{}).get(k):
                return [],"AMS-Tag stimmt nicht mit der gespeicherten Zuordnung überein."
            r=db.execute("SELECT initial FROM rolls WHERE owner=current_owner() AND id=?",(slots.get(k),)).fetchone()
            if not r or not r[0]:
                return [],"Originalfüllung fehlt."
            amounts[k]=round(r[0]*(first["remain"]-last["remain"])/100)
        for k,t in job["start"].items():
            if k not in amounts and t.get("remain")!=state["slots"].get(k,{}).get("remain"):
                return [],"Weitere AMS-Fächer haben sich geändert."
    else:
        return [],"Verbrauch je Spule fehlt. Restgewicht prüfen."
    if refills:
        try:
            amounts=split_refills(amounts,refills,final=True)
        except ValueError:
            return [],"Spulenwechsel und Restmenge passen nicht zum Verbrauch. Bitte prüfen."
    lines=[]
    for key,amount in amounts.items():
        rid=slots.get(key)
        tag=settings.get("tags",{}).get(key)
        if tag and tag!=state["slots"].get(key,{}).get("tag") and not (
                key in spent and state["slots"].get(key,{}).get("empty") and job["start"].get(key,{}).get("tag")==tag):
            return [],"Spule seit der Zuordnung gewechselt."
        r=db.execute("SELECT version FROM rolls WHERE owner=current_owner() AND id=? AND archived=0",(rid,)).fetchone()
        if not r or job["versions"].get(key)!=r[0]:
            return [],"Zuordnung fehlt oder Spule wurde während des Drucks geändert."
        suffix=" · leer" if key in spent else " · Ersatzspule" if key in replacements else ""
        lines.append(dict(roll=rid,amount=amount,slot=slot_name(key)+suffix))
    return lines,None


def ams_cache(report,previous=None):
    # External and AMS reports can arrive separately after a reconnect.
    slots={key:tray.get("color") for key,tray in report.get("slots",{}).items()
           if ":" in key or key in ("ext0","ext1")}
    if not slots:
        return previous
    has_ams=any(":" in key for key in slots)
    for key,color in json.loads(previous or "{}").items():
        if not has_ams or key in ("ext0","ext1"):
            slots.setdefault(key,color)
    return json.dumps(slots,sort_keys=True)


class Streams:
    def __init__(self,database,cipher,track):
        self.database,self.cipher,self.track=database,cipher,track
        self.lock=threading.RLock()
        self.workers={}
        self.layers={}
        self.live={}
        self.running=False

    def start(self):
        self.running=True
        with self.database() as db:
            ids=[r[0] for r in db.execute("SELECT id FROM printers WHERE monitor=1")]
        for pid in ids:
            self.restart(pid)

    def restart(self,pid):
        with self.lock:
            old=self.workers.pop(pid,None)
            if old:
                old[0].set()
            if pid in self.layers:
                self.layers.pop(pid).stop()
            self.live.pop(pid,None)
            if not self.running:
                return
            with self.database() as db:
                row=db.execute("SELECT * FROM printers WHERE id=? AND monitor=1",(pid,)).fetchone()
            if not row:
                return
            stop=threading.Event()
            self.layers[pid]=Layers()
            worker=threading.Thread(target=self.run,args=(dict(row),stop,self.layers[pid]),daemon=True)
            self.workers[pid]=(stop,worker)
            worker.start()

    def stop(self):
        with self.lock:
            self.running=False
            threads=list(self.workers.values())
            for stop,_ in threads:
                stop.set()
            self.workers.clear()
            for layers in self.layers.values():
                layers.stop()
            self.layers.clear()
            self.live.clear()
        for _,worker in threads:
            worker.join(timeout=1)

    def status(self,ids=None):
        with self.lock:
            selected=self.live if ids is None else {pid:self.live[pid] for pid in ids if pid in self.live}
            data=copy.deepcopy(selected)
            for pid,item in data.items():
                if item.get("online") and pid in self.layers:
                    monitor=self.layers[pid]
                    with monitor.lock:
                        item["consumption"]=monitor.snapshot()
                        if monitor.image:
                            item["preview"]=monitor.token
            return data

    def run(self,row,stop,layers):
        pid=row["id"]
        delay=3
        next_push=None
        def connection(online,cache=None,codes=None):
            hms=hms_update(row["hms_state"],codes)
            outage=None if online else row["outage"] or secrets.token_hex(12)
            cache=cache or row["ams_cache"]
            if (outage,cache,hms)==(row["outage"],row["ams_cache"],row["hms_state"]):
                return
            with self.database(True) as db:
                db.execute("UPDATE printers SET outage=?,ams_cache=?,hms_state=? WHERE id=? AND revision=? AND monitor=1",
                           (outage,cache,hms,pid,row["revision"]))
            row.update(outage=outage,ams_cache=cache,hms_state=hms)

        def display(**values):
            with self.lock:
                if not stop.is_set():
                    self.live[pid]=values
        if row["outage"]:
            display(online=False,error="Verbindung unterbrochen. Neuer Versuch …")
        while not stop.is_set():
            # Never poll periodically. On rapid reconnects stay passive, including
            # when firmware closes the socket on a status request.
            request_snapshot=next_push is None or time.monotonic()>=next_push
            session=secrets.token_hex(12)
            state={}
            previous=None
            receipt=None
            last_plan=None
            awaiting_start=False
            def receive(msg,pin):
                nonlocal previous,delay,receipt,last_plan,next_push,awaiting_start
                if stop.is_set():
                    return
                if not msg:
                    with self.database(True) as db:
                        if not db.execute("""UPDATE printers SET fingerprint=? WHERE id=? AND revision=?
                                AND monitor=1 AND (fingerprint IS NULL OR fingerprint=?)""",
                                (pin,pid,row["revision"],pin)).rowcount:
                            stop.set()
                            return
                    row["fingerprint"]=pin
                    if request_snapshot:
                        next_push=time.monotonic()+300
                    # SUBACK confirms a subscription, not a received printer report.
                    return
                delay=3
                # Reprints often reuse the task ID. Arm on a job boundary,
                # never on a pause/resume or a repeated RUNNING packet.
                status=msg.get("gcode_state")
                if status in ("IDLE","FINISH","FAILED","CANCELLED","CANCELED","PREPARE"):
                    awaiting_start=True
                new_id=str(msg.get("subtask_id") or "")
                switched=new_id not in ("","0") and state.get("subtask_id") not in (None,"","0",new_id)
                refresh_job=(status or state.get("gcode_state"))=="RUNNING" and (awaiting_start or switched)
                if status in ("RUNNING","PAUSE","PAUSED"):
                    awaiting_start=False
                merge(state,msg)
                changed=any(k in msg for k in ("ams","vir_slot","vt_tray"))
                codes=state.get("hms_codes") if isinstance(msg.get("hms"),list) else None
                connection(True,ams_cache(state,row["ams_cache"]) if changed else None,codes)
                terminal=state.get("gcode_state") in ("FINISH","FAILED","IDLE","CANCELLED","CANCELED")
                plan=None if terminal else layers.checkpoint(state)
                if state!=previous or plan!=last_plan:
                    analysis=layers.settlement(state) if terminal else plan if plan!=last_plan else None
                    last_plan=plan
                    result=self.track(row,state,previous,session,analysis)
                    if not terminal or result or state.get("gcode_state")!="FINISH":
                        receipt=result
                    previous=copy.deepcopy(state)
                # Repeated identical status packets also drive timed FTPS retries.
                if row.get("fingerprint") and not stop.is_set():
                    layers.observe(row,code,state)
                display(online=True,report=previous,receipt=receipt,checked=datetime.now(timezone.utc).isoformat())
                if refresh_job and (row.get("model","").upper()!="P1P" or next_push is None or time.monotonic()>=next_push):
                    next_push=time.monotonic()+300
                    return True
            try:
                if not row["outage"]:
                    display(online=False,error="Verbindung wird aufgebaut …")
                code=self.cipher().decrypt(row["secret"]).decode()
                bambu.read_status(row["ip"],row["serial"],code,row["fingerprint"],stop=stop,receive=receive,pushall=request_snapshot,
                                  log_message=mqtt_log.recorder(self.database,pid))
                if stop.is_set():
                    return
                error="Verbindung beendet."
            except bambu.ConnectionFailure as exc:
                error=str(exc)
            except Exception:
                logging.exception("Statusüberwachung Drucker %s",pid)
                error="Verbindung oder Verarbeitung fehlgeschlagen. LAN-Code und Serverprotokoll prüfen."
            if stop.is_set():
                return
            connection(False)
            display(online=False,error=f"{error} Neuer Versuch nach {delay} s.")
            stop.wait(delay)
            delay=min(120,delay*2)
