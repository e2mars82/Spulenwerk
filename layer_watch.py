"""Per-printer, per-job virtual consumption. Never modifies the stock ledger."""
import ftplib
import json
import shutil
import tempfile
import zipfile
from layer_paths import Plan, Paths
import logging
import secrets
import threading
import time

from fastapi import HTTPException
from gcode_analysis import AnalysisError, summary, read_job
from printer_files import FileChoice, download, mqtt_path, compatible


ACTIVE=("RUNNING","PAUSE","PAUSED")


def slot(tray):
    if type(tray) is not int:
        return None
    if 0<=tray<128:
        return f"{tray//4}:{tray%4}"
    if 128<=tray<=143:
        return f"{tray}:0"
    if tray in (254,255):
        return "ext"+str(tray-254)


def split_refills(amounts,refills,final=False):
    """Allocate a tool total once, exhausting earlier spools before the last."""
    result=dict(amounts)
    links={r["old"]:r for r in refills}
    starts=links.keys()-{r["new"] for r in refills}
    for start in starts:
        key=start
        chain=[]
        while key in links:
            chain.append(links[key])
            key=links[key]["new"]
        keys=[r["old"] for r in chain]+[key]
        assigned=[k for k in keys if k in result]
        if len(assigned)!=1:
            if final:
                raise ValueError("Nicht eindeutiger Werkzeugwechsel")
            continue
        left=result.pop(assigned[0])
        for item in chain:
            take=min(left,item["amount"])
            result[item["old"]]=take
            left-=take
        if final and left<=0:
            raise ValueError("Keine Menge für die Ersatzspule")
        result[key]=left
    return result


def cache_plan(path,report,filename,plan,image,cancel):
    """Keep only derived data. No printer credentials or original G-code."""
    paths=getattr(plan,"paths",None)
    if not path or not paths or cancel.is_set():
        return
    tmp=path.with_suffix("."+secrets.token_hex(8)+".tmp")
    try:
        meta=dict(file=filename,count=plan[0],tools=plan[1],identity=getattr(plan,"identity",None),
                  ranges=paths.ranges,bounds=paths.bounds if paths.ranges else None,
                  job={k:report[k] for k in ("subtask_id","subtask_name","gcode_file","job_path",
                       "plate_path","ams_mapping","layer_num","job_start") if report.get(k)})
        with zipfile.ZipFile(tmp,"x") as archive:
            archive.writestr("meta",json.dumps(meta,allow_nan=False))
            if image:
                archive.writestr("preview",image)
            if paths.ranges:
                with paths.lock,archive.open("paths","w") as out:
                    paths.data.seek(0)
                    shutil.copyfileobj(paths.data,out,1024*1024)
        if not cancel.is_set():
            tmp.replace(path)
    except (OSError,ValueError,TypeError):
        logging.warning("Live-Auswertung konnte nicht gespeichert werden.")
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass


def cached_plan(path,report):
    if not path or not path.is_file():
        return None
    try:
        with zipfile.ZipFile(path) as archive:
            meta=json.loads(archive.read("meta"))
            old=meta["job"]
            count=meta["count"]
            if any(old.get(k) and report.get(k) and old[k]!=report[k] for k in
                   ("subtask_id","subtask_name","gcode_file","job_path","plate_path")):
                return None
            task=old.get("subtask_id")
            same_task=task not in (None,"","0") and task==report.get("subtask_id")
            same_name=old.get("subtask_name") and old["subtask_name"]==report.get("subtask_name")
            same_path=mqtt_path(old) and mqtt_path(old)==mqtt_path(report)
            if not (same_task or ((same_name or same_path) and count==report.get("total_layer_num"))):
                return None
            if report.get("plate_path") and not old.get("plate_path"):
                return None
            if (report.get("total_layer_num") and count!=report["total_layer_num"]) or not compatible(meta["identity"],report):
                return None
            if report.get("layer_num") and not old.get("layer_num",0)<=report["layer_num"]<=count:
                return None
            if old.get("job_start") and report.get("job_start") and abs(old["job_start"]-report["job_start"])>300:
                return None
            paths=Paths()
            paths.ranges={int(k):v for k,v in meta["ranges"].items()}
            if paths.ranges:
                paths.bounds=meta["bounds"]
                paths.data=tempfile.TemporaryFile()
                with archive.open("paths") as source:
                    shutil.copyfileobj(source,paths.data,1024*1024)
            plan=Plan(count,{int(k):v for k,v in meta["tools"].items()},paths)
            plan.identity=meta["identity"]
            image=archive.read("preview") if "preview" in archive.namelist() else None
            return meta["file"],plan,image,old.get("ams_mapping")
    except (OSError,ValueError,TypeError,KeyError,zipfile.BadZipFile,EOFError):
        logging.warning("Live-Auswertung nicht lesbar. Lade Druckdatei erneut.")
        return None


