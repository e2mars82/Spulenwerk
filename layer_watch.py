"""Per-printer, per-job virtual consumption. Never modifies the stock ledger."""
import ftplib
import logging
import secrets
import threading
import time

from fastapi import HTTPException
from gcode_analysis import AnalysisError, summary
from printer_files import download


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


class Layers:
    def __init__(self):
        self.lock=threading.RLock()
        self.cancel=threading.Event()
        self.reset()

    def reset(self):
        self.cancel.set()
        self.cancel=threading.Event()
        self.token=secrets.token_hex(12)
        self.report={}
        self.plan=None
        self.filename=None
        self.image=None
        self.message=""
        self.mapping={}
        self.inferred={}
        self.attempts=0
        self.busy=False
        self.next_try=0

    def stop(self):
        with self.lock:
            self.reset()

    def observe(self,profile,code,state):
        with self.lock:
            status=state.get("gcode_state")
            if status not in ACTIVE:
                if status=="FINISH" and self.report:
                    self.report["gcode_state"]="FINISH"
                elif self.report:
                    self.reset()
                return
            fields=("gcode_state","subtask_id","subtask_name","gcode_file","layer_num","total_layer_num","current","ams_mapping")
            incoming={k:state[k] for k in fields if k in state}
            if self.report.get("gcode_state")=="FINISH" or any(
                    self.report.get(k) and incoming.get(k)!=self.report[k]
                    for k in ("subtask_id","gcode_file","subtask_name")):
                self.reset()
            self.report=incoming
            current=incoming.get("current")
            if incoming.get("layer_num") and current:
                self.inferred.setdefault("current",current)
                if self.inferred["current"]!=current:
                    self.inferred["current"]=None
            if self.plan or self.busy or self.attempts>=3 or time.monotonic()<self.next_try:
                return
            if not (incoming.get("gcode_file") or incoming.get("subtask_name")):
                self.message="Warte auf den Dateinamen des Druckauftrags."
                return
            self.message="Druckdatei über FTPS laden und Layer auswerten …"
            self.busy=True
            self.attempts+=1
            threading.Thread(target=self.load,args=(dict(profile),code,incoming,self.cancel),daemon=True).start()

    def load(self,profile,code,report,cancel):
        plan=filename=None
        message=""
        def preview(image):
            with self.lock:
                if image and not cancel.is_set():
                    self.image=image
        try:
            filename,plan=download(profile,code,report,cancel,preview)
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
            self.filename=filename
            self.plan=plan
            self.next_try=time.monotonic()+30

    def assign(self,token,values,valid):
        with self.lock:
            if self.token!=token or not self.plan:
                raise HTTPException(409,"Druckauftrag geändert. Bitte neu öffnen.")
            if not values.keys()<=self.plan[1].keys() or any(v not in valid for v in values.values()):
                raise HTTPException(422,"Nur bekannte Filamente und Fächer auswählen.")
            self.mapping=dict(values)

    def settlement(self,state):
        """Read the job before the terminal report clears its layer data."""
        with self.lock:
            if not self.plan or self.report.get("gcode_state") not in ACTIVE:
                return None
            for field in ("subtask_id","gcode_file","subtask_name"):
                if state.get(field) and self.report.get(field) and state[field]!=self.report[field]:
                    return None
            if state.get("total_layer_num") and state["total_layer_num"]!=self.plan[0]:
                return None
            if state.get("gcode_state")=="FINISH":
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
            if not self.plan:
                return {"message":self.message}
            count,tools=self.plan
            reported=self.report.get("total_layer_num")
            if reported and count!=reported:
                return {"message":f"Layerzahl weicht ab (Datei {count}, Drucker {reported}). Keine Schätzung."}
            current=self.report.get("layer_num")
            finished=self.report["gcode_state"]=="FINISH"
            if not finished and current is not None and current>count:
                return {"message":"Drucker meldet mehr Layer als die Datei enthält."}
            done=count if finished else max(0,(current or 0)-1)
            if layer is not None:
                if not 1<=layer<=count:
                    raise HTTPException(422,"Ungültige Layernummer.")
                done=layer
            trays=self.report.get("ams_mapping",[])
            auto={i:slot(v) for i,v in enumerate(trays) if slot(v)}
            # Only a single-tool job permits inference from the active tray.
            mapping={next(iter(tools)):self.inferred.get("current")} if len(tools)==1 else {}
            mapping.update(auto)
            mapping.update(self.mapping)
            rows=summary(self.plan,done,mapping)
            planned=summary(self.plan,current,mapping) if current and not finished and layer is None else rows
            for row,now in zip(rows,planned):
                row["current"]=now["last"] if not finished and current else 0
            for row in rows:
                t=row["tool"]
                row["via"]="Manuell" if t in self.mapping else "Drucker" if t in auto else "Aktives Fach" if row["slot"] else "Offen"
            return dict(token=self.token,file=self.filename,count=count,current=current,done=done,
                        finished=finished,rows=rows,used=sum(r["used"] for r in rows),
                        layerMg=sum(r["current"] for r in rows),total=sum(r["total"] for r in rows))
