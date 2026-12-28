"""Abgleich der NFC-Rollen im selben SQLite-Bestand wie die WebUI."""
import hashlib
import json
import re
import secrets

SCHEMA = """
CREATE TABLE scales(device TEXT PRIMARY KEY, secret BLOB, imported INTEGER DEFAULT 0,
    last_seen TEXT, last_request TEXT, last_result TEXT, first_import BLOB);
CREATE TABLE scale_catalog(id INTEGER PRIMARY KEY, data TEXT);
CREATE TABLE scale_previous(nfc TEXT PRIMARY KEY, previous INTEGER);
"""
LIMIT = 12288
VIEW = """SELECT r.*,p.maker,p.material,p.shade,p.color,p.diameter
          FROM rolls r JOIN products p ON p.id=r.product WHERE r.owner=current_owner() AND nfc IS NOT NULL"""
DEFAULT = dict(spools=[dict(name="Standard", weight=0)], makers=[], materials=[])


def set_owner(db,uid):
    # A connection belongs to exactly one transaction / device handler.
    db.create_function("current_owner",0,lambda:uid)


def next_roll_id(db):
    # Never reassign a purged roll number to a new spool on a phone or scale.
    return db.execute("UPDATE roll_counter SET last=last+1 RETURNING last").fetchone()[0]


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def mg(value):
    if type(value) not in (int, float) or not 0 <= value <= 1000000:
        raise ValueError("Gewicht")
    return round(value * 1000)


def text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 120 or re.search(r'[\x00-\x1f<>]', value):
        raise ValueError("Text")
    return value


def validate(data):
    if data["schema"] != 1 or not data["spools"]:
        raise ValueError
    for field in ("rolls", "spools", "makers", "materials"):
        if not isinstance(data[field], list):
            raise ValueError
    for key in data["makers"] + data["materials"]:
        text(key)
    for spool in data["spools"]:
        text(spool["name"])
        mg(spool["weight"])
    ids = set()
    for r in data["rolls"]:
        for name in ("id", "maker", "material"):
            text(r[name])
        if r["spoolType"] != "":
            text(r["spoolType"])
        if not re.fullmatch("#[0-9a-fA-F]{6}", r["color"]) or r["id"] in ids:
            raise ValueError
        ids.add(r["id"])
        for name in ("weight", "previous", "spoolWeight"):
            mg(r[name])


def choices(db):
    row = db.execute("SELECT data FROM scale_catalog WHERE id=current_owner()").fetchone()
    extra = json.loads(row[0]) if row else {}
    names = {"makers":{}, "materials":{}, "shades":{}}
    for maker,material,shade in db.execute("SELECT maker,material,shade FROM products WHERE owner=current_owner() ORDER BY id DESC"):
        for key,value in (("makers",maker),("materials",material),("shades",shade)):
            if value and value.strip():
                names[key].setdefault(value.strip().casefold(),value.strip())
    for key in names:
        for value in extra.get(key,[]):
            names[key].setdefault(value.strip().casefold(),value.strip())
    types = db.execute("""SELECT s.id,s.name,s.tare,s.version,count(r.id) AS used
                          FROM spool_types s LEFT JOIN rolls r ON r.spool=s.name AND r.owner=s.owner WHERE s.owner=current_owner()
                          GROUP BY s.id ORDER BY s.normalized""")
    return dict(spools=[dict(s) for s in types],
                **{k:sorted(v.values(),key=str.casefold) for k,v in names.items()})


