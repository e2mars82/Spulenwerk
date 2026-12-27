"""Passive per-printer log. The UI loads message bodies only when expanded."""
import base64
import json
import logging
import os
import re
import time
import zlib

SCHEMA = """
CREATE TABLE mqtt_log(
 id INTEGER PRIMARY KEY AUTOINCREMENT, printer INTEGER NOT NULL REFERENCES printers(id) ON DELETE CASCADE,
 stamp INTEGER NOT NULL, topic TEXT NOT NULL, qos INTEGER NOT NULL, retained INTEGER NOT NULL,
 size INTEGER NOT NULL, summary TEXT NOT NULL, body BLOB NOT NULL);
CREATE INDEX mqtt_printer_messages ON mqtt_log(printer,id);
"""

LIMIT = max(0,int(os.getenv("MQTT_LOG_LIMIT","10000")))
SECRET = re.compile(r"password|passwd|passcode|access.?code|token|secret|authorization|credential|api.?key|^pin$|^psk$",re.I)


def sanitize(value):
    if isinstance(value,dict):
        return {k:"[ausgeblendet]" if SECRET.search(k) else sanitize(v) for k,v in value.items()}
    if isinstance(value,list):
        return [sanitize(v) for v in value]
    if isinstance(value,str) and "://" in value:
        return re.sub(r"(://)[^/\s@]+@",r"\1",value.split("?",1)[0])
    return value


def describe(payload):
    try:
        data=sanitize(json.loads(payload))
        title="JSON"
        if isinstance(data,dict) and data:
            title=next(iter(data))
            block=data[title]
            if isinstance(block,dict):
                command=block.get("command") or block.get("gcode_state")
                if command:
                    title+=" · "+str(command)
        # Indent normal reports. Large reports stay compact, but remain complete.
        return title[:120],json.dumps(data,ensure_ascii=False,indent=2 if len(payload)<=1048576 else None)
    except (ValueError,UnicodeError,RecursionError):
        try:
            return "Text",payload.decode("utf8")
        except UnicodeDecodeError:
            return "Binärdaten · Base64",base64.b64encode(payload).decode("ascii")


def recorder(database,pid):
    def record(msg):
        try:
            stamp=time.time_ns()//1_000_000
            summary,text=describe(msg.payload)
            body=zlib.compress(text.encode('utf8','backslashreplace'),1)
            with database(True) as db:
                db.execute("""INSERT INTO mqtt_log(printer,stamp,topic,qos,retained,size,summary,body)
                              SELECT id,?,?,?,?,?,?,? FROM printers WHERE id=?""",
                           (stamp,msg.topic,msg.qos,int(msg.retain),len(msg.payload),summary,body,pid))
                if LIMIT:
                    db.execute("""DELETE FROM mqtt_log WHERE printer=? AND id<=(
                                  SELECT id FROM mqtt_log WHERE printer=? ORDER BY id DESC LIMIT 1 OFFSET ?)""",
                               (pid,pid,LIMIT))
        except Exception:
            # A logging failure must never interrupt monitoring or consumption.
            logging.exception("MQTT-Protokoll für Drucker %s konnte nicht geschrieben werden",pid)
    return record


def entries(db,printer,before):
    query="""SELECT m.id,m.printer,p.name,m.stamp,m.topic,m.qos,m.retained,m.size,m.summary
             FROM mqtt_log m JOIN printers p ON p.id=m.printer WHERE p.owner=current_owner()"""
    args=[]
    if printer is not None:
        query+=" AND m.printer=?"
        args.append(printer)
    if before is not None:
        query+=" AND m.id<?"
        args.append(before)
    rows=db.execute(query+" ORDER BY m.id DESC LIMIT 51",args).fetchall()
    return dict(items=[dict(r) for r in rows[:50]],more=len(rows)>50,limit=LIMIT)


def body(db,mid):
    row=db.execute("""SELECT m.body FROM mqtt_log m JOIN printers p ON p.id=m.printer
                      WHERE p.owner=current_owner() AND m.id=?""",(mid,)).fetchone()
    return zlib.decompress(row[0]).decode() if row else None
