import csv
import base64
from PIL import Image, ImageOps
import hashlib
import io
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager, asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict

from devices import scale_net, printer_usage
from cryptography.fernet import Fernet, InvalidToken
import bambu
import printer_watch
import printer_discovery
import re
import scales
import scale_store

VERSION = "1.14.0"

DB = Path(os.getenv("DATA_DIR", "data")) / "bestand.sqlite"
MIGRATIONS = ["""
CREATE TABLE account(salt BLOB, digest BLOB);
CREATE TABLE products(id INTEGER PRIMARY KEY, maker TEXT, material TEXT, shade TEXT,
 color TEXT, diameter REAL, UNIQUE(maker,material,shade,color,diameter));
CREATE TABLE rolls(id INTEGER PRIMARY KEY, product INTEGER REFERENCES products,
 nfc TEXT UNIQUE, initial INTEGER, net INTEGER CHECK(net>=0), tare INTEGER,
 spool TEXT, price INTEGER, bought TEXT, location TEXT, notes TEXT, warn INTEGER,
 archived INTEGER DEFAULT 0, version INTEGER DEFAULT 1);
CREATE TABLE events(id TEXT PRIMARY KEY, stamp TEXT DEFAULT CURRENT_TIMESTAMP,
 kind TEXT, title TEXT, result TEXT, payload TEXT, issue TEXT, resolved INTEGER DEFAULT 0);
CREATE TABLE entries(event TEXT REFERENCES events, roll INTEGER REFERENCES rolls,
 delta INTEGER, balance INTEGER, cost INTEGER, PRIMARY KEY(event,roll));
""", """
CREATE TABLE printers(
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, model TEXT NOT NULL,
 firmware TEXT, feed TEXT, ip TEXT UNIQUE, serial TEXT UNIQUE, secret BLOB NOT NULL,
 fingerprint TEXT, checked TEXT, report TEXT, error TEXT, revision INTEGER DEFAULT 1);
""", scale_store.SCHEMA, """
ALTER TABLE scales ADD COLUMN priority TEXT NOT NULL DEFAULT 'server';
ALTER TABLE scales ADD COLUMN last_status INTEGER;
CREATE TRIGGER roll_previous AFTER UPDATE OF net ON rolls
WHEN NEW.nfc IS NOT NULL AND OLD.net IS NOT NULL AND OLD.net IS NOT NEW.net
BEGIN
 INSERT INTO scale_previous(nfc,previous) VALUES(NEW.nfc,OLD.net)
 ON CONFLICT(nfc) DO UPDATE SET previous=excluded.previous;
END;
CREATE TRIGGER rename_nfc AFTER UPDATE OF nfc ON rolls
WHEN OLD.nfc IS NOT NEW.nfc
BEGIN
 DELETE FROM scale_previous WHERE nfc=OLD.nfc OR nfc=NEW.nfc;
END;
""", "ALTER TABLE scales ADD COLUMN label TEXT NOT NULL DEFAULT '';"]
# Only changes visible in /api/state invalidate the UI. Scale heartbeats
# have their own endpoint and must not trigger a full history download.
MIGRATIONS.append("""
CREATE TABLE ui_revision(token TEXT NOT NULL);
INSERT INTO ui_revision VALUES(lower(hex(randomblob(16))));
""" + "".join(f"""
CREATE TRIGGER ui_{table}_{operation} AFTER {operation} ON {table}
BEGIN
 UPDATE ui_revision SET token=lower(hex(randomblob(16)));
END;
""" for table in ("products","rolls","events","entries","printers")
    for operation in ("INSERT","UPDATE","DELETE")))
MIGRATIONS.append("""
CREATE TABLE spool_types(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
    normalized TEXT NOT NULL UNIQUE, tare INTEGER NOT NULL CHECK(tare>=0), version INTEGER NOT NULL DEFAULT 1);
INSERT OR IGNORE INTO spool_types(name,normalized,tare)
 SELECT trim(value->>'name'),fold(value->>'name'),cast(round((value->>'weight')*1000) AS integer)
 FROM scale_catalog,json_each(data,'$.spools') WHERE trim(value->>'name')!='';
INSERT OR IGNORE INTO spool_types(name,normalized,tare)
 SELECT trim(spool),fold(spool),coalesce(tare,0) FROM rolls
 WHERE trim(spool)!='' ORDER BY tare IS NULL,id DESC;
INSERT INTO spool_types(name,normalized,tare)
 SELECT 'Standard','standard',0 WHERE NOT EXISTS(SELECT 1 FROM spool_types);
UPDATE rolls SET spool=(SELECT name FROM spool_types WHERE normalized=fold(rolls.spool))
 WHERE trim(spool)!='';
UPDATE ui_revision SET token=lower(hex(randomblob(16)));
""" + "".join(f"""
CREATE TRIGGER ui_{table}_{operation} AFTER {operation} ON {table}
BEGIN
 UPDATE ui_revision SET token=lower(hex(randomblob(16)));
END;
""" for table in ("scale_catalog","spool_types")
    for operation in ("INSERT","UPDATE","DELETE")))
