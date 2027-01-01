import asyncio
from contextvars import ContextVar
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
import tempfile
from starlette.concurrency import run_in_threadpool
from contextlib import contextmanager, asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict

from devices import scale_net, printer_usage
from cryptography.fernet import Fernet, InvalidToken
import bambu
import printer_watch
from printer_files import compatible
import mqtt_log
import printer_discovery
import re
import scales
import scale_store

VERSION = "1.27.0"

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
VIEW = """SELECT r.id,r.product,r.nfc,r.initial,r.net,r.tare,r.spool,r.price,r.bought,r.location,r.notes,r.warn,r.archived,r.version,p.maker,p.material,p.shade,p.color,p.diameter
          FROM rolls r JOIN products p ON p.id=r.product WHERE r.owner=current_owner() AND r.id NOT IN (SELECT roll FROM trash)"""
MIGRATIONS.append("""
ALTER TABLE account RENAME TO single_account;
CREATE TABLE account(id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL, normalized TEXT NOT NULL UNIQUE,
 salt BLOB NOT NULL, digest BLOB NOT NULL, admin INTEGER NOT NULL, enabled INTEGER NOT NULL DEFAULT 1);
INSERT INTO account(username,normalized,salt,digest,admin) SELECT 'admin','admin',salt,digest,1 FROM single_account;
DROP TABLE single_account;
CREATE TABLE browser_sessions (token TEXT PRIMARY KEY, expires INTEGER NOT NULL,
 user_id INTEGER NOT NULL REFERENCES account ON DELETE CASCADE);
CREATE INDEX session_expiry ON browser_sessions(expires);
CREATE TABLE login_attempts (ip TEXT PRIMARY KEY, failures INTEGER NOT NULL, blocked_until INTEGER NOT NULL);
CREATE TABLE access_log (id INTEGER PRIMARY KEY, stamp INTEGER NOT NULL, ip TEXT NOT NULL, description TEXT NOT NULL);
""")
MIGRATIONS.append("""
ALTER TABLE printers ADD COLUMN owner INTEGER NOT NULL DEFAULT 1;
ALTER TABLE scales ADD COLUMN owner INTEGER NOT NULL DEFAULT 1;
ALTER TABLE events ADD COLUMN owner INTEGER;
UPDATE printers SET owner=COALESCE((SELECT min(id) FROM account WHERE admin=1),1);
UPDATE scales SET owner=COALESCE((SELECT min(id) FROM account WHERE admin=1),1);
UPDATE events SET owner=COALESCE((SELECT min(id) FROM account WHERE admin=1),1) WHERE kind IN ('Druck','Waage') OR issue IS NOT NULL;
CREATE INDEX device_events ON events(owner,resolved) WHERE issue IS NOT NULL;
""")
# Rebuild the three tables whose original unique keys were global.
PERSONAL_STOCK = """
CREATE TEMP TABLE initial_owner AS SELECT coalesce(min(id),1) AS uid FROM account WHERE admin=1;
CREATE TABLE user_products(id INTEGER PRIMARY KEY, maker TEXT, material TEXT, shade TEXT,
 color TEXT, diameter REAL, owner INTEGER NOT NULL DEFAULT (current_owner()),
 UNIQUE(owner,maker,material,shade,color,diameter));
INSERT INTO user_products SELECT products.*,uid FROM products,initial_owner;
CREATE TABLE user_rolls(id INTEGER PRIMARY KEY, product INTEGER REFERENCES products,
 nfc TEXT, initial INTEGER, net INTEGER CHECK(net>=0), tare INTEGER,
 spool TEXT, price INTEGER, bought TEXT, location TEXT, notes TEXT, warn INTEGER,
 archived INTEGER DEFAULT 0, version INTEGER DEFAULT 1,
 owner INTEGER NOT NULL DEFAULT (current_owner()), UNIQUE(owner,nfc));
INSERT INTO user_rolls SELECT rolls.*,uid FROM rolls,initial_owner;
CREATE TABLE user_types(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
 normalized TEXT NOT NULL, tare INTEGER NOT NULL CHECK(tare>=0), version INTEGER NOT NULL DEFAULT 1,
 owner INTEGER NOT NULL DEFAULT (current_owner()), UNIQUE(owner,normalized));
INSERT INTO user_types SELECT spool_types.*,uid FROM spool_types,initial_owner;
DROP TABLE rolls;
DROP TABLE products;
DROP TABLE spool_types;
ALTER TABLE user_products RENAME TO products;
ALTER TABLE user_rolls RENAME TO rolls;
ALTER TABLE user_types RENAME TO spool_types;
CREATE TABLE user_previous(nfc TEXT,previous INTEGER,owner INTEGER NOT NULL,PRIMARY KEY(owner,nfc));
INSERT INTO user_previous SELECT scale_previous.*,uid FROM scale_previous,initial_owner;
DROP TABLE scale_previous;
ALTER TABLE user_previous RENAME TO scale_previous;
UPDATE scale_catalog SET id=(SELECT uid FROM initial_owner);
UPDATE events SET owner=(SELECT uid FROM initial_owner) WHERE owner IS NULL;
INSERT INTO spool_types(name,normalized,tare,owner)
 SELECT 'Standard','standard',0,id FROM account WHERE id<>(SELECT uid FROM initial_owner);
CREATE TRIGGER init_catalog AFTER INSERT ON account BEGIN
 INSERT OR IGNORE INTO spool_types(name,normalized,tare,owner) VALUES('Standard','standard',0,NEW.id);
END;
DROP TABLE initial_owner;
CREATE TRIGGER roll_previous AFTER UPDATE OF net ON rolls
WHEN NEW.nfc IS NOT NULL AND OLD.net IS NOT NULL AND OLD.net IS NOT NEW.net
BEGIN
 INSERT INTO scale_previous(nfc,previous,owner) VALUES(NEW.nfc,OLD.net,NEW.owner)
 ON CONFLICT(owner,nfc) DO UPDATE SET previous=excluded.previous;
END;
CREATE TRIGGER rename_nfc AFTER UPDATE OF nfc ON rolls WHEN OLD.nfc IS NOT NEW.nfc
BEGIN
 DELETE FROM scale_previous WHERE owner=OLD.owner AND (nfc=OLD.nfc OR nfc=NEW.nfc);
END;
UPDATE ui_revision SET token=lower(hex(randomblob(16)));
""" + "".join(f"""
CREATE TRIGGER ui_{table}_{operation} AFTER {operation} ON {table}
BEGIN
 UPDATE ui_revision SET token=lower(hex(randomblob(16)));
END;
""" for table in ("products","rolls","spool_types") for operation in ("INSERT","UPDATE","DELETE"))
# Per-account change tokens prevent activity in another inventory from
# invalidating an open edit or trash selection.
PERSONAL_STOCK += """
CREATE TABLE stock_revision(owner INTEGER PRIMARY KEY,token TEXT NOT NULL);
INSERT INTO stock_revision SELECT id,lower(hex(randomblob(16))) FROM account;
INSERT OR IGNORE INTO stock_revision VALUES(1,lower(hex(randomblob(16))));
CREATE TRIGGER init_revision AFTER INSERT ON account BEGIN
 INSERT OR IGNORE INTO stock_revision VALUES(NEW.id,lower(hex(randomblob(16))));
END;
"""
for table in ("products","rolls","spool_types","scale_catalog","printers","events","entries"):
    for operation in ("INSERT","UPDATE","DELETE"):
        row="OLD" if operation=="DELETE" else "NEW"
        column=f"{row}.id" if table=="scale_catalog" else f"{row}.owner"
        if table=="entries":
            column=f"(SELECT owner FROM rolls WHERE id={row}.roll)"
        PERSONAL_STOCK+=f"""
        DROP TRIGGER ui_{table}_{operation};
        CREATE TRIGGER ui_{table}_{operation} AFTER {operation} ON {table}
        BEGIN
         UPDATE stock_revision SET token=lower(hex(randomblob(16))) WHERE owner={column};
        END;
        """
PERSONAL_STOCK+="DROP TABLE ui_revision;"
MIGRATIONS.append(PERSONAL_STOCK)
MIGRATIONS.append(mqtt_log.SCHEMA)
MIGRATIONS.append("""
CREATE TABLE terminals(
 device TEXT PRIMARY KEY, secret BLOB NOT NULL, owner INTEGER NOT NULL REFERENCES account(id),
 label TEXT NOT NULL DEFAULT '', last_seen TEXT, last_status INTEGER
);
INSERT INTO terminals SELECT device,secret,owner,label,last_seen,last_status FROM scales WHERE device LIKE 'ams-%';
DELETE FROM scales WHERE device LIKE 'ams-%';
""")
MIGRATIONS.append("""
ALTER TABLE printers ADD COLUMN finished_id TEXT;
ALTER TABLE printers ADD COLUMN finished_name TEXT;
ALTER TABLE printers ADD COLUMN finished_at INTEGER;
""")
MIGRATIONS.append("""
ALTER TABLE printers ADD COLUMN outage TEXT;
ALTER TABLE printers ADD COLUMN ams_cache TEXT;
UPDATE printers SET outage=lower(hex(randomblob(12))) WHERE monitor=0 AND error IS NOT NULL AND error<>'';
""")
MIGRATIONS.append("""
CREATE TABLE notification_history(
 id INTEGER PRIMARY KEY AUTOINCREMENT, owner INTEGER NOT NULL REFERENCES account(id) ON DELETE CASCADE,
 stamp INTEGER NOT NULL DEFAULT (unixepoch()), key TEXT NOT NULL, target TEXT NOT NULL,
 title TEXT NOT NULL, text TEXT NOT NULL, revision TEXT NOT NULL,
 active INTEGER NOT NULL DEFAULT 1, unread INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX notices_by_owner ON notification_history(owner,id);
CREATE INDEX notices_unread ON notification_history(owner,id) WHERE unread=1;
CREATE UNIQUE INDEX notices_active ON notification_history(owner,key) WHERE active=1;
""")
MIGRATIONS.append("ALTER TABLE notification_history ADD COLUMN dismissed INTEGER NOT NULL DEFAULT 0;")
MIGRATIONS.append("ALTER TABLE printers ADD COLUMN hms_state TEXT NOT NULL DEFAULT '{}';")
MIGRATIONS.append("ALTER TABLE printers ADD COLUMN mute_studio INTEGER NOT NULL DEFAULT 0;")
MIGRATIONS.append("""CREATE TABLE hms_rules(
 code TEXT PRIMARY KEY, silent INTEGER NOT NULL, comment TEXT NOT NULL
);""")
MIGRATIONS.append("ALTER TABLE scales ADD COLUMN ams_enabled INTEGER NOT NULL DEFAULT 0 CHECK(ams_enabled IN (0,1));")
FINISH_NOTICE_SECONDS=12*60*60
account_id=ContextVar("account_id",default=1)
SESSION_SECONDS=30*24*3600
LOCK_SECONDS=2*3600


