"""Passive Bambu status streams and conservative, per-print accounting."""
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
from layer_watch import Layers, slot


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


def merge(state, msg):
    """Keep only display and accounting fields. Omitted delta fields stay intact."""
    if (msg.get("gcode_state") in ("PREPARE","RUNNING") and state.get("gcode_state") in (
            "IDLE","FINISH","FAILED","CANCELLED","CANCELED")) or (
            msg.get("subtask_id") and state.get("subtask_id") and str(msg["subtask_id"])!=state["subtask_id"]):
        for key in ("subtask_name","subtask_id","gcode_file","mc_percent","mc_remaining_time",
                    "layer_num","total_layer_num","ams_mapping"):
            state.pop(key,None)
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
    for k in ("gcode_state","subtask_name","subtask_id","mc_percent","mc_remaining_time",
              "nozzle_temper","bed_temper","gcode_file"):
        value=msg.get(k)
        if type(value) in (str,int,float) and (type(value)!=float or math.isfinite(value)):
            state[k]=str(value)[:100]
    slots=state.setdefault("slots",{})
    ams=msg.get("ams")
    if isinstance(ams,dict):
        if "tray_now" in ams:
            n=integer(ams["tray_now"])
            state["current"]=(slot(n) or "") if n!=255 else ""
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
                    i=integer(tray.get("id"),3) if isinstance(tray,dict) else None
                    if i is not None:
                        slots[f"{uid}:{i}"]=tray_data(tray)
        bits=ams.get("tray_exist_bits")
        if isinstance(bits,str) and re.fullmatch("[0-9a-fA-F]{1,32}",bits):
            for key in list(slots):
                if ":" in key:
                    u,i=map(int,key.split(":"))
                    if u<32 and not int(bits,16)&(1<<(u*4+i)):
                        slots[key]=tray_data({})
    external=msg.get("vir_slot",msg.get("vt_tray"))
    if isinstance(external,dict):
        slots["ext0"]=tray_data(external)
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
    for key,rid in mapped.items():
        roll=db.execute("SELECT version FROM rolls WHERE id=? AND archived=0",(rid,)).fetchone()
        if roll:
            versions[key]=roll[0]
    plan=settings.get("grams",{})
    if plan:
        # A plan belongs only to the next start, never to a later reprint.
        db.execute("UPDATE printers SET mapping=?,map_version=map_version+1 WHERE id=?",
                   (json.dumps(dict(settings,title="",grams={})),row["id"]))
    return dict(id="bambu-"+secrets.token_hex(16),session=session,complete=complete,
                name=title(state),task=state.get("subtask_id",""),settings=settings,
                start=copy.deepcopy(state.get("slots",{})),versions=versions,used=[],invalid=False,
                remaining={k:t["remain"] for k,t in state.get("slots",{}).items() if t.get("tag")})


def observe(job,state):
    current=state.get("current")
    if current and current not in job["used"]:
        job["used"].append(current)
    if not job["name"]:
        job["name"]=title(state)
    if job["task"] and state.get("subtask_id") not in (None,"",job["task"]):
        job["invalid"]=True
    if job["name"] and title(state) and job["name"]!=title(state):
        job["invalid"]=True
    for k,t in job["start"].items():
        now=state["slots"].get(k,{})
        if t["tag"] and t["tag"]!=now.get("tag"):
            job["invalid"]=True
        last=job["remaining"].get(k)
        if last is not None and not job["settings"].get("grams"):
            if now.get("remain") is None or now["remain"]>last:
                job["invalid"]=True
            job["remaining"][k]=now.get("remain")