MIGRATIONS.append("""
CREATE TABLE trash(roll INTEGER PRIMARY KEY REFERENCES rolls ON DELETE CASCADE,
    tag TEXT, archived INTEGER NOT NULL, removed TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE roll_counter(last INTEGER NOT NULL);
INSERT INTO roll_counter SELECT coalesce(max(id),0) FROM rolls;
UPDATE ui_revision SET token=lower(hex(randomblob(16)));
""")
MIGRATIONS.append("""
CREATE TABLE photos(id INTEGER PRIMARY KEY AUTOINCREMENT, roll INTEGER NOT NULL REFERENCES rolls ON DELETE CASCADE,
 jpeg BLOB NOT NULL, preview BLOB NOT NULL);
CREATE INDEX photos_roll ON photos(roll,id);
UPDATE ui_revision SET token=lower(hex(randomblob(16)));
""")
MIGRATIONS.append("ALTER TABLE scales ADD COLUMN sync_base BLOB;")
MIGRATIONS.append("""
ALTER TABLE printers ADD COLUMN monitor INTEGER NOT NULL DEFAULT 0;
ALTER TABLE printers ADD COLUMN mapping TEXT NOT NULL DEFAULT '{}';
ALTER TABLE printers ADD COLUMN map_version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE printers ADD COLUMN active_job TEXT;
UPDATE ui_revision SET token=lower(hex(randomblob(16)));
""")
MIGRATIONS.append("ALTER TABLE events ADD COLUMN review TEXT NOT NULL DEFAULT '';")
VIEW = """SELECT r.*,p.maker,p.material,p.shade,p.color,p.diameter
          FROM rolls r JOIN products p ON p.id=r.product WHERE r.id NOT IN (SELECT roll FROM trash)"""
sessions = {}


@contextmanager
def database(write=False):
    db = sqlite3.connect(DB, timeout=10)
    db.create_function("fold",1,lambda s:(s or "").strip().casefold())
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app):
    DB.parent.mkdir(parents=True, exist_ok=True)
    with database() as db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            raise RuntimeError("Datenbank benötigt neuere Software")
        for i in range(version, len(MIGRATIONS)):
            db.executescript(f"BEGIN IMMEDIATE;{MIGRATIONS[i]} PRAGMA user_version={i+1}; COMMIT;")
    if os.getenv("SCALES","0")=="1":
        link.start()
    try:
        streams.start()
        yield
    finally:
        discovery.stop()
        streams.stop()
        link.stop()


app = FastAPI(version=VERSION, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory="static"))


@app.exception_handler(RequestValidationError)
async def invalid(req, exc):
    # Avoid echoing raw form values, especially passwords.
    fields = ", ".join(str(error["loc"][-1]) for error in exc.errors() if error["loc"])
    return JSONResponse({"detail": "Ungültige Eingabe bei " + fields}, status_code=422)


@app.middleware("http")
async def protect(req: Request, call_next):
    if req.method != "GET" and req.headers.get("x-filament") != "1":
        return Response(status_code=403)
    if req.url.path.startswith("/api/") and req.url.path != "/api/auth":
        if sessions.get(req.cookies.get("sid"), 0) <= time.time():
            return Response(status_code=401)
    res = await call_next(req)
    res.headers["Cache-Control"] = "no-store"
    res.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
    return res


@app.get("/")
def index():
    return FileResponse("static/index.html")


@app.get("/api/android.apk")
def android_package():
    apk = Path(__file__).with_name("Spulenwerk-NFC-1.1.0.apk")
    if not apk.is_file():
        raise HTTPException(404,"Android-App fehlt im Serverpaket.")
    return FileResponse(apk,filename=apk.name,media_type="application/vnd.android.package-archive",
                        headers={"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"})


@app.get("/health")
def health():
    return {"ok": True, "version": VERSION}


@app.get("/api/auth")
def status(req: Request):
    with database() as db:
        return dict(version=VERSION, setup=not db.execute("SELECT 1 FROM account").fetchone(),
                    logged=sessions.get(req.cookies.get("sid"), 0) > time.time())


class Login(BaseModel):
    password: str = Field(min_length=10, max_length=256)
    setup: bool


@app.post("/api/auth")
def login(data: Login, res: Response):
    with database(True) as db:
        row = db.execute("SELECT * FROM account").fetchone()
        if data.setup != (row is None):
            raise HTTPException(409, "Bitte Seite neu laden.")
        salt = row[0] if row else secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac("sha256", data.password.encode(), salt, 600000)
        if row and not secrets.compare_digest(row[1], digest):
            raise HTTPException(401, "Passwort falsch.")
        if not row:
            db.execute("INSERT INTO account VALUES(?,?)", (salt, digest))
    sid = secrets.token_urlsafe(32)
    sessions[sid] = time.time() + 43200
    res.set_cookie("sid", sid, httponly=True, samesite="strict", max_age=43200)
    return True


@app.post("/api/logout")
def logout(req: Request, res: Response):
    sessions.pop(req.cookies.get("sid"), None)
    res.delete_cookie("sid")
    return True


Number = Annotated[int, Field(ge=0, le=1000000000, strict=True)]
Text = Annotated[str, Field(max_length=180)]
Name = Annotated[str, Field(min_length=1, max_length=120)]


class Roll(BaseModel):
    photo: str | None = Field(default=None,max_length=4_000_000)
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    maker: Name
    material: Name
    shade: Text = ""
    color: str = Field(pattern="^#[0-9a-fA-F]{6}$")
    diameter: float = Field(gt=0, le=20)
    nfc: Text | None = None
    initial: Number | None = None
    tare: Number | None = None
    spool: Text = ""
    price: Number | None = None
    bought: date | None = None
    location: Text = ""
    notes: str = Field(default="", max_length=3000)
    warn: Number = 100000
    archived: bool = False


class NewRoll(Roll):
    net: Number | None = None


class EditRoll(Roll):
    version: Number


def record(db, key, rid, delta, balance, cost=None):
    db.execute("INSERT INTO entries VALUES(?,?,?,?,?)", (key, rid, delta, balance, cost))