def session_id(req):
    sid=req.cookies.get("sid","")
    return hashlib.sha256(sid.encode()).hexdigest() if sid else ""


def session_user(req):
    with database() as db:
        row=db.execute("""SELECT a.id,a.username,a.admin FROM account a JOIN browser_sessions s ON s.user_id=a.id
                          WHERE s.token=? AND s.expires>? AND a.enabled=1""",(session_id(req),time.time())).fetchone()
        return dict(row) if row else None


def set_session_cookie(req,res,sid):
    res.set_cookie("sid",sid,httponly=True,samesite="strict",secure=req.url.scheme=="https",
                   max_age=SESSION_SECONDS)


def client_ip(req):
    # Uvicorn resolves forwarded addresses only for configured proxy peers.
    return req.client.host if req.client else "unbekannt"


def log_access(db,ip,text):
    db.execute("INSERT INTO access_log(stamp,ip,description) VALUES(?,?,?)",(int(time.time()),ip,text))
    db.execute("DELETE FROM access_log WHERE id<=(SELECT max(id)-2000 FROM access_log)")


def login_limit(db,ip,now):
    row=db.execute("SELECT * FROM login_attempts WHERE ip=?",(ip,)).fetchone()
    if not row or (row["blocked_until"] and row["blocked_until"]<=now):
        return 0,0
    return row["failures"],row["blocked_until"]


@contextmanager
def database(write=False):
    db = sqlite3.connect(DB, timeout=10)
    scale_store.set_owner(db,account_id.get())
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
            rebuild=MIGRATIONS[i]==PERSONAL_STOCK
            if rebuild:
                db.commit()
                db.execute("PRAGMA foreign_keys=OFF")
            db.executescript(f"BEGIN IMMEDIATE;{MIGRATIONS[i]} PRAGMA user_version={i+1};")
            if rebuild and db.execute("PRAGMA foreign_key_check").fetchone():
                raise RuntimeError("Fehlerhafte Datenverknüpfung bei der Bestandsübernahme")
            db.commit()
            db.execute("PRAGMA foreign_keys=ON")
    if os.getenv("SCALES","0")=="1":
        link.start()
    try:
        streams.start()
        yield
    finally:
        discovery.stop()
        streams.stop()
        link.stop()


def device_access(req:Request):
    # Check parsed route parameters, including files and live controls.
    path=req.path_params
    if "pid" in path and req.url.path.startswith("/api/printers/"):
        with database() as db:
            if not db.execute("SELECT 1 FROM printers WHERE id=? AND owner=?",
                              (path["pid"],req.state.user["id"])).fetchone():
                raise HTTPException(404,"Drucker nicht gefunden.")
    if "device" in path:
        with database() as db:
            if not db.execute("SELECT 1 FROM scales WHERE device=? AND owner=?",
                              (path["device"],req.state.user["id"])).fetchone():
                raise HTTPException(404,"Waage nicht gefunden.")