def usage(db,job,state,session,analysis=None,completed=True):
    settings=job["settings"]
    slots=settings.get("slots",{})
    if not job["complete"] or job["session"]!=session or job["invalid"]:
        return [],"Druck nur teilweise beobachtet oder Spule gewechselt."
    if job["task"] and state.get("subtask_id") not in ("",None,job["task"]):
        return [],"Auftragskennung hat sich geändert."
    grams=settings.get("grams",{}) if completed else {}
    if grams:
        if title(state)!=settings["title"] or job["name"]!=settings["title"] or not set(job["used"])<=grams.keys():
            return [],"Druckname oder verwendete Fächer passen nicht zum Slicer-Plan."
        for key in grams:
            tag=settings.get("tags",{}).get(key)
            if tag and state["slots"].get(key,{}).get("tag")!=tag:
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
            if tag and state["slots"].get(key,{}).get("tag")!=tag:
                return [],"AMS-Tag stimmt nicht mit der gespeicherten Zuordnung überein."
            amounts[key]=amounts.get(key,0)+amount
        if completed and not set(job["used"])<=amounts.keys():
            return [],"Beobachtete Fächer passen nicht zum G-Code."
        if not amounts or max(amounts.values())>1_000_000_000:
            return [],"G-Code-Verbrauch unplausibel."
    elif settings.get("estimate") and job["used"]:
        amounts={}
        for k in job["used"]:
            first=job["start"].get(k,{})
            last=state["slots"].get(k,{})
            if not first.get("tag") or first["tag"]!=last.get("tag") or not (
                    first.get("remain") and last.get("remain") and first["remain"]>last["remain"]):
                return [],"Keine eindeutige Änderung des AMS-Reststands."
            if first["tag"]!=settings.get("tags",{}).get(k):
                return [],"AMS-Tag stimmt nicht mit der gespeicherten Zuordnung überein."
            r=db.execute("SELECT initial FROM rolls WHERE id=?",(slots.get(k),)).fetchone()
            if not r or not r[0]:
                return [],"Originalfüllung fehlt."
            amounts[k]=round(r[0]*(first["remain"]-last["remain"])/100)
        for k,t in job["start"].items():
            if k not in amounts and t.get("remain")!=state["slots"].get(k,{}).get("remain"):
                return [],"Weitere AMS-Fächer haben sich geändert."
    else:
        return [],"Verbrauch je Spule fehlt. Restgewicht prüfen."
    lines=[]
    for key,amount in amounts.items():
        rid=slots.get(key)
        r=db.execute("SELECT version FROM rolls WHERE id=? AND archived=0",(rid,)).fetchone()
        if not r or job["versions"].get(key)!=r[0]:
            return [],"Zuordnung fehlt oder Spule wurde während des Drucks geändert."
        lines.append(dict(roll=rid,amount=amount,slot=slot_name(key)))
    return lines,None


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

    def status(self):
        with self.lock:
            data=copy.deepcopy(self.live)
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
        def display(**values):
            with self.lock:
                if not stop.is_set():
                    self.live[pid]=values
        while not stop.is_set():
            session=secrets.token_hex(12)
            state={}
            previous=None
            def receive(msg,pin):
                nonlocal previous,delay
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
                    display(online=True,report={})
                    return
                delay=3
                merge(state,msg)
                if state!=previous:
                    terminal=state.get("gcode_state") in ("FINISH","FAILED","IDLE","CANCELLED","CANCELED")
                    analysis=layers.settlement(state) if terminal else None
                    self.track(row,state,previous,session,analysis)
                    if row.get("fingerprint") and not stop.is_set():
                        layers.observe(row,code,state)
                    previous=copy.deepcopy(state)
                display(online=True,report=previous,checked=datetime.now(timezone.utc).isoformat())
            try:
                display(online=False,error="Verbindung wird aufgebaut …")
                code=self.cipher().decrypt(row["secret"]).decode()
                bambu.read_status(row["ip"],row["serial"],code,row["fingerprint"],stop=stop,receive=receive)
                if stop.is_set():
                    return
                error="Verbindung beendet."
            except bambu.ConnectionFailure as exc:
                error=str(exc)
            except Exception:
                logging.exception("Statusüberwachung Drucker %s",pid)
                error="Verbindung oder Verarbeitung fehlgeschlagen. LAN-Code und Serverprotokoll prüfen."
            display(online=False,error=f"{error} Neuer Versuch nach {delay} s.")
            stop.wait(delay)
            delay=min(120,delay*2)