def snapshot(db, enforce=True):
    catalog = db.execute("SELECT data FROM scale_catalog WHERE id=current_owner()").fetchone()
    out = dict(schema=1, rolls=[], **(json.loads(catalog[0]) if catalog else {k:[] for k in DEFAULT}))
    out["spools"] = [dict(name=name,weight=tare/1000) for name,tare in
                     db.execute("SELECT name,tare FROM spool_types WHERE owner=current_owner() ORDER BY id")]
    prev = dict(db.execute("SELECT nfc,previous FROM scale_previous WHERE owner=current_owner()"))
    for row in db.execute(VIEW + " AND archived=0 AND net IS NOT NULL ORDER BY r.id"):
        out["rolls"].append(dict(id=row["nfc"], maker=row["maker"], material=row["material"],
            color=row["color"], weight=row["net"]/1000, previous=prev.get(row["nfc"],row["net"])/1000,
            spoolWeight=(row["tare"] or 0)/1000, spoolType=row["spool"] or "Standard"))
        for field, value in (("makers",row["maker"]),("materials",row["material"])):
            if value.casefold() not in {v.casefold() for v in out[field]}:
                out[field].append(value)
    if not out["spools"]:
        out["spools"] = DEFAULT["spools"]
    validate(out)
    body = encode(out)
    if enforce and len(body) > LIMIT:
        raise OverflowError
    return body, '"' + hashlib.sha256(body).hexdigest()[:32] + '"'


def apply(db, device, data, current, first, priority="server"):
    validate(data)
    # Only the initial pairing may contribute previously unknown templates.
    # Later device snapshots never overwrite or resurrect server templates.
    if first:
        for name,weight in ([(s["name"],s["weight"]) for s in data["spools"]] +
                            [(r["spoolType"],r["spoolWeight"]) for r in data["rolls"]]):
            if name.strip():
                db.execute("INSERT OR IGNORE INTO spool_types(name,normalized,tare) VALUES(?,?,?)",
                           (name.strip(),name.strip().casefold(),mg(weight)))
    types = dict(db.execute("SELECT normalized,name FROM spool_types WHERE owner=current_owner()"))
    catalog = {k:list({v.strip().casefold():v for v in data[k]+current[k]}.values())
               for k in ("makers","materials")}
    db.execute("""INSERT INTO scale_catalog VALUES(current_owner(),?) ON CONFLICT DO UPDATE SET data=excluded.data
                  WHERE scale_catalog.data!=excluded.data""", (json.dumps(catalog),))
    original = {r["id"]:r for r in current["rolls"]}
    known = {r["nfc"]:r for r in db.execute(VIEW)}
    incoming = {r["id"]:r for r in data["rolls"]}
    for uid, item in incoming.items():
        row = known.get(uid)
        if row and first and (priority=="server" or row["archived"]):
            continue
        if row and not first and uid not in original:
            raise ValueError("Geschützte NFC-ID")
        if original.get(uid) == item:
            continue
        product = (item["maker"], item["material"], row["shade"] if row else "",
                   item["color"], row["diameter"] if row else 1.75)
        db.execute("INSERT OR IGNORE INTO products(maker,material,shade,color,diameter) VALUES(?,?,?,?,?)", product)
        pid = db.execute("SELECT id FROM products WHERE owner=current_owner() AND (maker,material,shade,color,diameter)=(?,?,?,?,?)",product).fetchone()[0]
        net = mg(item["weight"])
        tare = mg(item["spoolWeight"])
        if row and row["tare"] is None and not tare:
            tare = None
        name = types.get(item["spoolType"].strip().casefold(),row["spool"] if row else "")
        if row and item["spoolType"] == original.get(uid,{}).get("spoolType"):
            name = row["spool"]
        fields = (pid,net,tare,name,uid)
        if row:
            rid = row["id"]
            db.execute("UPDATE rolls SET product=?,net=?,tare=?,spool=?,version=version+1 WHERE owner=current_owner() AND nfc=?",fields)
        else:
            rid = next_roll_id(db)
            db.execute("""INSERT INTO rolls(product,net,tare,spool,nfc,id,warn,notes,location)
                VALUES(?,?,?,?,?,?,100000,'','')""",fields+(rid,))
        db.execute("INSERT OR REPLACE INTO scale_previous VALUES(?,?,current_owner())",(uid,mg(item["previous"])))
        event = secrets.token_hex(16)
        db.execute("INSERT INTO events(id,kind,title,result,owner) VALUES(?,'Waage',?,'Fertig',(SELECT owner FROM scales WHERE device=?))",(event,device+" · "+uid,device))
        delta = net-row["net"] if row and row["net"] is not None else None
        db.execute("INSERT INTO entries VALUES(?,?,?,?,NULL)",(event,rid,delta,net))
    if not first:
        for uid in original.keys()-incoming.keys():
            db.execute("UPDATE rolls SET archived=1,version=version+1 WHERE owner=current_owner() AND nfc=?",(uid,))