class Layers:
    def __init__(self):
        self.lock=threading.RLock()
        self.ready=threading.Condition(self.lock)
        self.cancel=threading.Event()
        self.reset()

    def reset(self):
        self.cancel.set()
        self.cancel=threading.Event()
        self.token=secrets.token_hex(12)
        self.report={}
        self.plan=None
        self.filename=None
        self.choices=[]
        self.file_details=[]
        self.image=None
        self.message=""
        self.mapping={}
        self.inferred={}
        self.attempts=0
        self.busy=False
        self.next_try=0
        self.started=False
        self.cache_path=None
        self.saved_trays=None

    def stop(self):
        with self.lock:
            self.reset()
            self.ready.notify_all()

    def observe(self,profile,code,state):
        with self.lock:
            status=state.get("gcode_state")
            if status not in ACTIVE:
                if status=="FINISH" and self.report:
                    self.report["gcode_state"]="FINISH"
                elif self.report:
                    self.reset()
                return
            fields=("job_start","start_estimated","gcode_state","subtask_id","subtask_name","gcode_file","job_path","plate_path","layer_num","total_layer_num","current","ams_mapping","stg_cur","mc_percent","feed_conflict")
            incoming={k:state[k] for k in fields if k in state}
            incoming["refills"]=state.get("refills",[])
            late_path=mqtt_path(incoming) and not mqtt_path(self.report)
            late_identity=self.busy and any(incoming.get(k) and not self.report.get(k)
                    for k in ("subtask_id","subtask_name","plate_path","gcode_file","total_layer_num"))
            late_plate=incoming.get("plate_path") and not self.report.get("plate_path") and self.plan
            late_count=self.plan and incoming.get("total_layer_num") and not self.report.get("total_layer_num") and self.plan[0]!=incoming["total_layer_num"]
            if late_identity or late_plate or late_count or (late_path and (self.busy or not compatible(getattr(self.plan,"identity",None),incoming))) or self.report.get("gcode_state")=="FINISH" or any(
                    self.report.get(k) and incoming.get(k)!=self.report[k]
                    for k in ("subtask_id","gcode_file","subtask_name","job_path","plate_path")):
                self.reset()
            if any(incoming.get(k) and not self.report.get(k) for k in ("job_path","plate_path","gcode_file","subtask_name","total_layer_num")) and not self.plan:
                self.attempts=0
                self.next_try=0
            self.cache_path=profile.get("_live_cache")
            self.report=incoming
            stage=incoming.get("stg_cur")
            layer=incoming.get("layer_num")
            if not self.started:
                progress=str(incoming.get("mc_percent",""))
                progress_only=layer is None and (
                    (stage==0 and not incoming.get("total_layer_num")) or
                    (progress.isdecimal() and 0<int(progress)<=100))
                self.started=stage in (None,0,-1,255) and ((layer or 0)>0 or progress_only)
                if not self.started:
                    self.message="Warte auf das Ende der Initialisierung und den Druckbeginn (Homing)."
                    return
            current=incoming.get("current")
            if status=="RUNNING" and stage in (None,0,-1,255):
                self.inferred["conflict"]=bool(incoming.get("feed_conflict"))
            if incoming.get("layer_num") and current and state.get("current_fresh",True) and status=="RUNNING":
                self.inferred.setdefault("current",current)
                if self.inferred["current"]!=current:
                    self.inferred["current"]=None
            if self.plan or self.busy or self.attempts>=3 or time.monotonic()<self.next_try:
                return
            resume=profile.get("_resume",{})
            if not (incoming.get("gcode_file") or incoming.get("subtask_name") or incoming.get("job_path")
                    or (resume.get("task") not in (None,"","0") and resume["task"]==incoming.get("subtask_id"))):
                self.message="Warte auf den Dateinamen des Druckauftrags."
                return
            self.start_download(profile,code,restore=True)

    def start_download(self,profile,code,selected=None,restore=False):
        self.message="Druckdatei über FTPS laden und Layer auswerten …"
        self.busy=True
        self.attempts+=1
        report=dict(self.report)
        report["_cache_path"]=self.cache_path
        report["_restore"]=restore
        if selected:
            report["_selected_file"]=selected
        threading.Thread(target=self.load,args=(dict(profile),code,report,self.cancel),daemon=True).start()

    def file_choices(self,token):
        with self.lock:
            self.check_upload(token)
            return list(self.choices)

    def select_file(self,token,path,profile,code):
        with self.lock:
            self.check_upload(token)
            if path not in self.choices:
                raise HTTPException(409,"Dateiliste geändert. Bitte erneut abrufen.")
            self.attempts=3
            self.start_download(profile,code,path)

    def retry(self,token,profile,code):
        with self.lock:
            if token!=self.token or self.report.get("gcode_state") not in ACTIVE or not self.started:
                raise HTTPException(409,"Noch kein aktiver Druck oder Auftrag geändert.")
            if self.busy:
                raise HTTPException(409,"Auswertung läuft bereits.")
            self.attempts=0
            self.start_download(profile,code)

    def load(self,profile,code,report,cancel):
        plan=filename=None
        message=""
        new_image=None
        cached=None
        trays=None
        choices=None
        details=[]
        def preview(image):
            nonlocal new_image
            new_image=image
            with self.lock:
                if image and not cancel.is_set() and not self.plan:
                    self.image=image
        try:
            path=report.pop("_cache_path",None)
            restore=report.pop("_restore",False)
            cached=cached_plan(path,report) if restore else None
            if cached:
                filename,plan,new_image,trays=cached
            else:
                resume=profile.get("_resume",{})
                if (resume.get("task") not in (None,"","0") and resume["task"]==report.get("subtask_id")
                        and not any(report.get(k) for k in ("gcode_file","job_path","subtask_name"))):
                    report["subtask_name"]=resume["name"]
                    report["gcode_file"]=resume["file"] or ""
                previous=resume.get("plan",{})
                identity=previous.get("identity") or {}
                known_path=identity.get("path")
                if (restore and known_path and not mqtt_path(report)
                        and resume.get("task") not in (None,"","0") and resume["task"]==report.get("subtask_id")
                        and previous.get("count")==report.get("total_layer_num")
                        and (not report.get("subtask_name") or report["subtask_name"]==resume.get("name"))
                        and (not report.get("gcode_file") or report["gcode_file"]==resume.get("file"))):
                    report["job_path"]=known_path
                else:
                    known_path=None
                filename,plan=download(profile,code,report,cancel,preview)
                if known_path and getattr(plan,"identity",None):
                    plan.identity["source"]="Gespeicherter Dateipfad"
            if report.get("_selected_file") and ((report.get("total_layer_num") and report["total_layer_num"]!=plan[0])
                    or (report.get("layer_num") or 0)>plan[0]):
                plan=None
                new_image=None
                raise AnalysisError("Layerzahl passt nicht zum laufenden Druck. Andere Datei wählen.")
            if not cached:
                cache_plan(path,report,filename,plan,new_image,cancel)
        except FileChoice as exc:
            choices=exc.paths
            details=exc.details
            message=str(exc)
        except AnalysisError as exc:
            message=str(exc)
        except ftplib.error_perm:
            message="FTPS-Zugriff abgelehnt. LAN-Code und Dateizugriff prüfen."
        except (OSError,ftplib.Error,EOFError):
            message="FTPS-Download fehlgeschlagen. Lokalen Zugriff und Port 990 prüfen."
        except Exception as exc:
            logging.warning("Druckdatei nicht auswertbar: %s",type(exc).__name__)
            message="Druckdatei unvollständig oder ungültig."
        with self.lock:
            if cancel.is_set():
                return
            self.busy=False
            self.message=message
            if choices is not None:
                self.choices=choices
                self.file_details=details
            if not self.plan or (plan and (not self.report.get("total_layer_num") or plan[0]==self.report["total_layer_num"])):
                if self.plan and (self.filename!=filename or getattr(self.plan,"identity",None)!=getattr(plan,"identity",None)):
                    self.mapping={}
                    self.token=secrets.token_hex(12)
                self.saved_trays=trays if plan and cached else None
                if plan and cached:
                    saved=profile.get("_resume",{}).get("plan",{})
                    if saved.get("count")==plan[0] and saved.get("identity")==plan.identity:
                        self.mapping={r["tool"]:r["slot"] for r in saved.get("rows",[]) if r.get("via")=="Manuell" and r.get("slot")}
                self.image=new_image if plan else None
                self.filename=filename
                self.plan=plan
            elif plan:
                self.message="Neue Datei hat eine andere Layerzahl. Bisherige Auswertung bleibt erhalten."
            self.next_try=time.monotonic()+30
            self.ready.notify_all()

    def check_upload(self,token):
        with self.lock:
            if token!=self.token or self.report.get("gcode_state") not in ACTIVE or not self.started:
                raise HTTPException(409,"Druckauftrag geändert oder beendet.")
            if self.busy or (self.plan and self.report.get("total_layer_num") in (None,0,self.plan[0])):
                raise HTTPException(409,"Die automatische Auswertung läuft oder ist schon abgeschlossen.")

    def import_file(self,token,name,file):
        with self.lock:
            self.check_upload(token)
            cancel,report=self.cancel,dict(self.report)
            self.busy=True
        previews=[]
        try:
            try:
                plan=read_job(file,report,cancel,previews.append)
            except AnalysisError as exc:
                raise HTTPException(422,str(exc)) from exc
            except Exception as exc:
                raise HTTPException(422,"Druckdatei unlesbar oder unvollständig.") from exc
            with self.lock:
                if self.token!=token or self.report.get("gcode_state") not in ACTIVE:
                    raise HTTPException(409,"Druckauftrag geändert oder beendet.")
                count=self.report.get("total_layer_num")
                if (count and plan[0]!=count) or (self.report.get("layer_num") or 0)>plan[0]:
                    raise HTTPException(422,"Layerzahl passt nicht zum laufenden Druck.")
                self.plan,self.filename=plan,name
                self.image=previews[0] if previews else None
                self.saved_trays=None
                cache_plan(self.cache_path,report,name,plan,self.image,cancel)
                self.mapping={}
                self.message=""
        finally:
            with self.lock:
                if token==self.token:
                    self.busy=False
                    self.ready.notify_all()

    def assign(self,token,values,valid):
        with self.lock:
            if self.token!=token or not self.plan:
                raise HTTPException(409,"Druckauftrag geändert. Bitte neu öffnen.")
            if not values.keys()<=self.plan[1].keys() or any(v not in valid for v in values.values()):
                raise HTTPException(422,"Nur bekannte Filamente und Fächer auswählen.")
            self.mapping=dict(values)

    def checkpoint(self,state):
        """Keep the settlement summary independent of the live graphics cache."""
        with self.lock:
            if not self.plan or self.report.get("gcode_state") not in ACTIVE:
                return None
            if any(self.report.get(k) and state.get(k) and self.report[k]!=state[k]
                   for k in ("subtask_id","subtask_name","gcode_file","plate_path","job_path")):
                return None
            if state.get("plate_path") and state["plate_path"]!=self.report.get("plate_path"):
                return None
            result=self.snapshot(self.plan[0])
            if not result.get("rows"):
                return None
            if not compatible(result.get("identity"),state):
                return None
            return dict(plate_path=self.report.get("plate_path"),count=result["count"],done=result["count"],total=result["total"],used=result["total"],identity=result.get("identity"),
                        rows=[{k:r.get(k) for k in ("tool","slot","total","used","via")} for r in result["rows"]])

    def settlement(self,state):
        """Read the job before the terminal report clears its layer data."""
        with self.ready:
            if state.get("gcode_state")=="FINISH" and self.busy:
                # Short jobs can finish while the FTPS worker is parsing the file.
                cancel=self.cancel
                self.ready.wait_for(lambda: not self.busy or cancel.is_set(),timeout=45)
                if cancel.is_set():
                    return None
            if not self.plan or self.report.get("gcode_state") not in ACTIVE:
                return None
            if state.get("plate_path") and state["plate_path"]!=self.report.get("plate_path"):
                return None
            for field in ("subtask_id","gcode_file","subtask_name","job_path","plate_path"):
                if state.get(field) and self.report.get(field) and state[field]!=self.report[field]:
                    return None
            if not compatible(getattr(self.plan,"identity",None),state):
                return None
            if state.get("total_layer_num") and state["total_layer_num"]!=self.plan[0]:
                return None
            if state.get("gcode_state")=="FINISH":
                if not self.report.get("ams_mapping") and state.get("ams_mapping"):
                    self.report["ams_mapping"]=state["ams_mapping"]
                return self.snapshot(self.plan[0])
            # Some cancellation reports already reset layer_num to zero.
            current=max(state.get("layer_num") or 0,self.report.get("layer_num") or 0)
            if current>self.plan[0]:
                return None
            return self.snapshot(current-1) if current>1 else self.snapshot()

    def snapshot(self,layer=None,token=None):
        with self.lock:
            if token is not None and (token!=self.token or not self.plan):
                raise HTTPException(409,"Druckauftrag geändert. Bitte neu öffnen.")
            if not self.report:
                return None
            ready=self.started and not self.busy and self.report["gcode_state"] in ACTIVE
            if not self.plan:
                return {"message":self.message,"token":self.token,"can_upload":ready,"can_retry":ready,"file_count":len(self.choices),"candidates":self.file_details}
            count,tools=self.plan
            reported=self.report.get("total_layer_num")
            if reported and count!=reported:
                return {"message":f"Layerzahl weicht ab (Datei {count}, Drucker {reported}). Keine Schätzung.",
                        "token":self.token,"can_upload":ready,"can_retry":ready,"file_count":len(self.choices),"candidates":self.file_details}
            current=self.report.get("layer_num")
            finished=self.report["gcode_state"]=="FINISH"
            if not finished and current is not None and current>count:
                return {"message":"Drucker meldet mehr Layer als die Datei enthält."}
            done=count if finished else max(0,(current or 0)-1)
            if layer is not None:
                if not 1<=layer<=count:
                    raise HTTPException(422,"Ungültige Layernummer.")
                done=layer
            trays=self.report.get("ams_mapping",self.saved_trays or [])
            auto={i:slot(v) for i,v in enumerate(trays) if slot(v)}
            mapping=dict(auto)
            refills=self.report.get("refills",[])
            conflict=False
            if len(tools)==1 and "current" in self.inferred:
                tool=next(iter(tools))
                active=self.inferred["current"]
                if refills and not active and not self.inferred.get("conflict"):
                    chain={item[k] for item in refills for k in ("old","new")}
                    if (not self.report.get("current") or self.report["current"] in chain) and (tool not in auto or auto[tool] in chain):
                        active=auto.get(tool,refills[0]["old"])
                conflict=not active or (tool in auto and auto[tool]!=active)
                mapping[tool]=None if conflict else active
            if self.inferred.get("conflict"):
                conflict=True
                mapping.clear()
            mapping.update(self.mapping)
            rows=summary(self.plan,done,mapping)
            planned=summary(self.plan,current,mapping) if current and not finished and layer is None else rows
            for row,now in zip(rows,planned):
                row["current"]=now["last"] if not finished and current else 0
            for row in rows:
                t=row["tool"]
                row["via"]="Manuell" if t in self.mapping else "Widerspruch" if conflict else "Drucker" if t in auto else "Aktives Fach" if row["slot"] else "Offen"
                row["reportedSlot"]=auto.get(t)
                row["observedSlot"]=self.inferred.get("current") if len(tools)==1 else None
            slot_rows=rows
            if refills:
                used={}
                for row in rows:
                    if row["slot"]:
                        used[row["slot"]]=used.get(row["slot"],0)+row["used"]
                slot_rows=[dict(slot=k,used=v) for k,v in split_refills(used,refills).items()]
            return dict(token=self.token,file=self.filename,identity=getattr(self.plan,"identity",None),count=count,current=current,done=done,
                        slotRows=slot_rows if refills else None,refills=refills,
                        picture=bool(getattr(self.plan,"paths",None) and current in self.plan.paths.ranges),
                        can_retry=ready,message=self.message,
                        finished=finished,rows=rows,used=sum(r["used"] for r in rows),
                        layerMg=sum(r["current"] for r in rows),total=sum(r["total"] for r in rows))