def check_scale_capacity(db):
    if db.execute("SELECT 1 FROM scales LIMIT 1").fetchone():
        try:
            scale_store.snapshot(db)
        except OverflowError:
            raise HTTPException(409, "Waagenbestand über 12 KiB. Bitte zuerst Rollen archivieren.")
        except ValueError:
            raise HTTPException(422, "NFC-ID, Spulentyp und Namen prüfen (max. 120 Zeichen, kein < oder >).")


class SpoolType(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: Name
    tare: Number
    version: Number | None = None


@app.post("/api/spools")
@app.put("/api/spools/{sid}")
def save_spool(data: SpoolType, sid: int | None = None):
    try:
        scale_store.text(data.name)
    except ValueError:
        raise HTTPException(422,"Ungültiger Spulentyp. Keine Steuerzeichen oder < und > verwenden.")
    with database(True) as db:
        key=data.name.casefold()
        if db.execute("SELECT 1 FROM spool_types WHERE normalized=? AND id IS NOT ?",(key,sid)).fetchone():
            raise HTTPException(409,"Dieser Spulentyp existiert bereits.")
        if sid is None:
            sid=db.execute("INSERT INTO spool_types(name,normalized,tare) VALUES(?,?,?)",
                           (data.name,key,data.tare)).lastrowid
        else:
            old=db.execute("SELECT * FROM spool_types WHERE id=? AND version=?",(sid,data.version)).fetchone()
            if not old:
                raise HTTPException(409,"Spulentyp wurde bereits geändert. Bitte erneut öffnen.")
            db.execute("UPDATE spool_types SET name=?,normalized=?,tare=?,version=version+1 WHERE id=?",
                       (data.name,key,data.tare,sid))
            db.execute("""UPDATE rolls SET spool=?,tare=CASE WHEN tare=? OR tare IS NULL THEN ? ELSE tare END,
                          version=version+1 WHERE spool=?""",(data.name,old["tare"],data.tare,old["name"]))
        check_scale_capacity(db)
    return {"id":sid}


@app.delete("/api/spools/{sid}")
def delete_spool(sid:int,version:int):
    with database(True) as db:
        old=db.execute("SELECT name FROM spool_types WHERE id=? AND version=?",(sid,version)).fetchone()
        if not old:
            raise HTTPException(409,"Spulentyp nicht mehr aktuell.")
        if db.execute("SELECT 1 FROM rolls WHERE spool=?", (old["name"],)).fetchone():
            raise HTTPException(409,"Der Spulentyp ist noch einer aktiven oder archivierten Rolle zugeordnet.")
        if db.execute("SELECT count(*) FROM spool_types").fetchone()[0]<=1:
            raise HTTPException(409,"Die Waagen benötigen mindestens einen Spulentyp.")
        db.execute("DELETE FROM spool_types WHERE id=?",(sid,))
    return True


def process_photo(encoded):
    try:
        raw = base64.b64decode(encoded, validate=True)
        with Image.open(io.BytesIO(raw),formats=["JPEG"]) as img:
            if img.width * img.height > 4_000_000:
                raise ValueError()
            img = ImageOps.exif_transpose(img).convert("RGB")
            img.info.clear()
            out = []
            for size in (1600, 360):
                img.thumbnail((size,size),Image.Resampling.LANCZOS)
                stream = io.BytesIO()
                img.save(stream,"JPEG",quality=86)
                out.append(stream.getvalue())
            return out
    except (ValueError, OSError, Image.DecompressionBombError, SyntaxError):
        raise HTTPException(422,"Ungültiges oder zu großes Foto.")


def insert_photo(db,rid,pair):
    if db.execute("SELECT count(*) FROM photos WHERE roll=?",(rid,)).fetchone()[0]>=10:
        raise HTTPException(409,"Maximal zehn Fotos pro Spule. Bitte zuerst ein Bild entfernen.")
    db.execute("INSERT INTO photos(roll,jpeg,preview) VALUES(?,?,?)",(rid,*pair))


class Photo(BaseModel):
    photo: str = Field(max_length=4_000_000)


@app.post("/api/rolls/{rid}/photos")
def add_photo(rid:int, data:Photo):
    pair = process_photo(data.photo)
    with database(True) as db:
        if not db.execute("UPDATE rolls SET version=version+1 WHERE id=? AND id NOT IN (SELECT roll FROM trash)",(rid,)).rowcount:
            raise HTTPException(404,"Spule nicht gefunden.")
        insert_photo(db,rid,pair)
    return {"id":rid}


@app.get("/api/rolls/{rid}/photos/{pid}")
def get_photo(rid:int,pid:int,small:bool=False):
    column = "preview" if small else "jpeg"
    with database() as db:
        row = db.execute(f"SELECT {column} FROM photos WHERE id=? AND roll=? AND roll NOT IN (SELECT roll FROM trash)",(pid,rid)).fetchone()
        if not row:
            raise HTTPException(404,"Foto nicht gefunden.")
        return Response(row[0],media_type="image/jpeg")


@app.delete("/api/rolls/{rid}/photos/{pid}")
def delete_photo(rid:int,pid:int):
    with database(True) as db:
        if not db.execute("DELETE FROM photos WHERE id=? AND roll=? AND roll NOT IN (SELECT roll FROM trash)",(pid,rid)).rowcount:
            raise HTTPException(404,"Foto nicht gefunden.")
        db.execute("UPDATE rolls SET version=version+1 WHERE id=?",(rid,))
    return {"id":rid}


def save(data, rid=None):
    fields = data.model_dump(mode="json")
    encoded = fields.pop("photo")
    pair = process_photo(encoded) if encoded is not None else None
    product = tuple(fields.pop(k) for k in ("maker", "material", "shade", "color", "diameter"))
    fields["nfc"] = fields["nfc"] or None
    with database(True) as db:
        if fields["spool"]:
            try:
                scale_store.text(fields["spool"])
            except ValueError:
                raise HTTPException(422,"Ungültiger Spulentyp.")
            key=fields["spool"].casefold()
            db.execute("INSERT OR IGNORE INTO spool_types(name,normalized,tare) VALUES(?,?,?)",
                       (fields["spool"],key,fields["tare"] or 0))
            spool=db.execute("SELECT name,tare FROM spool_types WHERE normalized=?",(key,)).fetchone()
            fields["spool"]=spool["name"]
            if fields["tare"] is None:
                fields["tare"]=spool["tare"]
        db.execute("INSERT OR IGNORE INTO products VALUES(NULL,?,?,?,?,?)", product)
        fields["product"] = db.execute("SELECT id FROM products WHERE (maker,material,shade,color,diameter)=(?,?,?,?,?)", product).fetchone()[0]
        try:
            if rid is None:
                fields["id"] = scale_store.next_roll_id(db)
                cols = ",".join(fields)
                rid = db.execute(f"INSERT INTO rolls({cols}) VALUES({','.join(':'+k for k in fields)})", fields).lastrowid
                key = secrets.token_hex(16)
                db.execute("INSERT INTO events(id,kind,title) VALUES(?,'Start','Anfangsbestand')", (key,))
                record(db, key, rid, None, data.net)
            else:
                version = fields.pop("version")
                assignments = ",".join(f"{k}=:{k}" for k in fields)
                changed = db.execute(f"""UPDATE rolls SET {assignments},version=version+1 WHERE id=:rid AND version=:v
                                     AND id NOT IN (SELECT roll FROM trash)""",
                                     dict(fields, rid=rid, v=version))
                if not changed.rowcount:
                    raise HTTPException(409, "Bestand verändert. Bitte neu laden.")
        except sqlite3.IntegrityError:
            raise HTTPException(409, "NFC-Kennung bereits vergeben.")
        if pair:
            insert_photo(db,rid,pair)
        check_scale_capacity(db)
    return {"id": rid}


@app.post("/api/rolls")
def create(data: NewRoll):
    return save(data)


@app.put("/api/rolls/{rid}")
def edit(rid: int, data: EditRoll):
    return save(data, rid)


class RollRef(BaseModel):
    id: int = Field(gt=0, le=2**63-1)
    version: int = Field(gt=0, le=2**63-1)


class BulkAction(BaseModel):
    action: Literal["archive","activate","discard"]
    items: list[RollRef] = Field(min_length=1)


def move_to_trash(db, rid, version):
    moved = db.execute("""INSERT OR IGNORE INTO trash(roll,tag,archived)
                        SELECT id,nfc,archived FROM rolls WHERE id=? AND version=?""",(rid,version))
    if not moved.rowcount:
        raise HTTPException(409,"Spule wurde bereits geändert oder gelöscht. Bitte neu laden.")
    db.execute("UPDATE rolls SET archived=1,nfc=NULL,version=version+1 WHERE id=?",(rid,))


@app.post("/api/rolls/bulk")
def bulk(data: BulkAction):
    if len({r.id for r in data.items}) != len(data.items):
        raise HTTPException(422,"Spule mehrfach ausgewählt.")
    with database(True) as db:
        for item in data.items:
            if data.action=="discard":
                move_to_trash(db,item.id,item.version)
            else:
                target = int(data.action=="archive")
                changed = db.execute("""UPDATE rolls SET archived=?,version=version+1
                    WHERE id=? AND version=? AND archived!=? AND id NOT IN (SELECT roll FROM trash)""",
                    (target,item.id,item.version,target))
                if not changed.rowcount:
                    raise HTTPException(409,"Bestand geändert. Bitte Auswahl erneut prüfen.")
        if data.action=="activate":
            check_scale_capacity(db)
    return {"count":len(data.items)}


@app.delete("/api/rolls/{rid}")
def discard(rid: int, version: int):
    with database(True) as db:
        move_to_trash(db,rid,version)
    return {"id":rid}


def restore_one(db,rid,version,without_tag):
    item = db.execute("SELECT * FROM trash WHERE roll=?",(rid,)).fetchone()
    if not item:
        raise HTTPException(409,"Spule ist nicht mehr im Papierkorb.")
    tag = None if without_tag else item["tag"]
    if tag and db.execute("SELECT 1 FROM rolls WHERE nfc=?",(tag,)).fetchone():
        raise HTTPException(409,"Tag-ID inzwischen vergeben. Bitte Papierkorb aktualisieren.")
    changed = db.execute("""UPDATE rolls SET archived=?,nfc=?,version=version+1
                          WHERE id=? AND version=?""",(item["archived"],tag,rid,version))
    if not changed.rowcount:
        raise HTTPException(409,"Spule wurde geändert. Bitte neu laden.")
    db.execute("DELETE FROM trash WHERE roll=?",(rid,))


@app.post("/api/trash/{rid}/restore")
def restore(rid: int, version: int, without_tag: bool=False):
    with database(True) as db:
        restore_one(db,rid,version,without_tag)
        check_scale_capacity(db)
    return {"id":rid}


def purge_selected(db,ids):
    affected = {event for event,roll in db.execute("SELECT event,roll FROM entries") if roll in ids}
    db.executemany("DELETE FROM entries WHERE roll=?",[(i,) for i in ids])
    for key,raw in db.execute("SELECT id,payload FROM events").fetchall():
        payload = json.loads(raw or "{}")
        lines = payload.get("lines",[])
        keep = [line for line in lines if line.get("roll") not in ids]
        if len(keep)!=len(lines):
            payload["lines"] = keep
            db.execute("UPDATE events SET payload=? WHERE id=?",(json.dumps(payload),key))
        if not keep and (lines or key in affected):
            db.execute("DELETE FROM events WHERE id=? AND NOT EXISTS(SELECT 1 FROM entries WHERE event=?)",(key,key))
    db.executemany("DELETE FROM rolls WHERE id=?",[(i,) for i in ids])


class TrashAction(BaseModel):
    action: Literal["restore","purge"]
    revision: str
    ids: list[int] = Field(min_length=1)
    without_tag: list[int] = Field(default_factory=list)


def checked_trash(db,revision):
    if db.execute("SELECT token FROM ui_revision").fetchone()[0] != revision:
        raise HTTPException(409,"Bestand geändert. Bitte den Papierkorb erneut prüfen.")
    return {r["roll"]:r for r in db.execute("""SELECT t.roll,t.tag,r.version FROM trash t
               JOIN rolls r ON t.roll=r.id ORDER BY t.removed DESC,t.roll DESC""")}


@app.post("/api/trash/bulk")
def trash_bulk(data: TrashAction):
    with database(True) as db:
        available=checked_trash(db,data.revision)
        ids=set(data.ids)
        if len(ids)!=len(data.ids) or not ids.issubset(available):
            raise HTTPException(409,"Auswahl ist nicht mehr gültig.")
        if data.action=="purge":
            purge_selected(db,ids)
        else:
            skip=set(data.without_tag)
            if not skip.issubset(ids):
                raise HTTPException(422,"Ungültige Tag-Auswahl.")
            for rid in ids:
                restore_one(db,rid,available[rid]["version"],rid in skip)
            check_scale_capacity(db)
    return {"count":len(ids)}


@app.delete("/api/trash")
def purge(revision: str, rid: int | None=None):
    with database(True) as db:
        ids=set(checked_trash(db,revision))
        if rid is not None:
            ids.intersection_update({rid})
        if not ids:
            raise HTTPException(409,"Keine passende Spule im Papierkorb.")
        purge_selected(db,ids)
    return {"deleted":len(ids)}


class Line(BaseModel):
    roll: Number | None = None
    amount: Number | None = None
    slot: Text = ""


class Event(BaseModel):
    id: Name
    kind: Literal["Verbrauch", "Korrektur", "Waage", "Druck"]
    title: Name
    result: Literal["Fertig", "Abbruch", "Fehler"] = "Fertig"
    gross: bool = False
    confirmed: bool = False
    lines: list[Line] = Field(min_length=1, max_length=32)
    resolves: Name | None = None


class Review(BaseModel):
    id: Name
    action: Literal["skip","close","resume"]


@app.post("/api/events/review")
def review_event(data: Review):
    with database(True) as db:
        updated=db.execute("""UPDATE events SET review=?,resolved=?
            WHERE id=? AND issue IS NOT NULL AND resolved=0""",
            ("" if data.action=="resume" else data.action, data.action=="close", data.id))
        if not updated.rowcount:
            raise HTTPException(409,"Dieser Prüffall ist nicht mehr offen.")
    return True


@app.post("/api/events")
def book(e: Event):
    with database(True) as db:
        return book_in_db(db,e)


def book_in_db(db,e,source=None):
    payload = e.model_dump_json() if not source else json.dumps(dict(e.model_dump(),source=source))
    old = db.execute("SELECT * FROM events WHERE id=?", (e.id,)).fetchone()
    if old:
        if old["payload"] != payload:
            raise HTTPException(409, "Ereignis-ID bereits anders verwendet.")
        return dict(issue=old["issue"], duplicate=True)
    if e.resolves and not db.execute("SELECT 1 FROM events WHERE id=? AND issue IS NOT NULL AND resolved=0",
                                     (e.resolves,)).fetchone():
        raise HTTPException(409,"Prüffall bereits abgeschlossen. Keine Buchung durchgeführt.")
    if e.kind == "Waage" and not e.confirmed:
        raise HTTPException(400, "Wiegung bestätigen.")
    issue = None
    changes = []
    if e.kind == "Druck" and printer_usage(e.result, e.lines, partial=source in ("G-Code","AMS")) is None:
        issue = "Druck oder Zuordnung unklar. Verbrauch je Rolle prüfen."
    elif e.kind != "Druck" and len(e.lines) != 1:
        raise HTTPException(400, "Genau eine Rolle auswählen.")
    else:
        for line in e.lines:
            r = db.execute("SELECT * FROM rolls WHERE id=? AND archived=0", (line.roll,)).fetchone()
            if not r or line.amount is None:
                issue = "Rolle oder Menge fehlt."
                break
            before = r["net"]
            cost = None
            if e.kind in ("Druck", "Verbrauch"):
                if before is None or before < line.amount or not line.amount:
                    issue = "Bestand unbekannt, zu klein oder Menge null."
                    break
                after = before - line.amount
                if r["initial"] and r["price"] is not None:
                    cost = round(r["price"] * line.amount / r["initial"])
            else:
                after = scale_net(line.amount, e.kind == "Waage" and e.gross, r["tare"])
                if after is None:
                    issue = "Leergewicht fehlt oder übersteigt Bruttogewicht."
                    break
            changes.append((line.roll, None if before is None else after-before, after, cost))
    db.execute("INSERT INTO events(id,kind,title,result,payload,issue) VALUES(?,?,?,?,?,?)",
               (e.id, e.kind, e.title, e.result, payload, issue))
    if not issue:
        for rid, delta, balance, cost in changes:
            db.execute("UPDATE rolls SET net=?, version=version+1 WHERE id=?", (balance, rid))
            record(db, e.id, rid, delta, balance, cost)
        if e.resolves:
            db.execute("UPDATE events SET resolved=1,review='' WHERE id=? AND issue IS NOT NULL", (e.resolves,))
        check_scale_capacity(db)
    return dict(issue=issue)


@app.get("/api/state")
def state(since: str | None = None):
    with database() as db:
        revision = db.execute("SELECT token FROM ui_revision").fetchone()[0]
        if since == revision:
            return Response(status_code=204)
        photos = {}
        for rid,pid in db.execute("SELECT roll,id FROM photos ORDER BY id DESC"):
            photos.setdefault(rid,[]).append(pid)
        rolls = [dict(r,photos=photos.get(r["id"],[])) for r in db.execute(VIEW+" ORDER BY r.id DESC")]
        trash = [dict(r) for r in db.execute("""SELECT r.id,r.version,r.net,p.maker,p.material,p.shade,
                 t.tag,t.removed,t.archived,EXISTS(SELECT 1 FROM rolls WHERE nfc=t.tag) AS taken
                 FROM trash t JOIN rolls r ON r.id=t.roll JOIN products p ON p.id=r.product
                 ORDER BY t.removed DESC,r.id DESC""")]
        events = {r["id"]: dict(r, lines=[]) for r in db.execute("SELECT * FROM events ORDER BY rowid DESC")}
        for r in db.execute("SELECT * FROM entries"):
            events[r["event"]]["lines"].append(dict(r))
        for event in events.values():
            event["payload"] = json.loads(event["payload"] or "{}")
        printers = [{**dict(p), "mapping":json.loads(p["mapping"]), "report":json.loads(p["report"] or "{}")} for p in db.execute(
            "SELECT id,name,model,firmware,feed,ip,serial,checked,report,error,monitor,mapping,map_version,active_job IS NOT NULL AS printing FROM printers ORDER BY name")]
        return dict(revision=revision, rolls=rolls, trash=trash, events=list(events.values()), printers=printers,
                    catalog=scale_store.choices(db))


def printer_cipher():
    path = DB.with_name("printer.key")
    if not path.exists():
        with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as f:
            f.write(Fernet.generate_key())
    return Fernet(path.read_bytes())


link = scales.Link(database,printer_cipher)


def finish_job(db,row,job,state,session,status,analysis=None):
    label=(row["name"]+" · "+(job["name"] or "Druck"))[:120]
    outcome={"FINISH":"Fertig","FAILED":"Fehler"}.get(status,"Abbruch")
    completed=status=="FINISH"
    lines,issue=printer_watch.usage(db,job,state,session,analysis,completed)
    if lines:
        source=("Slicer" if completed and job["settings"].get("grams")
                else "G-Code" if analysis and analysis.get("used") else "AMS")
        event=Event(id=job["id"],kind="Druck",title=label,lines=lines,result=outcome)
        db.execute("SAVEPOINT consumption")
        try:
            book_in_db(db,event,source)
        except HTTPException as error:
            db.execute("ROLLBACK TO consumption")
            issue=error.detail
        finally:
            db.execute("RELEASE consumption")
    if issue:
        db.execute("""INSERT INTO events(id,kind,title,result,payload,issue)
                     VALUES(?,'Druck',?,?,?,?)""",
                   (job["id"],label,outcome,json.dumps(dict(source="MQTT",lines=[])),issue))


def track_print(profile,state,previous,session,analysis=None):
    status=state.get("gcode_state")
    active=status in ("RUNNING","PAUSE","PAUSED")
    if not active and status not in ("FINISH","FAILED","IDLE","CANCELLED","CANCELED"):
        return
    before=previous or {}
    if all(before.get(k)==state.get(k) for k in ("gcode_state","subtask_id","subtask_name","gcode_file","current","slots")):
        return
    with database(True) as db:
        row=db.execute("SELECT * FROM printers WHERE id=? AND monitor=1 AND revision=?",
                       (profile["id"],profile["revision"])).fetchone()
        if not row:
            return
        job=json.loads(row["active_job"] or "null")
        if active:
            if job and job["task"] and state.get("subtask_id") and job["task"]!=state["subtask_id"]:
                finish_job(db,row,job,state,session,"CANCELLED")
                job=None
            if not job:
                complete=status=="RUNNING" and before.get("gcode_state") in ("IDLE","PREPARE","FINISH","FAILED")
                job=printer_watch.start_job(db,row,state,session,complete)
            printer_watch.observe(job,state)
        elif job:
            printer_watch.observe(job,state)
            finish_job(db,row,job,state,session,status,analysis)
            job=None
        encoded=json.dumps(job) if job else None
        if encoded!=row["active_job"]:
            db.execute("UPDATE printers SET active_job=? WHERE id=?",(encoded,row["id"]))


streams=printer_watch.Streams(database,printer_cipher,track_print)
discovery=printer_discovery.Discovery()


@app.post("/api/printers/discovery")
def start_printer_search():
    return discovery.start()


@app.get("/api/printers/discovery")
def found_printers():
    return discovery.status()


@app.get("/api/printers/live")
def live_printers():
    return streams.status()


@app.get("/api/printers/{pid}/preview/{token}")
def printer_preview(pid:int,token:str):
    with streams.lock:
        monitor=streams.layers.get(pid)
        if monitor and streams.live.get(pid,{}).get("online"):
            with monitor.lock:
                if monitor.token==token and monitor.image:
                    return Response(monitor.image,media_type="image/png")
    raise HTTPException(404,"Keine aktuelle Druckvorschau.")


class ToolSlots(BaseModel):
    token:str=Field(max_length=32)
    slots:dict[int,str]=Field(max_length=64)


@app.get("/api/printers/{pid}/layer/{layer}")
def layer_detail(pid:int,layer:int,token:str):
    with streams.lock:
        monitor=streams.layers.get(pid)
        if not monitor or not streams.live.get(pid,{}).get("online"):
            raise HTTPException(409,"Drucker nicht verbunden.")
        return monitor.snapshot(layer,token)


@app.put("/api/printers/{pid}/tools")
def tool_slots(pid:int,data:ToolSlots):
    with database() as db:
        row=get_printer(db,pid)
        valid=set(json.loads(row["mapping"]).get("slots",{}))
    with streams.lock:
        monitor=streams.layers.get(pid)
        live=streams.live.get(pid,{})
        if not monitor or not live.get("online"):
            raise HTTPException(409,"Drucker nicht verbunden.")
        valid.update(live.get("report",{}).get("slots",{}))
        monitor.assign(data.token,data.slots,valid)
    return True


SLOT_PATTERN = r"ext[01]|(?:[0-9]|[1-9][0-9]|1[0-3][0-9]|14[0-3]):[0-3]"


def check_assignment(db,pid,revision,ids):
    row=get_printer(db,pid)
    manual_state=json.loads(row["report"] or "{}").get("gcode_state") if not row["monitor"] else None
    if manual_state in ("PREPARE","RUNNING","PAUSE","PAUSED"):
        raise HTTPException(409,"Letzte Meldung zeigt einen laufenden Druck. Bitte nach Druckende den Status abrufen.")
    if row["active_job"] or revision!=row["map_version"]:
        raise HTTPException(409,"Druck läuft oder Zuordnung geändert. Bitte die Übersicht prüfen.")
    if any(not db.execute("SELECT 1 FROM rolls WHERE id=? AND archived=0",(rid,)).fetchone()
           for rid in ids):
        raise HTTPException(409,"Eine Spule ist nicht mehr aktiv.")
    for other in db.execute("SELECT name,mapping FROM printers WHERE id<>?",(pid,)):
        if ids.intersection(json.loads(other["mapping"]).get("slots",{}).values()):
            raise HTTPException(409,f'Bitte zuerst die Zuordnung bei {other["name"]} lösen.')
    return row


class SlotChange(BaseModel):
    revision:int
    slot:str
    roll:int|None=Field(...,gt=0,lt=2**63)
    nfc:str|None=Field(None,min_length=1,max_length=120)


@app.put("/api/printers/{pid}/slot")
def change_slot(pid:int,data:SlotChange):
    key=data.slot
    if not re.fullmatch(SLOT_PATTERN,key):
        raise HTTPException(422,"Ungültiges Fach.")
    live=streams.status().get(pid,{}).get("report",{}).get("slots",{})
    with database(True) as db:
        rid=data.roll
        if data.nfc is not None:
            if rid is not None:
                raise HTTPException(422,"Entweder Spulennummer oder NFC-Kennung angeben.")
            found=db.execute("SELECT id FROM rolls WHERE nfc=? AND archived=0",(data.nfc,)).fetchone()
            if not found:
                raise HTTPException(404,"Keine aktive Spule für diesen NFC-Tag. Bitte einen anderen Tag scannen.")
            rid=found["id"]
        row=check_assignment(db,pid,data.revision,{rid} if rid else set())
        settings=json.loads(row["mapping"])
        slots=settings.setdefault("slots",{})
        tags=settings.setdefault("tags",{})
        affected={key}|{k for k,assigned in slots.items() if assigned==rid}
        if affected.intersection(settings.get("grams",{})):
            raise HTTPException(409,"Bitte zuerst den Slicer-Plan unter „Spulen zuordnen“ anpassen.")
        for k in affected:
            slots.pop(k,None)
            tags.pop(k,None)
        if rid:
            slots[key]=rid
            tag=(live if row["monitor"] else json.loads(row["report"] or "{}").get("slots",{})).get(key,{}).get("tag")
            if tag:
                tags[key]=tag
        db.execute("UPDATE printers SET mapping=?,map_version=map_version+1 WHERE id=?",
                   (json.dumps(settings),pid))
    return {"roll":rid} if data.nfc is not None else True


@app.put("/api/printers/{pid}/mapping")
def map_printer(pid:int,data:printer_watch.Mapping):
    slots=data.slots
    if (len(set(slots.values()))!=len(slots) or
        any(not re.fullmatch(SLOT_PATTERN,k)
            or not 0<rid<2**63 for k,rid in slots.items())):
        raise HTTPException(422,"Jede aktive Spule nur einem gültigen Fach zuordnen.")
    if (not data.grams.keys()<=slots.keys() or any(g<1 or g>1000000 for g in data.grams.values())
            or bool(data.grams)!=bool(data.title.strip())):
        raise HTTPException(422,"Für den Slicer-Plan Drucknamen und Gramm je zugeordnetem Fach angeben.")
    live=streams.status().get(pid,{}).get("report",{}).get("slots",{})
    with database(True) as db:
        row=check_assignment(db,pid,data.revision,set(slots.values()))
        if not row["monitor"]:
            live=json.loads(row["report"] or "{}").get("slots",{})
        tags={k:live[k]["tag"] for k in slots if k in live and live[k].get("tag")}
        settings=dict(slots=slots,estimate=data.estimate,title=data.title.strip(),grams=data.grams,tags=tags)
        db.execute("UPDATE printers SET mapping=?,map_version=map_version+1 WHERE id=?",
                   (json.dumps(settings),pid))
    return True


@app.get("/api/scales/inventory")
def scale_inventory():
    with database() as db:
        try:
            return json.loads(scale_store.snapshot(db, enforce=False)[0])
        except ValueError:
            raise HTTPException(422, "NFC-IDs und Namen prüfen. Maximal 120 Zeichen, kein < oder >.")


app.get("/api/scales")(link.status)
app.get("/api/scales/{device}/control")(link.controls.details)
app.post("/api/scales/{device}/control")(link.controls.submit)
app.put("/api/scales/{device}/label")(link.controls.label)
app.post("/api/scales/discover")(link.discover)
app.post("/api/scales/approve")(link.approve)
app.delete("/api/scales/{device}")(link.revoke)


def get_printer(db, pid):
    row = db.execute("SELECT * FROM printers WHERE id=?", (pid,)).fetchone()
    if not row:
        raise HTTPException(404, "Drucker nicht gefunden.")
    return row


@app.post("/api/printers/{pid}/status")
def printer_status(pid: int):
    with database() as db:
        row = get_printer(db, pid)
        if row["monitor"]:
            raise HTTPException(409,"Live-Überwachung ist aktiv.")
        try:
            code = printer_cipher().decrypt(row["secret"]).decode()
        except InvalidToken:
            raise HTTPException(409, "Bitte unter Bearbeiten den LAN-Zugangscode erneut eingeben.")
    pin = row["fingerprint"]
    error, report = None, {}
    try:
        report, pin = bambu.read_status(row["ip"], row["serial"], code, pin)
    except bambu.ConnectionFailure as exc:
        error = str(exc)
    with database(True) as db:
        changed = db.execute("""UPDATE printers SET checked=CURRENT_TIMESTAMP, error=?, report=?,
            fingerprint=?, revision=revision+1 WHERE id=? AND revision=?""",
            (error, json.dumps(report), pin, pid, row["revision"]))
        if not changed.rowcount:
            raise HTTPException(409, "Konfiguration geändert. Bitte neu laden.")
    return dict(id=pid, error=error, report=report)


@app.post("/api/printers/identify")
def identify_printer(address: bambu.PrinterAddress):
    try:
        return bambu.identify(address)
    except bambu.ConnectionFailure as err:
        raise HTTPException(422,str(err)) from err


def save_printer(data, pid=None):
    serial, ip = data.serial.upper(), str(data.ip)
    with database(True) as db:
        old = get_printer(db, pid) if pid is not None else None
        if old and serial != old["serial"]:
            raise HTTPException(409, "Andere Seriennummer bitte als neuen Drucker anlegen.")
        if old and old["fingerprint"] and data.detected_pin and old["fingerprint"]!=data.detected_pin:
            raise HTTPException(409,"Zertifikat geändert. Geräteidentität und IP prüfen.")
        if data.code:
            raw = data.code.get_secret_value().strip()
            if not (8 <= len(raw) <= 64 and raw.isascii() and raw.isalnum()):
                raise HTTPException(422, "LAN-Zugangscode prüfen (8 bis 64 Buchstaben oder Ziffern).")
            secret = printer_cipher().encrypt(raw.encode())
        elif old and (ip == old["ip"] or old["fingerprint"]):
            secret = old["secret"]
        else:
            raise HTTPException(422, "LAN-Zugangscode für diese Adresse eingeben.")
        values = (data.name, data.model, data.firmware, data.feed, ip, serial, secret, data.monitor)
        try:
            if old:
                if old["active_job"] and not data.monitor:
                    finish_job(db,old,json.loads(old["active_job"]),{},None,"CANCELLED")
                    db.execute("UPDATE printers SET active_job=NULL WHERE id=?",(pid,))
                db.execute("""UPDATE printers SET name=?,model=?,firmware=?,feed=?,ip=?,serial=?,
                    secret=?,monitor=?,fingerprint=COALESCE(fingerprint,?),checked=NULL,report=NULL,error=NULL,revision=revision+1 WHERE id=?""",
                    (*values,data.detected_pin,pid))
            else:
                pid = db.execute("""INSERT INTO printers(name,model,firmware,feed,ip,serial,secret,monitor,fingerprint)
                    VALUES(?,?,?,?,?,?,?,?,?)""", (*values,data.detected_pin)).lastrowid
        except sqlite3.IntegrityError:
            raise HTTPException(409, "Seriennummer oder IP-Adresse ist bereits eingerichtet.")
    streams.restart(pid)
    return printer_status(pid) if data.test and not data.monitor else dict(id=pid)


@app.post("/api/printers")
def add_printer(data: bambu.Printer):
    return save_printer(data)


@app.put("/api/printers/{pid}")
def edit_printer(pid: int, data: bambu.Printer):
    return save_printer(data, pid)


@app.delete("/api/printers/{pid}")
def delete_printer(pid: int):
    with database(True) as db:
        row=get_printer(db, pid)
        if row["active_job"]:
            finish_job(db,row,json.loads(row["active_job"]),{},None,"CANCELLED")
        db.execute("DELETE FROM printers WHERE id=?", (pid,))
    streams.restart(pid)
    return True


@app.get("/api/export")
def export():
    stream = io.StringIO()
    writer = csv.writer(stream, delimiter=";")
    with database() as db:
        rows = db.execute(VIEW)
        writer.writerow([c[0] for c in rows.description])
        for row in rows:
            writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v for v in row])
    return Response(stream.getvalue().encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition":"attachment; filename=rollen.csv"})


@app.get("/api/backup")
def backup():
    with database() as db:
        data = db.serialize()
    return Response(data, media_type="application/octet-stream",
                    headers={"Content-Disposition":"attachment; filename=bestand.sqlite"})
