"""One-shot remote controls bound to an authenticated scale, never to its IP."""
import secrets
import json
import threading
import time
from typing import Literal
from urllib.parse import quote, urlsplit

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from scale_store import encode, snapshot, set_owner


class Report(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    firmware: str = Field(max_length=16)
    boot: str = Field(pattern=r"^[a-f0-9]{16}$")
    revision: str = Field(max_length=32)
    writable: bool
    nfc: str = Field(max_length=120)
    reader: bool
    phoneLinks: bool = False
    led: bool = False
    gross: float | None = None
    battery: int = Field(ge=0, le=100)
    minutes: int = Field(ge=0, le=1440)
    decimals: int = Field(ge=0, le=1)
    factor: float
    clock: str = Field(default="", max_length=24)
    syncAge: int | None = Field(default=None,ge=0)
    ack: str = Field(default="", max_length=32)
    result: str = Field(default="", max_length=200)


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    action: Literal["tare","measure","scan","save","write","link","sync","wake","minutes","decimals","factor","spool","time","led"]
    origin: str = Field(default="",max_length=140)
    boot: str
    nfc: str = Field(default="", max_length=120)
    value: float | None = None
    spool: str = Field(default="", max_length=120)
    revision: str = ""


class Label(BaseModel):
    name: str = Field(max_length=50)


class Controls:
    def __init__(self, database):
        self.database = database
        self.lock = threading.Lock()
        self.states = {}
        self.inventory_token = self.inventory_tag = None

    def forget(self, device):
        with self.lock:
            self.states.pop(device, None)

    def label(self, device: str, data: Label):
        with self.database(True) as db:
            if not db.execute("UPDATE scales SET label=? WHERE device=?", (data.name.strip(),device)).rowcount:
                raise HTTPException(404, "Waage nicht gekoppelt.")
        return True

    def report(self, device, ip, body):
        report = Report.model_validate_json(body)
        with self.lock:
            with self.database() as db:
                scale = db.execute("SELECT imported,owner FROM scales WHERE device=?", (device,)).fetchone()
                if not scale:
                    return 403, None, b""
                compare = scale["imported"] and report.writable and bool(report.revision)
                if compare:
                    set_owner(db,scale["owner"])
                    token = (scale["owner"],db.execute("SELECT token FROM stock_revision WHERE owner=current_owner()").fetchone()[0])
                    if token != self.inventory_token:
                        try:
                            self.inventory_tag = snapshot(db)[1].strip('"')
                        except (ValueError, OverflowError):
                            self.inventory_tag = None
                        self.inventory_token = token
            state = self.states.setdefault(device, {})
            if state.get("boot") != report.boot:
                state.clear()
            state.update(report.model_dump(), ip=ip, seen=time.monotonic())
            job = self.pending(state)
            if job and report.ack == job["id"] and job["sent"]:
                state["feedback"] = report.result
                state.pop("job")
            elif job and not job["sent"]:
                if job["nfc"] != report.nfc and job["action"] in ("save","write","link","tare","spool"):
                    state.pop("job")
                    state["feedback"] = "NFC-Kennung geändert. Auftrag verworfen."
                else:
                    job["sent"] = True
                    return 200, None, encode(dict(job,utcMs=time.time_ns()//1_000_000))
            reply = dict(boot=report.boot,utcMs=time.time_ns()//1_000_000)
            # A manual command always wins. The device checks writability again
            # before fetching, so a pending local weighing is never discarded.
            if not job and compare and self.inventory_tag and report.revision != self.inventory_tag:
                if state["seen"] >= state.get("next_sync",0):
                    state["next_sync"] = state["seen"] + 8
                    reply.update(action="sync",id=secrets.token_hex(8))
            elif compare and report.revision == self.inventory_tag:
                state.pop("next_sync",None)
            return 200, None, encode(reply)

    @staticmethod
    def pending(state):
        job = state.get("job")
        if job and time.monotonic()-state["created"] > (18 if job["sent"] else 7):
            state.pop("job")
            state["feedback"] = ("Keine Bestätigung. Zustand vor erneutem Befehl prüfen."
                                 if job["sent"] else "Auftrag abgelaufen, nicht übermittelt.")
            return None
        return job

    def details(self, device: str):
        with self.database() as db:
            if not db.execute("SELECT 1 FROM scales WHERE device=?", (device,)).fetchone():
                raise HTTPException(404, "Waage nicht gekoppelt.")
            raw, tag = snapshot(db, enforce=False)
        inventory = json.loads(raw)
        with self.lock:
            state = self.states.get(device, {})
            if not state:
                return dict(online=False)
            job = self.pending(state)
            result = {k:state[k] for k in Report.model_fields}
            return dict(**result, ip=state["ip"], online=time.monotonic()-state["seen"]<8,
                        pending=job["action"] if job else None, feedback=state.get("feedback",""),
                        current=tag.strip('"')==state["revision"],
                        roll=next((x for x in inventory["rolls"] if x["id"]==state["nfc"]),None),
                        spools=inventory["spools"])

    def submit(self, device: str, data: Command):
        with self.lock:
            state = self.states.get(device)
            if not state or time.monotonic()-state["seen"]>=8 or data.boot!=state["boot"]:
                raise HTTPException(409,"Waage offline oder neu gestartet.")
            if self.pending(state):
                raise HTTPException(409,"Waage bearbeitet noch einen Auftrag.")
            action, value = data.action, data.value
            with self.database() as db:
                if not db.execute("SELECT 1 FROM scales WHERE device=?", (device,)).fetchone():
                    raise HTTPException(404,"Waage nicht gekoppelt.")
                if action in ("save","write","link","spool"):
                    _, tag = snapshot(db)
                    if (not state["writable"] or not data.nfc or data.nfc!=state["nfc"] or
                            data.revision!=state["revision"] or data.revision!=tag.strip('"')):
                        raise HTTPException(409,"Rolle oder Bestand geändert. Erst synchronisieren.")
            if action=="tare" and (state["nfc"] or data.nfc):
                raise HTTPException(409,"Vor Tara die Rolle entfernen.")
            if action in ("tare","save") and (state["gross"] is None or value is None or abs(value-state["gross"])>3):
                raise HTTPException(409,"Gewicht hat sich geändert. Messwert prüfen.")
            if action in ("minutes","decimals","factor","led"):
                if value is None or not {"minutes":0<=value<=1440 and value.is_integer(),
                                         "decimals":value in (0,1),"led":value in (0,1),"factor":1<=abs(value)<=1000000}[action]:
                    raise HTTPException(422,"Wert außerhalb des zulässigen Bereichs.")
            job = dict(**data.model_dump(exclude={"origin"}),id=secrets.token_hex(8),sent=False)
            if action=="link":
                if not state["phoneLinks"]:
                    raise HTTPException(409,"Für Handy-Links ist Firmware 6.5 erforderlich.")
                try:
                    u=urlsplit(data.origin)
                    if (u.scheme not in ("https","http") or not u.hostname or
                            u.hostname in ("localhost","::1","0.0.0.0") or u.hostname.startswith("127.") or
                            u.username is not None or not data.origin.isascii() or
                            data.origin != u.scheme+"://"+u.netloc or not u.port and u.port is not None):
                        raise ValueError
                except ValueError:
                    raise HTTPException(422,"Spulenwerk über eine vom Handy erreichbare Adresse öffnen.")
                url=data.origin+"/#nfc="+quote(data.nfc,safe="")
                if len(url.split("://",1)[1])+8>144:
                    raise HTTPException(422,"Link zu lang für 144 Bytes. Kürzere Serveradresse verwenden.")
                job["link"]=url
            state["job"] = job
            state["created"] = time.monotonic()
            state["feedback"] = ""
            return {"id":state["job"]["id"]}