def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def row_fingerprint(item):
    # ESP32 serializes whole grams without a decimal point.
    return fingerprint(dict(item,**{k:mg(item[k]) for k in ("weight","previous","spoolWeight")}))


def sync_base(db,tag,data):
    identities = dict(db.execute("SELECT nfc,id FROM rolls WHERE owner=current_owner() AND nfc IS NOT NULL"))
    return dict(tag=tag,makers=data["makers"],materials=data["materials"],
                spools=[(s["name"],mg(s["weight"])) for s in data["spools"]],
                rows={fingerprint(r["id"]):[identities[r["id"]],row_fingerprint(r)] for r in data["rolls"]})


def merge_weighing(db,base,tag,incoming,current):
    # Only rebase measurements. Structural edits or two changes to the same
    # roll still require the existing explicit conflict resolution.
    if not base:
        return False
    old=json.loads(base)
    if old["tag"]!=tag or any(old[k]!=incoming[k] for k in ("makers","materials")):
        return False
    if old["spools"]!=[[s["name"],mg(s["weight"])] for s in incoming["spools"]]:
        return False
    before=old["rows"]
    if set(before)!={fingerprint(r["id"]) for r in incoming["rolls"]}:
        return False
    server={r["id"]:r for r in current["rolls"]}
    changed=False
    for r in incoming["rolls"]:
        uid=r["id"]
        rid,digest=before[fingerprint(uid)]
        if row_fingerprint(r)==digest:
            continue
        live=server.get(uid)
        if not live or row_fingerprint(live)!=digest or not db.execute(
                "SELECT 1 FROM rolls WHERE owner=current_owner() AND id=? AND nfc=?",(rid,uid)).fetchone():
            return False
        updated=dict(live,weight=r["weight"],previous=r["previous"])
        if row_fingerprint(updated)!=row_fingerprint(r):
            return False
        server[uid]=updated
        changed=True
    return dict(current,rolls=list(server.values())) if changed else False


def exchange(database, device, method, headers, body):
    with database(True) as db:
        row = db.execute("SELECT * FROM scales WHERE device=?",(device,)).fetchone()
        if not row:
            return 403,None,b""
        if method=="GET" and not row["imported"]:
            return 204,None,b""
        set_owner(db,row["owner"])
        current,tag = snapshot(db)
        if method=="GET":
            if headers.get("If-None-Match")==tag:
                return 304,tag,b""
            base=encode(sync_base(db,tag,json.loads(current)))
            if row["sync_base"]!=base:
                db.execute("UPDATE scales SET sync_base=? WHERE device=?",(base,device))
            return 200,tag,current
        first = not row["imported"]
        condition = headers.get("If-Match","") + ":" + headers.get("If-None-Match","")
        request = hashlib.sha256(condition.encode()+body).hexdigest()
        if request==row["last_request"] and (tag==row["last_result"] or condition!=tag+":"):
            return 200,tag,b""
        incoming,live=json.loads(body),json.loads(current)
        if condition != (":*" if first else tag+":"):
            if first or not headers.get("If-Match") or headers.get("If-None-Match"):
                return 412,None,b""
            validate(incoming)
            incoming=merge_weighing(db,row["sync_base"],headers["If-Match"],incoming,live)
            if not incoming:
                return 412,None,b""
        apply(db,device,incoming,live,first,row["priority"])
        _,tag = snapshot(db)
        db.execute("""UPDATE scales SET imported=1,last_request=?,last_result=?,
                   first_import=COALESCE(first_import,?) WHERE device=?""",(request,tag,body,device))
        return 200,tag,b""