app = FastAPI(dependencies=[Depends(device_access)],version=VERSION, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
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
        req.state.user=await run_in_threadpool(session_user,req)
        if not req.state.user:
            return Response(status_code=401)
        path=req.url.path.rstrip("/")
        account_id.set(req.state.user["id"])
        if req.headers.get("x-account",str(account_id.get()))!=str(account_id.get()):
            return Response(status_code=401)
        if not req.state.user["admin"] and (path.startswith("/api/admin/")):
            return JSONResponse({"detail":"Administratorrechte erforderlich."},403)
    res = await call_next(req)
    res.headers["Cache-Control"] = "no-store"
    res.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
    return res


@app.get("/")
def index():
    return FileResponse("static/index.html")


@app.get("/api/android.apk")
def android_package():
    apk = Path(__file__).with_name("Spulenwerk-NFC-1.4.0.apk")
    if not apk.is_file():
        raise HTTPException(404,"Android-App fehlt im Serverpaket.")
    return FileResponse(apk,filename=apk.name,media_type="application/vnd.android.package-archive",
                        headers={"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"})


@app.get("/health")
def health():
    return {"ok": True, "version": VERSION}


@app.get("/api/auth")
def status(req: Request,res: Response):
    now=int(time.time())
    with database(True) as db:
        db.execute("DELETE FROM browser_sessions WHERE expires<=?",(now,))
        logged=db.execute("UPDATE browser_sessions SET expires=? WHERE token=?",
                          (now+SESSION_SECONDS,session_id(req))).rowcount>0
        user=db.execute("""SELECT a.id,a.username,a.admin FROM account a JOIN browser_sessions s
                           ON a.id=s.user_id WHERE s.token=? AND a.enabled=1""",(session_id(req),)).fetchone()
        if logged and user:
            set_session_cookie(req,res,req.cookies["sid"])
        _,until=login_limit(db,client_ip(req),now)
        return dict(version=VERSION,setup=not db.execute("SELECT 1 FROM account").fetchone(),
                    logged=bool(user),user=dict(user) if user else None,blocked_until=until)


class Login(BaseModel):
    username: str = Field(default="admin",min_length=1,max_length=64)
    password: str = Field(max_length=256)
    setup: bool


@app.post("/api/auth")
def login(data: Login,req: Request,res: Response):
    ip=client_ip(req)
    with database(True) as db:
        now=int(time.time())
        failures,until=login_limit(db,ip,now)
        if until:
            log_access(db,ip,"Anmeldeversuch während der IP-Sperre abgewiesen.")
            return JSONResponse(dict(detail="IP-Adresse gesperrt.",blocked_until=until),429,
                                headers={"Retry-After":str(until-now)})
        username=data.username.strip()
        if data.setup != (db.execute("SELECT 1 FROM account").fetchone() is None):
            raise HTTPException(409,"Bitte Seite neu laden.")
        if data.setup and (len(data.password)<10 or not username or not username.isprintable()):
            raise HTTPException(422,"Benutzername und mindestens 10 Passwortzeichen erforderlich.")
        row=db.execute("SELECT * FROM account WHERE normalized=?",(username.casefold(),)).fetchone()
        salt=row["salt"] if row else secrets.token_bytes(16)
        digest=hashlib.pbkdf2_hmac("sha256",data.password.encode(),salt,600000)
        if not data.setup and (not row or not row["enabled"] or not secrets.compare_digest(row["digest"],digest)):
            failures+=1
            until=now+LOCK_SECONDS if failures>=5 else 0
            db.execute("INSERT OR REPLACE INTO login_attempts VALUES(?,?,?)",(ip,failures,until))
            msg=f"Anmeldedaten ungültig ({failures}/5)."
            if until:
                msg+=" IP-Adresse für zwei Stunden gesperrt."
            log_access(db,ip,msg+(" Konto "+row["username"] if row else " Unbekanntes Konto."))
            return JSONResponse(dict(detail=msg,blocked_until=until),429 if until else 401,
                                headers={"Retry-After":str(LOCK_SECONDS)} if until else {})
        if data.setup:
            db.execute("INSERT INTO account(username,normalized,salt,digest,admin) VALUES(?,?,?,?,1)",
                       (username,username.casefold(),salt,digest))
            row=db.execute("SELECT * FROM account WHERE normalized=?",(username.casefold(),)).fetchone()
        db.execute("DELETE FROM login_attempts WHERE ip=?",(ip,))
        db.execute("DELETE FROM browser_sessions WHERE token=? OR expires<=?",(session_id(req),now))
        sid=secrets.token_urlsafe(32)
        db.execute("INSERT INTO browser_sessions VALUES(?,?,?)",
                   (hashlib.sha256(sid.encode()).hexdigest(),now+SESSION_SECONDS,row["id"]))
        log_access(db,ip,("Zugang eingerichtet." if data.setup else "Anmeldung erfolgreich.")+" Konto "+row["username"])
    set_session_cookie(req,res,sid)
    return True


class UserEdit(BaseModel):
    username: str=Field(min_length=1,max_length=64)
    password: str=Field(default="",max_length=256)
    admin: bool=False
    enabled: bool=True


def require_admin(db,req):
    actor=db.execute("""SELECT a.* FROM account a JOIN browser_sessions s ON a.id=s.user_id
                        WHERE s.token=? AND s.expires>? AND a.admin=1 AND a.enabled=1""",
                     (session_id(req),time.time())).fetchone()
    if not actor:
        raise HTTPException(403,"Administratorrechte erforderlich.")
    return actor


def hms_code(raw):
    digits=re.sub(r"[ -]","",raw.upper().removeprefix("HMS").strip())
    if not re.fullmatch(r"[0-9A-F]{8}(?:[0-9A-F]{8})?",digits):
        return None
    return digits[:8]+"-"+digits[8:] if len(digits)==16 else digits


class HmsRule(BaseModel):
    code:str=Field(max_length=40)
    silent:bool
    comment:str=Field(default="",max_length=160)


@app.get("/api/admin/hms")
def list_hms_rules(req:Request):
    with database() as db:
        user=require_admin(db,req)
        codes={printer_watch.STUDIO_HMS}
        for row in db.execute("SELECT hms_state FROM printers WHERE owner=?",(user["id"],)):
            codes.update(json.loads(row[0]))
        for row in db.execute("""SELECT DISTINCT key FROM notification_history
                              WHERE owner=? AND dismissed=0 AND key LIKE 'hms-%'""",(user["id"],)):
            codes.add(row[0].split("-",2)[-1])
        rules=[dict(r) for r in db.execute("SELECT * FROM hms_rules ORDER BY code")]
        return dict(rules=rules,known=sorted({hms_code(c) for c in codes if hms_code(c)}))


@app.post("/api/admin/hms")
def save_hms_rule(data:HmsRule,req:Request):
    code=hms_code(data.code)
    if not code:
        raise HTTPException(422,"Bitte 8 oder 16 hexadezimale Stellen eingeben, z. B. 05000500-00010031.")
    with database(True) as db:
        require_admin(db,req)
        db.execute("""INSERT INTO hms_rules(code,silent,comment) VALUES(?,?,?)
                   ON CONFLICT(code) DO UPDATE SET silent=excluded.silent,comment=excluded.comment""",
                   (code,data.silent," ".join(data.comment.split())))
        # Rules are global; refresh all owners when classification changes.
        db.execute("UPDATE stock_revision SET token=lower(hex(randomblob(16)))")
    return dict(code=code)


@app.delete("/api/admin/hms/{code}")
def delete_hms_rule(code:str,req:Request):
    with database(True) as db:
        require_admin(db,req)
        if not db.execute("DELETE FROM hms_rules WHERE code=?",(hms_code(code),)).rowcount:
            raise HTTPException(404,"HMS-Regel nicht gefunden.")
        db.execute("UPDATE stock_revision SET token=lower(hex(randomblob(16)))")
    return True


def hms_rules(db):
    return {r["code"]:r for r in db.execute("SELECT * FROM hms_rules")}


def hms_notice(raw,rules):
    code=hms_code(raw) or raw
    rule=rules.get(code)
    label="HMS-Meldung" if code=="unknown" else "HMS "+code
    comment=rule["comment"] if rule else ""
    if not comment and code==printer_watch.STUDIO_HMS:
        comment="Möglicher Versionskonflikt mit Bambu Studio/Suite. Details am Drucker prüfen"
    return dict(text=label+(" · "+comment if comment else " am Drucker prüfen"),
                silent=bool(rule and rule["silent"]))


@app.get("/api/admin/users")
def list_users(req:Request):
    with database() as db:
        require_admin(db,req)
        return [dict(row) for row in db.execute("SELECT id,username,admin,enabled FROM account ORDER BY normalized")]


@app.post("/api/admin/users")
def add_user(data:UserEdit,req:Request):
    return save_user(data,req,None)


@app.put("/api/admin/users/{uid}")
def edit_user(uid:int,data:UserEdit,req:Request):
    return save_user(data,req,uid)


def save_user(data,req,uid):
    name=data.username.strip()
    if not name or not name.isprintable():
        raise HTTPException(422,"Gültigen Benutzernamen eingeben.")
    if (uid is None or data.password) and len(data.password)<10:
        raise HTTPException(422,"Mindestens 10 Passwortzeichen erforderlich.")
    with database(True) as db:
        actor=require_admin(db,req)
        if uid==actor["id"]:
            raise HTTPException(409,"Das eigene Konto bleibt aktiv. Passwort über das Menü ändern.")
        old=db.execute("SELECT * FROM account WHERE id=?",(uid,)).fetchone()
        if old and (data.password or name!=old["username"]):
            raise HTTPException(403,"Nur das eigene Konto darf Anmeldedaten ändern.")
        if uid is not None and not old:
            raise HTTPException(404,"Konto nicht gefunden.")
        if db.execute("SELECT 1 FROM account WHERE normalized=? AND id IS NOT ?",(name.casefold(),uid)).fetchone():
            raise HTTPException(409,"Benutzername bereits vergeben.")
        salt=secrets.token_bytes(16) if data.password else old["salt"]
        digest=hashlib.pbkdf2_hmac("sha256",data.password.encode(),salt,600000) if data.password else old["digest"]
        values=(name,name.casefold(),salt,digest,data.admin,data.enabled)
        if old:
            db.execute("UPDATE account SET username=?,normalized=?,salt=?,digest=?,admin=?,enabled=? WHERE id=?",values+(uid,))
            db.execute("DELETE FROM browser_sessions WHERE user_id=?",(uid,))
        else:
            uid=db.execute("INSERT INTO account(username,normalized,salt,digest,admin,enabled) VALUES(?,?,?,?,?,?)",values).lastrowid
        log_access(db,client_ip(req),actor["username"]+(" änderte " if old else " erstellte ")+"Konto "+name+".")
        return dict(id=uid)


@app.delete("/api/admin/users/{uid}")
def remove_user(uid:int,req:Request):
    with database(True) as db:
        actor=require_admin(db,req)
        if uid==actor["id"]:
            raise HTTPException(409,"Eigenes Konto kann nicht gelöscht werden.")
        user=db.execute("SELECT username FROM account WHERE id=?",(uid,)).fetchone()
        if not user:
            raise HTTPException(404,"Konto nicht gefunden.")
        if db.execute("SELECT 1 FROM printers WHERE owner=? UNION ALL SELECT 1 FROM scales WHERE owner=? UNION ALL SELECT 1 FROM terminals WHERE owner=?",(uid,uid,uid)).fetchone():
            raise HTTPException(409,"Zuerst die Drucker, Waagen und Terminals in diesem Konto entfernen oder das Konto deaktivieren.")
        if db.execute("SELECT 1 FROM rolls WHERE owner=?",(uid,)).fetchone():
            raise HTTPException(409,"Konto enthält noch Spulen. Bei Bedarf deaktivieren.")
        for table in ("products","spool_types","scale_previous","events","stock_revision"):
            db.execute(f"DELETE FROM {table} WHERE owner=?",(uid,))
        db.execute("DELETE FROM scale_catalog WHERE id=?",(uid,))
        db.execute("DELETE FROM account WHERE id=?",(uid,))
        log_access(db,client_ip(req),actor["username"]+" löschte Konto "+user[0]+".")
    return True


class ChangePassword(BaseModel):
    current: str=Field(max_length=256)
    username: str|None=Field(default=None,min_length=1,max_length=64)
    password: str=Field(default="",max_length=256)


@app.post("/api/password")
def change_password(data:ChangePassword,req:Request,res:Response):
    with database(True) as db:
        user=db.execute("""SELECT a.* FROM account a JOIN browser_sessions s ON s.user_id=a.id
                           WHERE s.token=? AND s.expires>? AND a.enabled=1""",(session_id(req),time.time())).fetchone()
        if not user or not secrets.compare_digest(user["digest"],hashlib.pbkdf2_hmac(
                "sha256",data.current.encode(),user["salt"],600000)):
            raise HTTPException(403,"Aktuelles Passwort stimmt nicht.")
        name=data.username.strip() if data.username is not None else user["username"]
        if not name or not name.isprintable():
            raise HTTPException(422,"Gültigen Benutzernamen eingeben.")
        if db.execute("SELECT 1 FROM account WHERE normalized=? AND id<>?",(name.casefold(),user["id"])).fetchone():
            raise HTTPException(409,"Benutzername bereits vergeben.")
        if data.password:
            if len(data.password)<10:
                raise HTTPException(422,"Mindestens 10 Passwortzeichen erforderlich.")
            salt=secrets.token_bytes(16)
            digest=hashlib.pbkdf2_hmac("sha256",data.password.encode(),salt,600000)
            db.execute("UPDATE account SET salt=?,digest=? WHERE id=?",(salt,digest,user["id"]))
        elif name==user["username"]:
            raise HTTPException(422,"Benutzernamen ändern oder neues Passwort eingeben.")
        db.execute("UPDATE account SET username=?,normalized=? WHERE id=?",(name,name.casefold(),user["id"]))
        db.execute("DELETE FROM browser_sessions WHERE user_id=?",(user["id"],))
        log_access(db,client_ip(req),"Anmeldedaten geändert. Konto "+name)
    res.delete_cookie("sid")
    return True


@app.get("/api/admin/access")
def access_log():
    with database() as db:
        return dict(entries=[dict(row) for row in db.execute(
            "SELECT stamp,ip,description FROM access_log ORDER BY id DESC LIMIT 2000")],
            blocked=[dict(row) for row in db.execute(
            "SELECT ip,blocked_until FROM login_attempts WHERE blocked_until>? ORDER BY blocked_until DESC",
            (time.time(),))])


@app.post("/api/logout")
def logout(req: Request,res: Response):
    with database(True) as db:
        db.execute("DELETE FROM browser_sessions WHERE token=?",(session_id(req),))
        log_access(db,client_ip(req),"Abgemeldet. Konto "+req.state.user["username"])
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
    if db.execute("SELECT 1 FROM scales WHERE owner=current_owner() LIMIT 1").fetchone():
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
        if db.execute("SELECT 1 FROM spool_types WHERE owner=current_owner() AND normalized=? AND id IS NOT ?",(key,sid)).fetchone():
            raise HTTPException(409,"Dieser Spulentyp existiert bereits.")
        if sid is None:
            sid=db.execute("INSERT INTO spool_types(name,normalized,tare) VALUES(?,?,?)",
                           (data.name,key,data.tare)).lastrowid
        else:
            old=db.execute("SELECT * FROM spool_types WHERE owner=current_owner() AND id=? AND version=?",(sid,data.version)).fetchone()
            if not old:
                raise HTTPException(409,"Spulentyp wurde bereits geändert. Bitte erneut öffnen.")
            db.execute("UPDATE spool_types SET name=?,normalized=?,tare=?,version=version+1 WHERE id=?",
                       (data.name,key,data.tare,sid))
            db.execute("""UPDATE rolls SET spool=?,tare=CASE WHEN tare=? OR tare IS NULL THEN ? ELSE tare END,
                          version=version+1 WHERE owner=current_owner() AND spool=?""",(data.name,old["tare"],data.tare,old["name"]))
        check_scale_capacity(db)
    return {"id":sid}


@app.delete("/api/spools/{sid}")
def delete_spool(sid:int,version:int):
    with database(True) as db:
        old=db.execute("SELECT name FROM spool_types WHERE owner=current_owner() AND id=? AND version=?",(sid,version)).fetchone()
        if not old:
            raise HTTPException(409,"Spulentyp nicht mehr aktuell.")
        if db.execute("SELECT 1 FROM rolls WHERE owner=current_owner() AND spool=?", (old["name"],)).fetchone():
            raise HTTPException(409,"Der Spulentyp ist noch einer aktiven oder archivierten Rolle zugeordnet.")
        if db.execute("SELECT count(*) FROM spool_types WHERE owner=current_owner()").fetchone()[0]<=1:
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
        if not db.execute("UPDATE rolls SET version=version+1 WHERE owner=current_owner() AND id=? AND id NOT IN (SELECT roll FROM trash)",(rid,)).rowcount:
            raise HTTPException(404,"Spule nicht gefunden.")
        insert_photo(db,rid,pair)
    return {"id":rid}


@app.get("/api/rolls/{rid}/photos/{pid}")
def get_photo(rid:int,pid:int,small:bool=False):
    column = "preview" if small else "jpeg"
    with database() as db:
        row = db.execute(f"SELECT {column} FROM photos WHERE id=? AND roll=? AND roll IN (SELECT id FROM rolls WHERE owner=current_owner()) AND roll NOT IN (SELECT roll FROM trash)",(pid,rid)).fetchone()
        if not row:
            raise HTTPException(404,"Foto nicht gefunden.")
        return Response(row[0],media_type="image/jpeg")


@app.delete("/api/rolls/{rid}/photos/{pid}")
def delete_photo(rid:int,pid:int):
    with database(True) as db:
        if not db.execute("DELETE FROM photos WHERE id=? AND roll=? AND roll IN (SELECT id FROM rolls WHERE owner=current_owner()) AND roll NOT IN (SELECT roll FROM trash)",(pid,rid)).rowcount:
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
            spool=db.execute("SELECT name,tare FROM spool_types WHERE owner=current_owner() AND normalized=?",(key,)).fetchone()
            fields["spool"]=spool["name"]
            if fields["tare"] is None:
                fields["tare"]=spool["tare"]
        db.execute("INSERT OR IGNORE INTO products(maker,material,shade,color,diameter) VALUES(?,?,?,?,?)", product)
        fields["product"] = db.execute("SELECT id FROM products WHERE owner=current_owner() AND (maker,material,shade,color,diameter)=(?,?,?,?,?)", product).fetchone()[0]
        try:
            if rid is None:
                fields["id"] = scale_store.next_roll_id(db)
                cols = ",".join(fields)
                rid = db.execute(f"INSERT INTO rolls({cols}) VALUES({','.join(':'+k for k in fields)})", fields).lastrowid
                key = secrets.token_hex(16)
                db.execute("INSERT INTO events(id,kind,title,owner) VALUES(?,'Start','Anfangsbestand',current_owner())", (key,))
                record(db, key, rid, None, data.net)
            else:
                version = fields.pop("version")
                assignments = ",".join(f"{k}=:{k}" for k in fields)
                changed = db.execute(f"""UPDATE rolls SET {assignments},version=version+1 WHERE owner=current_owner() AND id=:rid AND version=:v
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
                        SELECT id,nfc,archived FROM rolls WHERE owner=current_owner() AND id=? AND version=?""",(rid,version))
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
                    WHERE owner=current_owner() AND id=? AND version=? AND archived!=? AND id NOT IN (SELECT roll FROM trash)""",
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
    item = db.execute("SELECT * FROM trash WHERE roll=? AND roll IN (SELECT id FROM rolls WHERE owner=current_owner())",(rid,)).fetchone()
    if not item:
        raise HTTPException(409,"Spule ist nicht mehr im Papierkorb.")
    tag = None if without_tag else item["tag"]
    if tag and db.execute("SELECT 1 FROM rolls WHERE owner=current_owner() AND nfc=?",(tag,)).fetchone():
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
    for key,raw in db.execute("SELECT id,payload FROM events WHERE owner=current_owner()").fetchall():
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
    if db.execute("SELECT token FROM stock_revision WHERE owner=current_owner()").fetchone()[0] != revision:
        raise HTTPException(409,"Bestand geändert. Bitte den Papierkorb erneut prüfen.")
    return {r["roll"]:r for r in db.execute("""SELECT t.roll,t.tag,r.version FROM trash t
               JOIN rolls r ON t.roll=r.id WHERE r.owner=current_owner() ORDER BY t.removed DESC,t.roll DESC""")}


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
    action: Literal["skip","close","resume","approve"]
    lines: list[Line] = Field(default_factory=list,max_length=32)


@app.post("/api/events/review")
def review_event(data: Review):
    with database(True) as db:
        if not db.execute("SELECT 1 FROM events WHERE id=? AND owner=?",(data.id,account_id.get())).fetchone():
            raise HTTPException(409,"Prüffall nicht verfügbar.")
        if data.action=="approve":
            case=db.execute("""SELECT * FROM events WHERE id=? AND kind='Druck'
                               AND issue IS NOT NULL AND resolved=0""",(data.id,)).fetchone()
            if not case:
                raise HTTPException(409,"Dieser Druck ist nicht mehr zur Prüfung offen.")
            if printer_usage(case["result"],data.lines,partial=True) is None:
                raise HTTPException(422,"Je Spule genau eine positive Verbrauchsmenge angeben.")
            event=Event(id=data.id,kind="Druck",title=case["title"],
                        result=case["result"],lines=data.lines)
            result=book_in_db(db,event,"Geprüft",reviewed=case)
            if result["issue"]:
                raise HTTPException(409,result["issue"])
            return True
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


def book_in_db(db,e,source=None,*,partial_observation=False,reviewed=None,owner=None):
    owner=owner or account_id.get()
    metadata={"partial_observation":True} if partial_observation else {}
    if reviewed:
        metadata["review_reason"]=reviewed["issue"]
        metadata["original_source"]=json.loads(reviewed["payload"]).get("source")
    payload = e.model_dump_json() if not source else json.dumps(dict(e.model_dump(),source=source,**metadata))
    old = db.execute("SELECT * FROM events WHERE id=?", (e.id,)).fetchone()
    if old and old["owner"]!=owner:
        raise HTTPException(409,"Ereignis-ID bereits vergeben.")
    if old and not reviewed:
        if old["payload"] != payload:
            raise HTTPException(409, "Ereignis-ID bereits anders verwendet.")
        return dict(issue=old["issue"], duplicate=True)
    if e.resolves and not db.execute("SELECT 1 FROM events WHERE id=? AND issue IS NOT NULL AND resolved=0 AND owner=?",
                                     (e.resolves,owner)).fetchone():
        raise HTTPException(409,"Prüffall bereits abgeschlossen. Keine Buchung durchgeführt.")
    if e.kind == "Waage" and not e.confirmed:
        raise HTTPException(400, "Wiegung bestätigen.")
    issue = None
    changes = []
    if e.kind == "Druck" and printer_usage(e.result, e.lines, partial=source in ("G-Code","AMS","Geprüft")) is None:
        issue = "Druck oder Zuordnung unklar. Verbrauch je Rolle prüfen."
    elif e.kind != "Druck" and len(e.lines) != 1:
        raise HTTPException(400, "Genau eine Rolle auswählen.")
    else:
        for line in e.lines:
            r = db.execute("SELECT * FROM rolls WHERE owner=current_owner() AND id=? AND archived=0", (line.roll,)).fetchone()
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
    if reviewed:
        if issue:
            return dict(issue=issue)
        db.execute("""UPDATE events SET payload=?,issue=NULL,resolved=1,review='approve'
                      WHERE id=?""",(payload,e.id))
    else:
        db.execute("INSERT INTO events(id,kind,title,result,payload,issue,owner) VALUES(?,?,?,?,?,?,?)",
                   (e.id, e.kind, e.title, e.result, payload, issue,owner))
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
        revision = db.execute("SELECT token FROM stock_revision WHERE owner=current_owner()").fetchone()[0]
        if since == revision:
            return Response(status_code=204)
        photos = {}
        for rid,pid in db.execute("SELECT roll,id FROM photos WHERE roll IN (SELECT id FROM rolls WHERE owner=current_owner()) ORDER BY id DESC"):
            photos.setdefault(rid,[]).append(pid)
        rolls = [dict(r,photos=photos.get(r["id"],[])) for r in db.execute(VIEW+" ORDER BY r.id DESC")]
        trash = [dict(r) for r in db.execute("""SELECT r.id,r.version,r.net,p.maker,p.material,p.shade,
                 t.tag,t.removed,t.archived,EXISTS(SELECT 1 FROM rolls WHERE owner=current_owner() AND nfc=t.tag) AS taken
                 FROM trash t JOIN rolls r ON r.id=t.roll JOIN products p ON p.id=r.product
                 WHERE r.owner=current_owner() ORDER BY t.removed DESC,r.id DESC""")]
        events = {r["id"]: dict(r, lines=[]) for r in db.execute("SELECT * FROM events WHERE owner=? ORDER BY rowid DESC",(account_id.get(),))}
        for r in db.execute("SELECT * FROM entries WHERE event IN (SELECT id FROM events WHERE owner=current_owner())"):
            if r["event"] in events:
                events[r["event"]]["lines"].append(dict(r))
        for event in events.values():
            event["payload"] = json.loads(event["payload"] or "{}")
        printers = [{**dict(p), "mapping":json.loads(p["mapping"]), "report":json.loads(p["report"] or "{}")} for p in db.execute(
            "SELECT id,name,model,firmware,feed,ip,serial,checked,report,error,monitor,mute_studio,mapping,map_version,active_job IS NOT NULL AS printing FROM printers WHERE owner=? ORDER BY name",(account_id.get(),))]
        return dict(revision=revision, inbox=inbox_summary(db), rolls=rolls, trash=trash, events=list(events.values()), printers=printers,
                    catalog=scale_store.choices(db))


def printer_cipher():
    path = DB.with_name("printer.key")
    if not path.exists():
        with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as f:
            f.write(Fernet.generate_key())
    return Fernet(path.read_bytes())


link = scales.Link(database,printer_cipher)


def live_cache(job):
    return DB.parent / ("live-"+job["id"]+".zip")


def finish_job(db,row,job,state,session,status,analysis=None):
    try:
        live_cache(job).unlink(missing_ok=True)
    except OSError:
        pass
    scale_store.set_owner(db,row["owner"])
    label=(row["name"]+" · "+(job["name"] or "Druck"))[:120]
    outcome={"FINISH":"Fertig","FAILED":"Fehler"}.get(status,"Abbruch")
    completed=status=="FINISH"
    lines,issue=printer_watch.usage(db,job,state,session,analysis,completed)
    if lines:
        partial=printer_watch.incomplete(job,session)
        source=("Slicer" if completed and not partial and job["settings"].get("grams")
                else "G-Code" if analysis and analysis.get("used") else "AMS")
        event=Event(id=job["id"],kind="Druck",title=label,lines=lines,result=outcome)
        db.execute("SAVEPOINT consumption")
        try:
            result=book_in_db(db,event,source,partial_observation=partial,owner=row["owner"])
            if result["issue"]:
                return dict(issue=result["issue"])
            return dict(source=source,amount=sum(line.amount for line in event.lines),
                        rolls=[dict(roll=line.roll,amount=line.amount) for line in event.lines])
        except HTTPException as error:
            db.execute("ROLLBACK TO consumption")
            issue=error.detail
        finally:
            db.execute("RELEASE consumption")
    if issue:
        proposal=printer_watch.review_proposal(job,analysis,completed)
        db.execute("""INSERT INTO events(id,kind,title,result,payload,issue,owner)
                     VALUES(?,'Druck',?,?,?,?,?)""",
                   (job["id"],label,outcome,json.dumps(proposal),issue,row["owner"]))
        return dict(issue=issue)


def track_print(profile,state,previous,session,analysis=None):
    status=state.get("gcode_state")
    active=status in ("RUNNING","PAUSE","PAUSED")
    if not active and status not in ("FINISH","FAILED","IDLE","CANCELLED","CANCELED"):
        return
    before=previous or {}
    if not analysis and all(before.get(k)==state.get(k) for k in ("gcode_state","subtask_id","subtask_name","gcode_file","current","slots","feed_conflict","current_fresh","stg_cur")) and bool(before.get("layer_num"))==bool(state.get("layer_num")):
        return
    with database(True) as db:
        row=db.execute("SELECT * FROM printers WHERE id=? AND monitor=1 AND revision=?",
                       (profile["id"],profile["revision"])).fetchone()
        if not row:
            return
        scale_store.set_owner(db,row["owner"])
        job=json.loads(row["active_job"] or "null")
        receipt=None
        if active:
            if job and job["task"] not in ("","0") and state.get("subtask_id") and job["task"]!=state["subtask_id"]:
                finish_job(db,row,job,state,session,"CANCELLED")
                job=None
            if not job:
                complete=status=="RUNNING" and before.get("gcode_state") in ("IDLE","PREPARE","FINISH","FAILED","CANCELLED","CANCELED")
                job=printer_watch.start_job(db,row,state,session,complete)
                if row["finished_id"]:
                    db.execute("UPDATE printers SET finished_id=NULL,finished_name=NULL,finished_at=NULL WHERE id=?",(row["id"],))
            profile["_live_cache"]=live_cache(job)
            profile["_resume"]=dict(task=job["task"],name=job["name"],file=job.get("file"),
                                    plan=job.get("plan") or {})
            printer_watch.observe(job,state,session)
            if analysis and analysis.get("rows") and analysis.get("done")==analysis.get("count"):
                job["plan"]=analysis
            state["refills"]=list(job.get("refills",[]))
        elif job:
            # Some printers clear the whole AMS list in the FINISH packet.
            # Only reuse a previous reading from this very same connection.
            if status=="FINISH" and not state.get("slots") and before.get("slots") and job["session"]==session:
                state=dict(state,slots=before["slots"])
            printer_watch.observe(job,state,session)
            plan=job.get("plan")
            if status=="FINISH" and not analysis and plan and compatible(plan.get("identity"),state) and (
                    not state.get("total_layer_num") or state["total_layer_num"]==plan["count"]):
                if not state.get("plate_path") or state["plate_path"]==plan.get("plate_path"):
                    analysis=plan
            receipt=finish_job(db,row,job,state,session,status,analysis)
            # Keep FINISH visible across short disconnects and subsequent IDLE packets.
            # Only a tracked job can complete, so repeated FINISH packets are harmless.
            if status=="FINISH":
                name=(job.get("name") or job.get("file") or "").split("?",1)[0].rsplit("/",1)[-1]
                db.execute("UPDATE printers SET finished_id=?,finished_name=?,finished_at=? WHERE id=?",
                           (job["id"],name[:120],int(time.time()),row["id"]))
            job=None
        encoded=json.dumps(job) if job else None
        if encoded!=row["active_job"]:
            db.execute("UPDATE printers SET active_job=? WHERE id=?",(encoded,row["id"]))
        return receipt


streams=printer_watch.Streams(database,printer_cipher,track_print)
discovery=printer_discovery.Discovery()


@app.post("/api/printers/discovery")
def start_printer_search():
    return available_printers(discovery.start())


def available_printers(status):
    with database() as db:
        others=db.execute("SELECT ip,serial FROM printers WHERE owner<>?",(account_id.get(),)).fetchall()
    status["devices"]=[p for p in status["devices"] if not any(
        p["ip"]==other["ip"] or p["serial"].upper()==other["serial"] for other in others)]
    return status


@app.get("/api/printers/discovery")
def found_printers():
    return available_printers(discovery.status())


def action_alerts(req):
    # Revalidate on every wait cycle without extending the login lifetime.
    user=session_user(req)
    if not user or user["id"]!=req.state.user["id"]:
        raise HTTPException(401,"Sitzung beendet.")
    uid=user["id"]
    with database() as db:
        cases=db.execute("""SELECT id,title FROM events WHERE owner=? AND issue IS NOT NULL
                            AND resolved=0 AND review<>'skip' ORDER BY rowid DESC""",(uid,)).fetchall()
        rules=hms_rules(db)
        devices=db.execute("""SELECT id,name,monitor,error,report,outage,hms_state,mute_studio,finished_id,finished_name,finished_at
                              FROM printers WHERE owner=? ORDER BY id""",(uid,)).fetchall()
    alerts=[]
    if cases:
        alerts.append(dict(key="reviews",target="reviews",title="Buchung prüfen" if len(cases)==1 else f"{len(cases)} Buchungen prüfen",
                           text=cases[0]["title"] or "Offene Prüffälle",revision=hashlib.sha256(json.dumps([r[0] for r in cases]).encode()).hexdigest()))
    with streams.lock:
        for device in devices:
            pid=device["id"]
            if device["finished_id"] and device["finished_at"]>time.time()-FINISH_NOTICE_SECONDS:
                alerts.append(dict(key=f"finished-{pid}",target=f"printer-{pid}",
                                   title="Druck fertig · "+device["name"],
                                   text=device["finished_name"] or "Druck erfolgreich abgeschlossen",
                                   revision=device["finished_id"]))
            live=streams.live.get(pid,{}) if device["monitor"] else {}
            report=live.get("report",{}) if device["monitor"] else json.loads(device["report"] or "{}")
            state=report.get("gcode_state")
            code=str(report.get("print_error",0))
            for hms,incident in json.loads(device["hms_state"]).items():
                if hms_code(hms)==printer_watch.STUDIO_HMS and device["mute_studio"]:
                    continue
                alerts.append(dict(key=f"hms-{pid}-{hms}",target=f"printer-{pid}",title=device["name"],
                                   revision=incident["id"],**hms_notice(hms,rules)))
            reason=None
            if device["outage"]:
                reason="Verbindung zum Drucker prüfen"
            elif state=="FAILED":
                reason="Druck fehlgeschlagen"
            elif code not in ("0","","None","0.0","False","0x00000000"):
                reason="Druckerfehler "+code
            elif state in ("PAUSE","PAUSED"):
                reason="Druck pausiert – Drucker prüfen"
            if reason:
                alerts.append(dict(key=f"connection-{pid}" if device["outage"] else f"printer-{pid}",target=f"printer-{pid}",title=device["name"],text=reason,
                                   revision=device["outage"] or str(report.get("subtask_id",""))))
    version=hashlib.sha256(json.dumps([uid,alerts],sort_keys=True).encode()).hexdigest()
    return dict(version=version,alerts=alerts)


# Classify history dynamically by the current HMS rule. The key prefix contains
# the printer ID; isolate the HMS code after that ID, not any other messages.
# This keeps silent incidents searchable without an unread bell badge.
SILENT_HMS_SQL = """EXISTS (SELECT 1 FROM hms_rules rule
    WHERE rule.silent=1 AND n.key LIKE 'hms-%'
    AND replace(rule.code,'-','') =
        replace(replace(upper(substr(n.key,instr(substr(n.key,5),'-')+5)),'-',''),' ',''))"""


def notice_scope(scope):
    if scope == "silent":
        return " AND " + SILENT_HMS_SQL
    if scope == "important":
        return " AND NOT " + SILENT_HMS_SQL
    return ""


def inbox_summary(db):
    where = " FROM notification_history n WHERE n.owner=current_owner() AND n.dismissed=0"
    count=db.execute("SELECT count(*)"+where+" AND n.unread=1"+notice_scope("important")).fetchone()[0]
    silent_count=db.execute("SELECT count(*)"+where+notice_scope("silent")).fetchone()[0]
    silent_unread=db.execute("SELECT count(*)"+where+" AND n.unread=1"+notice_scope("silent")).fetchone()[0]
    latest=db.execute("SELECT max(n.id)"+where).fetchone()[0]
    return dict(unread=count,latest=latest or 0,silent_count=silent_count,silent_unread=silent_unread)


def record_notifications(owner,alerts):
    # Log the outgoing snapshot once across long polls and multiple phones.
    incoming={item["key"]:item for item in alerts}
    with database(True) as db:
        active=db.execute("""SELECT id,key,title,text,revision,dismissed FROM notification_history
                             WHERE owner=? AND active=1""",(owner,)).fetchall()
        for row in active:
            item=incoming.get(row["key"])
            if item and row["revision"]==item["revision"] and (
                    row["key"].startswith(("connection-","finished-","hms-")) or
                    (row["title"],row["text"])==(item["title"],item["text"])):
                del incoming[row["key"]]
            elif row["dismissed"]:
                db.execute("DELETE FROM notification_history WHERE id=?",(row["id"],))
            else:
                db.execute("UPDATE notification_history SET active=0 WHERE id=?",(row["id"],))
        if incoming:
            db.executemany("""INSERT INTO notification_history(owner,key,target,title,text,revision)
                               VALUES(?,?,?,?,?,?)""",
                           [(owner,a["key"],a["target"],a["title"],a["text"],a["revision"]) for a in incoming.values()])
            db.execute("UPDATE stock_revision SET token=lower(hex(randomblob(16))) WHERE owner=?",(owner,))


@app.get("/api/notifications/history")
def notification_history(before:int|None=None,scope:Literal["all","important","silent"]="all"):
    with database() as db:
        rows=db.execute("""SELECT n.id,n.stamp,n.target,n.title,n.text,n.unread,n.key FROM notification_history n
                           WHERE n.owner=current_owner() AND n.dismissed=0 AND n.id<?"""
                        +notice_scope(scope)+" ORDER BY n.id DESC LIMIT 31",
                        (min(before,2**63-1) if before is not None else 2**63-1,)).fetchall()
        rules=hms_rules(db)
        items=[]
        for row in rows[:30]:
            item=dict(row)
            key=item.pop("key")
            if key.startswith("hms-"):
                item.update(hms_notice(key.split("-",2)[-1],rules))
            items.append(item)
        return dict(**inbox_summary(db),items=items,more=len(rows)>30)


@app.delete("/api/notifications/history")
def clear_notifications(through:int):
    # The confirmation only covers the snapshot the user has seen.
    if not 0<through<2**63:
        raise HTTPException(422,"Ungültige Meldungsnummer.")
    with database(True) as db:
        db.execute("DELETE FROM notification_history WHERE owner=current_owner() AND active=0 AND id<=?",(through,))
        db.execute("""UPDATE notification_history SET dismissed=1,unread=0
                      WHERE owner=current_owner() AND active=1 AND id<=?""",(through,))
        db.execute("UPDATE stock_revision SET token=lower(hex(randomblob(16))) WHERE owner=current_owner()")
        return inbox_summary(db)


@app.delete("/api/notifications/history/{notice_id}")
def delete_notice(notice_id:int):
    with database(True) as db:
        # Keep an active notice out of subsequent polls until its condition changes.
        row=db.execute("""SELECT active FROM notification_history
                          WHERE owner=current_owner() AND id=? AND dismissed=0""",(notice_id,)).fetchone()
        if not row:
            raise HTTPException(404,"Benachrichtigung nicht gefunden.")
        if row["active"]:
            db.execute("UPDATE notification_history SET dismissed=1,unread=0 WHERE id=?",(notice_id,))
        else:
            db.execute("DELETE FROM notification_history WHERE id=?",(notice_id,))
        db.execute("UPDATE stock_revision SET token=lower(hex(randomblob(16))) WHERE owner=current_owner()")
        return inbox_summary(db)


class ReadNotice(BaseModel):
    id:int=Field(gt=0,lt=2**63)
    through:bool=False
    scope:Literal["all","important","silent"]="all"


@app.post("/api/notifications/read")
def read_notice(data:ReadNotice):
    with database(True) as db:
        changed=db.execute("""UPDATE notification_history AS n SET unread=0 WHERE n.owner=current_owner()
                              AND n.unread=1 AND (n.id=? OR (? AND n.id<?))"""
                           +notice_scope(data.scope if data.through else "all"),(data.id,data.through,data.id))
        if changed.rowcount:
            db.execute("UPDATE stock_revision SET token=lower(hex(randomblob(16))) WHERE owner=current_owner()")
        return inbox_summary(db)


@app.get("/api/notifications")
async def notifications(req:Request,since:str="",silent_hms:bool=False):
    # The legacy silent_hms parameter is accepted but deliberately ignored.
    # No Android version may receive a muted HMS alert (including smartwatches
    # mirroring Android notifications). The complete history remains on the server.
    deadline=time.monotonic()+24
    last_snapshot=None
    while True:
        result=await run_in_threadpool(action_alerts,req)
        if result["version"]!=last_snapshot:
            await run_in_threadpool(record_notifications,req.state.user["id"],result["alerts"])
            last_snapshot=result["version"]
        visible=[item for item in result["alerts"] if not item.get("silent")]
        version=hashlib.sha256(json.dumps([req.state.user["id"],visible],sort_keys=True).encode()).hexdigest()
        if version!=since or time.monotonic()>=deadline:
            return dict(version=version,alerts=visible)
        if await req.is_disconnected():
            return Response(status_code=204)
        await asyncio.sleep(3)


@app.get("/api/mqtt-log")
def mqtt_messages(printer:int|None=None,before:int|None=None):
    with database() as db:
        return mqtt_log.entries(db,printer,before)


@app.get("/api/mqtt-log/{mid}")
def mqtt_message(mid:int):
    with database() as db:
        body=mqtt_log.body(db,mid)
        if body is None:
            raise HTTPException(404,"Nachricht nicht mehr verfügbar.")
        return dict(text=body)


@app.get("/api/printers/live")
def live_printers():
    with database() as db:
        ids={row[0] for row in db.execute("SELECT id FROM printers WHERE owner=?",(account_id.get(),))}
    return {pid:value for pid,value in streams.status().items() if pid in ids}


@app.get("/api/printers/{pid}/preview/{token}")
def printer_preview(pid:int,token:str):
    with streams.lock:
        monitor=streams.layers.get(pid)
        if monitor and streams.live.get(pid,{}).get("online"):
            with monitor.lock:
                if monitor.token==token and monitor.image:
                    return Response(monitor.image,media_type="image/png")
    raise HTTPException(404,"Keine aktuelle Druckvorschau.")


@app.get("/api/printers/{pid}/layer-image/{token}/{layer}")
def layer_image(pid:int,token:str,layer:int):
    with streams.lock:
        monitor=streams.layers.get(pid)
        if not monitor or not streams.live.get(pid,{}).get("online"):
            raise HTTPException(404,"Drucker offline.")
        with monitor.lock:
            plan=monitor.plan if monitor.token==token else None
    if plan and getattr(plan,"paths",None):
        image=plan.paths.render(layer,plan[1])
        if image:
            return Response(image,media_type="image/png")
    raise HTTPException(404,"Keine Layergrafik vorhanden.")


@app.post("/api/printers/{pid}/retry-file/{token}")
def retry_job_file(pid:int,token:str):
    with database() as db:
        profile=dict(get_printer(db,pid))
    with streams.lock:
        monitor=streams.layers.get(pid)
        if not monitor or not profile["fingerprint"] or not streams.live.get(pid,{}).get("online"):
            raise HTTPException(409,"Drucker nicht verbunden.")
        monitor.retry(token,profile,printer_cipher().decrypt(profile["secret"]).decode())
    return True


class PrinterFile(BaseModel):
    path:str=Field(min_length=1,max_length=1024)


@app.get("/api/printers/{pid}/files/{token}")
def listed_job_files(pid:int,token:str):
    with streams.lock:
        monitor=streams.layers.get(pid)
        if not monitor or not streams.live.get(pid,{}).get("online"):
            raise HTTPException(409,"Drucker nicht verbunden.")
        return monitor.file_choices(token)


@app.post("/api/printers/{pid}/files/{token}")
def select_job_file(pid:int,token:str,data:PrinterFile):
    with database() as db:
        profile=dict(get_printer(db,pid))
    with streams.lock:
        monitor=streams.layers.get(pid)
        if not monitor or not profile["fingerprint"] or not streams.live.get(pid,{}).get("online"):
            raise HTTPException(409,"Drucker nicht verbunden.")
        monitor.select_file(token,data.path,profile,printer_cipher().decrypt(profile["secret"]).decode())
    return True


@app.post("/api/printers/{pid}/job-file/{token}")
async def upload_job_file(pid:int,token:str,name:str,request:Request):
    if not re.fullmatch(r"[^/\\\x00-\x1f]{1,250}\.(?:3mf|gcode)",name,re.I):
        raise HTTPException(422,"Bitte eine geslicte 3MF- oder G-Code-Datei auswählen.")
    with streams.lock:
        monitor=streams.layers.get(pid)
        if not monitor or not streams.live.get(pid,{}).get("online"):
            raise HTTPException(409,"Drucker nicht verbunden.")
    monitor.check_upload(token)
    with tempfile.TemporaryFile() as file:
        size=0
        async for chunk in request.stream():
            size+=len(chunk)
            if size>256*1024**2:
                raise HTTPException(413,"Druckdatei größer als 256 MiB.")
            if chunk:
                await run_in_threadpool(file.write,chunk)
        await run_in_threadpool(monitor.import_file,token,name,file)
    return True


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
    if any(not db.execute("SELECT 1 FROM rolls WHERE owner=current_owner() AND id=? AND archived=0",(rid,)).fetchone()
           for rid in ids):
        raise HTTPException(409,"Eine Spule ist nicht mehr aktiv.")
    for other in db.execute("SELECT name,mapping,owner FROM printers WHERE id<>?",(pid,)):
        if ids.intersection(json.loads(other["mapping"]).get("slots",{}).values()):
            if other["owner"]!=account_id.get():
                raise HTTPException(409,"Diese Spule ist bereits an einem anderen Drucker eingelegt.")
            raise HTTPException(409,f'Bitte zuerst die Zuordnung bei {other["name"]} lösen.')
    return row


class SlotChange(BaseModel):
    revision:int
    slot:str
    roll:int|None=Field(...,gt=0,lt=2**63)
    nfc:str|None=Field(None,min_length=1,max_length=120)


@app.put("/api/printers/{pid}/slot")
def change_slot(pid:int,data:SlotChange):
    return assign_slot(pid,data)


def assign_slot(pid,data,terminal=None,expected=None):
    key=data.slot
    if not re.fullmatch(SLOT_PATTERN,key):
        raise HTTPException(422,"Ungültiges Fach.")
    report=streams.status().get(pid,{}).get("report",{})
    live=report.get("slots",{})
    with database(True) as db:
        if terminal:
            check_terminal(db,terminal)
            p=db.execute("SELECT * FROM printers WHERE id=? AND owner=current_owner()",(pid,)).fetchone()
            if not p or key not in terminal_slots(p,live):
                raise HTTPException(409,"Drucker oder Fach nicht verfügbar.")
            if terminal_printing(p,report):
                raise HTTPException(409,"Zuordnung während des Drucks gesperrt.")
        rid=data.roll
        if data.nfc is not None:
            if rid is not None:
                raise HTTPException(422,"Entweder Spulennummer oder NFC-Kennung angeben.")
            found=db.execute("SELECT id FROM rolls WHERE owner=current_owner() AND nfc=? AND archived=0",(data.nfc,)).fetchone()
            if not found:
                raise HTTPException(404,"Keine aktive Spule für diesen NFC-Tag. Bitte einen anderen Tag scannen.")
            rid=found["id"]
        clearing=terminal is not None and data.nfc is None and rid is None
        if clearing:
            if not expected or json.loads(p["mapping"]).get("slots",{}).get(key)!=expected:
                raise HTTPException(409,"Belegung geaendert. Bitte neu laden.")
        elif terminal and expected!=rid:
            raise HTTPException(409,"Tag wurde inzwischen geändert.")
        row=check_assignment(db,pid,data.revision,{rid} if rid else set())
        settings=json.loads(row["mapping"])
        slots=settings.setdefault("slots",{})
        tags=settings.setdefault("tags",{})
        affected={key} if clearing else {key}|{k for k,assigned in slots.items() if assigned==rid}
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
    if clearing:return {"cleared":expected,"slot":key}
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


@app.get("/api/scales")
def scale_list():
    return link.status(account_id.get())


@app.post("/api/scales/discover")
def scale_discover():
    return link.discover(account_id.get())


@app.post("/api/scales/approve")
def scale_approve(data:scales.Approval):
    return link.approve(data,account_id.get())



@app.get("/api/terminals")
def terminal_list():
    return link.status(account_id.get(),ams=True)


@app.post("/api/terminals/discover")
def terminal_discover():
    return link.discover(account_id.get(),ams=True)


@app.post("/api/terminals/approve")
def terminal_approve(data:scales.Approval):
    return link.approve(data,account_id.get(),ams=True)


@app.put("/api/terminals/{terminal}/label")
def terminal_label(terminal:str,data:scales.Label):
    with database(True) as db:
        if not db.execute("UPDATE terminals SET label=? WHERE device=? AND owner=current_owner()",
                          (data.name.strip(),terminal)).rowcount:
            raise HTTPException(404,"Terminal nicht gefunden.")
    return True


@app.delete("/api/terminals/{terminal}")
def terminal_revoke(terminal:str):
    with database(True) as db:
        if not db.execute("DELETE FROM terminals WHERE device=? AND owner=current_owner()",(terminal,)).rowcount:
            raise HTTPException(404,"Terminal nicht gefunden.")
    return True


app.get("/api/scales/{device}/control")(link.controls.details)
app.post("/api/scales/{device}/control")(link.controls.submit)
app.put("/api/scales/{device}/label")(link.controls.label)
class ScaleAms(BaseModel):
    enabled: bool = Field(strict=True)


@app.put("/api/scales/{device}/ams")
def scale_ams(device:str,data:ScaleAms):
    with database(True) as db:
        if not db.execute("UPDATE scales SET ams_enabled=? WHERE device=? AND owner=current_owner()",
                          (int(data.enabled),device)).rowcount:
            raise HTTPException(404,"Waage nicht gefunden.")
    return True


@app.delete("/api/scales/{device}")
def remove_scale(device:str):
    with database(True) as db:
        if not db.execute("DELETE FROM scales WHERE device=? AND owner=current_owner()",(device,)).rowcount:
            raise HTTPException(404,"Waage nicht gefunden.")
    link.controls.forget(device)
    return True


def get_printer(db, pid):
    row = db.execute("SELECT * FROM printers WHERE id=?", (pid,)).fetchone()
    if not row:
        raise HTTPException(404, "Drucker nicht gefunden.")
    return row


class StudioMute(BaseModel):
    muted:bool


@app.post("/api/printers/{pid}/studio-mute")
def mute_studio_notice(pid:int,data:StudioMute):
    with database(True) as db:
        changed=db.execute("UPDATE printers SET mute_studio=? WHERE id=? AND owner=current_owner()",
                           (data.muted,pid))
        if not changed.rowcount:
            raise HTTPException(404,"Drucker nicht gefunden.")
        db.execute("UPDATE stock_revision SET token=lower(hex(randomblob(16))) WHERE owner=current_owner()")
    return dict(muted=data.muted)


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
        report, pin = bambu.read_status(row["ip"], row["serial"], code, pin, log_message=mqtt_log.recorder(database,pid))
    except bambu.ConnectionFailure as exc:
        error = str(exc)
    with database(True) as db:
        outage=row["outage"]
        if error and not outage:
            outage=secrets.token_hex(12)
        elif report.get("received"):
            outage=None
        previous=row["ams_cache"] or printer_watch.ams_cache(json.loads(row["report"] or "{}"))
        cached=printer_watch.ams_cache(report,previous)
        hms=printer_watch.hms_update(row["hms_state"],report.get("hms_codes"))
        changed = db.execute("""UPDATE printers SET checked=CURRENT_TIMESTAMP, error=?, report=?,
            fingerprint=?,outage=?,ams_cache=?,hms_state=?, revision=revision+1 WHERE id=? AND revision=?""",
            (error, json.dumps(report), pin, outage, cached, hms, pid, row["revision"]))
        if not changed.rowcount:
            raise HTTPException(409, "Konfiguration geändert. Bitte neu laden.")
    return dict(id=pid, error=error, report=report)


@app.post("/api/printers/identify")
def identify_printer(address: bambu.PrinterAddress):
    with database() as db:
        if db.execute("SELECT 1 FROM printers WHERE ip=? AND owner<>?",(str(address.ip),account_id.get())).fetchone():
            raise HTTPException(409,"Drucker nicht verfügbar.")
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
                pid = db.execute("""INSERT INTO printers(name,model,firmware,feed,ip,serial,secret,monitor,fingerprint,owner)
                    VALUES(?,?,?,?,?,?,?,?,?,?)""", (*values,data.detected_pin,account_id.get())).lastrowid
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
        copy=sqlite3.connect(":memory:")
        try:
            db.backup(copy)
            # Remove unrelated rows including their blobs, then rebuild the file
            # so no deleted data survives on free pages in a personal backup.
            uid=account_id.get()
            copy.execute("PRAGMA secure_delete=ON")
            for table in ("browser_sessions","login_attempts","access_log","mqtt_log","hms_rules"):
                copy.execute(f"DELETE FROM {table}")
            for table in ("entries","trash","photos"):
                copy.execute(f"DELETE FROM {table} WHERE roll NOT IN (SELECT id FROM rolls WHERE owner=?)",(uid,))
            for table in ("products","rolls","spool_types","events","printers","scales","terminals","notification_history","scale_previous","stock_revision"):
                copy.execute(f"DELETE FROM {table} WHERE owner IS NOT ?",(uid,))
            for table in ("scale_catalog","account"):
                copy.execute(f"DELETE FROM {table} WHERE id<>?",(uid,))
            copy.commit()
            copy.execute("VACUUM")
            if copy.execute("PRAGMA foreign_key_check").fetchone():
                raise HTTPException(409,"Persönliche Sicherung unvollständig.")
            data=copy.serialize()
        finally:
            copy.close()
    return Response(data, media_type="application/octet-stream",
                    headers={"Content-Disposition":"attachment; filename=bestand.sqlite"})

# Separate device routes. Authentication is the identity from the PSK handshake.
def terminal_owner(db,device):
    # The TLS identity selects exactly one credential. Recheck access in the
    # transaction that reads or changes a slot, including account disablement.
    table=scales.device_table(device)
    permission=" AND s.ams_enabled=1" if table=="scales" else ""
    return db.execute(f"""SELECT s.owner FROM {table} s JOIN account a ON a.id=s.owner
                          WHERE s.device=? AND a.enabled=1{permission}""",(device,)).fetchone()


def check_terminal(db,device):
    owner=terminal_owner(db,device)
    if not owner or owner[0]!=account_id.get():
        raise HTTPException(403,"Kopplung ungültig.")


def terminal_printing(p,report):
    if not p["monitor"]:
        report=json.loads(p["report"] or "{}")
    return bool(p["active_job"]) or report.get("gcode_state") in ("PREPARE","RUNNING","PAUSE","PAUSED")


def terminal_slots(p,live):
    reported=live if p["monitor"] else json.loads(p["report"] or "{}").get("slots",{})
    assigned=json.loads(p["mapping"]).get("slots",{})
    cached=json.loads(p["ams_cache"] or "{}")
    known={k for k in reported if ":" in k} or {k for k in cached if ":" in k}
    units={int(k.split(":")[0]) for k in (known or set(assigned))
           if ":" in k and re.fullmatch(SLOT_PATTERN,k)}
    if not known and p["feed"]=="AMS HT" and not any(u>=128 for u in units):
        units.add(128)
    if not units and p["feed"]!="Extern":
        units.add(0)
    keys=[f"{u}:{i}" for u in sorted(units) for i in range(1 if u>=128 else 4)]
    # The terminal puts external feeds on their own page after the AMS units.
    external=(set(reported)|set(assigned)|set(cached)) & {"ext0","ext1"}
    if p["feed"] in ("Extern","Kombiniert"):
        external.add("ext0")
    if re.search(r"(?:^|\s)H2C$",p["model"].strip(),re.I):
        external.update(("ext0","ext1"))
    return keys+sorted(external)


def terminal_printer(p,live,stock):
    report=(live.get("report",{}) if p["monitor"] else json.loads(p["report"] or "{}"))
    online=bool(live.get("online")) if p["monitor"] else bool(report.get("received") and not p["error"])
    trays=report.get("slots",{})
    keys=terminal_slots(p,trays)
    assigned=json.loads(p["mapping"]).get("slots",{})
    slots={key:assigned[key] for key in keys if assigned.get(key) in stock}
    state=report.get("gcode_state")
    usage=live.get("consumption") or {}
    used={}
    # The layer monitor has already split automatic refills between the slots.
    if online and p["monitor"] and p["active_job"] and state in ("RUNNING","PAUSE","PAUSED") and not usage.get("finished"):
        rows=usage.get("slotRows")
        for item in (rows if rows is not None else usage.get("rows") or []):
            key,amount=item.get("slot"),item.get("used")
            if key in slots and type(amount) is int and amount>=0:
                used[key]=used.get(key,0)+amount
    cached=json.loads(p["ams_cache"] or "{}")
    colors,amounts={},{}
    for key in keys:
        roll=stock.get(slots.get(key),{})
        color=trays.get(key,{}).get("color") or roll.get("color") or cached.get(key)
        if color and re.fullmatch("#[0-9a-fA-F]{6}",color):
            colors[key]=color
        if key in slots:
            net=roll["net"]
            amounts[key]=dict(used=used.get(key),remaining=None if net is None else max(0,net-used.get(key,0)))
    return dict(id=p["id"],name=p["name"],model=p["model"],map_version=p["map_version"],
                printing=int(terminal_printing(p,report)),offline=not online,online=online,
                gcode_state=state,keys=keys,mapping=dict(slots=slots),colors=colors,amounts=amounts,
                can_clear=True,details={k:stock[rid] for k,rid in slots.items()})


def terminal_request(device,path,data):
    if not device.startswith(("ams-","waage-")) or not isinstance(data,dict):
        raise HTTPException(403)
    with database() as db:
        row=terminal_owner(db,device)
        if not row:
            raise HTTPException(403)
    token=account_id.set(row[0])
    try:
        nfc=data.get("nfc")
        overview=path=="/v1/ams/lookup" and data.get("overview") is True and "nfc" not in data
        if path=="/v1/ams/slot" and "clear" in data:
            if (set(data)!={"clear","printer","slot","revision","expected"} or data["clear"] is not True
                or any(type(data[k])!=int or not 0<data[k]<2**63 for k in ("printer","expected"))
                or type(data["revision"])!=int or not 0<=data["revision"]<2**63
                or not isinstance(data["slot"],str)):
                raise HTTPException(422,"Ungueltige Freigabe.")
            change=SlotChange(slot=data["slot"],revision=data["revision"],roll=None)
            return assign_slot(data["printer"],change,device,data["expected"])
        if not overview and (not isinstance(nfc,str) or not 1<=len(nfc)<=120):
            raise HTTPException(422,"Tag fehlt.")
        if path=="/v1/ams/slot":
            pid=data["printer"]
            if type(pid)!=int or not 0<pid<2**63 or type(data["expected"])!=int:
                raise HTTPException(422)
            change=SlotChange(slot=data["slot"],revision=data["revision"],roll=None,nfc=nfc)
            return assign_slot(pid,change,device,data["expected"])
        if path!="/v1/ams/lookup":
            raise HTTPException(404)
        with database() as db:
            check_terminal(db,device)
            roll=None
            if not overview:
                found=db.execute("""SELECT r.id,p.maker,p.material,p.shade,p.color,p.diameter,r.net
                    FROM rolls r JOIN products p ON p.id=r.product AND p.owner=r.owner
                    WHERE r.owner=current_owner() AND r.nfc=? AND r.archived=0
                    AND NOT EXISTS(SELECT 1 FROM trash WHERE roll=r.id)""",(nfc,)).fetchone()
                if not found:
                    raise HTTPException(404,"Keine aktive Spule für diesen Tag.")
                roll=dict(found)
            printers=db.execute("""SELECT id,name,model,monitor,report,error,feed,mapping,map_version,
                                    active_job IS NOT NULL AS active_job,ams_cache FROM printers
                                    WHERE owner=current_owner() ORDER BY name,id""").fetchall()
            live=streams.status([p["id"] for p in printers if p["monitor"]])
            ids={rid for p in printers for rid in json.loads(p["mapping"]).get("slots",{}).values()}
            stock={r["id"]:dict(r) for r in db.execute("""SELECT r.id,r.net,p.color,p.maker,p.material,p.shade,p.diameter FROM rolls r
                     JOIN products p ON p.id=r.product AND p.owner=r.owner
                     WHERE r.owner=current_owner() AND r.id IN (SELECT value FROM json_each(?))
                     AND r.archived=0 AND NOT EXISTS(SELECT 1 FROM trash WHERE roll=r.id)""",(json.dumps(list(ids)),))}
        return dict(roll=roll,printers=[terminal_printer(p,live.get(p["id"],{}),stock) for p in printers])
    finally:
        account_id.reset(token)


link.ams=terminal_request
