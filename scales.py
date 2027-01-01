"""Zeitlich begrenzte LAN-Erkennung und getrennter TLS-PSK-Geräteport."""
import errno
import logging
import hashlib
import http.client
import http.server
import ipaddress
import json
import re
import secrets
import socket
import ssl
import threading
import time

from fastapi import HTTPException
from pydantic import BaseModel, Field
from typing import Literal
import sqlite3
from cryptography.fernet import InvalidToken
from scale_store import exchange, snapshot, LIMIT
from scale_control import Controls, Label

NETWORKS = [ipaddress.ip_network(n) for n in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")]
log = logging.getLogger("uvicorn.error")


def private(ip):
    return any(ipaddress.ip_address(ip) in n for n in NETWORKS)


class Approval(BaseModel):
    priority: Literal["server","scale"] = "server"
    fingerprint: str = Field(pattern=r"^[A-F0-9]{64}$")
    pin: str = Field(pattern=r"^[0-9]{8}$")


def device_table(device):
    return "terminals" if device.startswith("ams-") else "scales"


class DeviceHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_):
        pass

    def handle(self):
        # Eigener Kontext je Verbindung bindet die PSK-Identität an diese Anfrage.
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_2
        ctx.set_ciphers("PSK-AES128-GCM-SHA256")
        ctx.options |= ssl.OP_NO_TICKET
        ctx.set_psk_server_callback(self.lookup)
        self.request.settimeout(8)
        try:
            with ctx.wrap_socket(self.request, server_side=True) as tls:
                self.connection = tls
                with tls.makefile("rb") as self.rfile, tls.makefile("wb",buffering=0) as self.wfile:
                    self.handle_one_request()
        except (OSError,ValueError):
            pass

    def lookup(self, identity):
        if not identity:
            return b""
        with self.server.link.database() as db:
            row = db.execute(f"SELECT secret FROM {device_table(identity)} WHERE device=?",(identity,)).fetchone()
        if row:
            try:
                key = self.server.link.cipher().decrypt(row[0])
                self.device = identity
                return key
            except InvalidToken:
                pass
        return b""

    def do_DELETE(self):
        # Ausschließlich die durch den TLS-Schlüssel bestimmte Waage entkoppeln.
        if self.path != "/v1/pairing":
            self.send_error(404)
            return
        try:
            self.server.link.revoke(self.device)
        except sqlite3.Error:
            self.send_error(503)
            return
        self.send_response(204)
        self.send_header("Connection","close")
        self.end_headers()
        self.close_connection = True

    def do_GET(self):
        try:
            length = int(self.headers.get("Content-Length","0"))
            if self.device.startswith("ams-") or self.path.startswith("/v1/ams/"):
                if self.command!="PUT" or self.path not in ("/v1/ams/lookup","/v1/ams/slot") or not 0<length<=1024:
                    status,tag,body=403,None,b""
                else:
                    try:
                        result=self.server.link.ams(self.device,self.path,json.loads(self.rfile.read(length)))
                        status=200
                    except HTTPException as exc:
                        status,result=exc.status_code,dict(detail=exc.detail)
                    tag,body=None,json.dumps(result,ensure_ascii=False).encode()
            elif self.path=="/v1/control" and self.command=="PUT" and 0<length<=2048:
                status,tag,body = self.server.link.controls.report(
                    self.device,self.client_address[0],self.rfile.read(length))
            elif self.path!="/v1/inventory":
                status,tag,body = 404,None,b""
            elif not 0 <= length <= LIMIT:
                status,tag,body = 413,None,b""
            else:
                data = self.rfile.read(length)
                if len(data)!=length:
                    return
                status,tag,body = exchange(self.server.link.database,self.device,self.command,self.headers,data)
        except (ValueError,TypeError,KeyError,RecursionError):
            status,tag,body = 422,None,b""
        except OverflowError:
            status,tag,body = 413,None,b""
        except sqlite3.Error:
            status,tag,body = 503,None,b""
        try:
            if self.path=="/v1/inventory" or self.device.startswith("ams-"):
                with self.server.link.database(True) as db:
                    db.execute(f"UPDATE {device_table(self.device)} SET last_status=?,last_seen=CURRENT_TIMESTAMP WHERE device=?",
                               (status,self.device))
        except sqlite3.Error:
            pass
        self.send_response(status)
        self.send_header("Connection","close")
        self.send_header("Content-Type","application/json")
        if status not in (204,304):
            self.send_header("Content-Length",str(len(body)))
        if tag:
            self.send_header("ETag",tag)
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True

    do_PUT = do_GET


class DeviceServer(http.server.ThreadingHTTPServer):
    def verify_request(self,request,address):
        return private(address[0])


def deliver(ip, fingerprint, pin, device, key, port=443):
    # Selbstsigniertes Einmalzertifikat. Kein HTTP-Byte vor dem Fingerabdruckvergleich.
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    conn = http.client.HTTPSConnection(ip,port,timeout=6,context=ctx)
    try:
        conn.connect()
        actual = hashlib.sha256(conn.sock.getpeercert(binary_form=True)).hexdigest().upper()
        if not secrets.compare_digest(actual,fingerprint):
            raise ValueError
        conn.request("POST","/pair",json.dumps(dict(device=device,psk=key.hex())),
                     {"X-Setup-Pin":pin,"Content-Type":"application/json"})
        result = conn.getresponse()
        if result.status!=200 or result.read(128)!=b"RESTART":
            raise ValueError
    finally:
        conn.close()


class Link:
    def __init__(self,database,cipher):
        self.database,self.cipher = database,cipher
        self.controls = Controls(database)
        self.lock = threading.Lock()
        self.until = 0
        self.seen = {}
        self.pair_owner = 1
        self.pair_ams = False
        self.server = None
        self.problem = ""

    def start(self):
        if not getattr(ssl,"HAS_PSK",False):
            raise RuntimeError("Python ab 3.13 mit TLS-PSK erforderlich")
        try:
            self.server = DeviceServer(("",8443),DeviceHandler)
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
            self.problem = "Waagendienst konnte nicht starten. TCP-Port 8443 ist belegt."
            log.warning(self.problem)
            return
        self.problem = ""
        self.server.link = self
        threading.Thread(target=self.server.serve_forever,daemon=True).start()

    def stop(self):
        self.until = 0
        self.problem = ""
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    def discover(self,owner=1,ams=False):
        with self.lock:
            if not self.server:
                raise HTTPException(503,self.problem or "Waagendienst nicht aktiviert.")
            if self.until > time.monotonic():
                if self.pair_owner!=owner:
                    raise HTTPException(409,"Kopplung bereits aktiv. Bitte später erneut versuchen.")
                if self.pair_ams!=ams:
                    self.seen.clear()
                    self.pair_ams=ams
                return True
            self.pair_ams=ams
            self.pair_owner=owner
            udp = socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
            try:
                udp.bind(("",42100))
            except OSError:
                udp.close()
                raise HTTPException(503,"UDP-Port 42100 belegt.")
            udp.settimeout(0.5)
            self.seen.clear()
            self.until = time.monotonic()+300
            threading.Thread(target=self.listen,args=(udp,self.until),daemon=True).start()
        return True

    def listen(self,udp,deadline):
        with udp:
            while time.monotonic()<deadline and self.until==deadline:
                try:
                    data,(ip,_) = udp.recvfrom(128)
                except socket.timeout:
                    continue
                match = re.fullmatch(rb"SPULENWERK/1 ([0-9A-F]{64})( AMS| SCALE_AMS)?",data)
                if match and private(ip):
                    with self.lock:
                        if deadline==self.until and (match[2]==b" AMS")==self.pair_ams and len(self.seen)<32:
                            self.seen[match[1].decode()] = ip,time.monotonic(),self.pair_ams,match[2]==b" SCALE_AMS"

    def status(self,owner=1,ams=False):
        if ams:
            with self.database() as db:
                devices=[dict(r) for r in db.execute("SELECT device,label,last_seen,last_status FROM terminals WHERE owner=? ORDER BY label,device",(owner,))]
                devices.extend(dict(r,integrated=True) for r in db.execute(
                    "SELECT device,label,last_seen,last_status FROM scales WHERE owner=? AND ams_enabled=1 ORDER BY label,device",(owner,)))
            return self.pair_status(owner,ams,devices,None)
        return self.scale_status(owner)

    def scale_status(self,owner):
        with self.database() as db:
            devices = [dict(r) for r in db.execute("SELECT device,label,imported,last_seen,last_status,priority,ams_enabled FROM scales WHERE owner=?",(owner,))]
            try:
                raw, _ = snapshot(db, enforce=False)
                state = json.loads(raw)
                stats = dict(size=len(raw),count=len(state["rolls"]),limit=LIMIT)
            except ValueError:
                stats = None
        return self.pair_status(owner,False,devices,stats)

    def pair_status(self,owner,ams,devices,stats):
        with self.lock:
            now=time.monotonic()
            active=owner==self.pair_owner and ams==self.pair_ams
            return dict(devices=devices, enabled=bool(self.server), problem=self.problem, stats=stats, seconds=max(0,int(self.until-now)) if active else 0,
                candidates=[dict(fingerprint=h,ip=v[0],ams=v[2],integrated=len(v)>3 and v[3]) for h,v in self.seen.items()
                            if active and now<self.until and now-v[1]<10])

    def approve(self,data:Approval,owner=1,ams=False):
        with self.lock:
            candidate=self.seen.get(data.fingerprint,("",0,False))
            ip,stamp,found_ams=candidate[:3]
            integrated=len(candidate)>3 and candidate[3]
            now = time.monotonic()
            if self.pair_ams!=ams or found_ams!=ams or self.pair_owner!=owner or now>=self.until or not ip or now-stamp>10:
                raise HTTPException(409,"Pairing abgelaufen. Beide Seiten neu starten.")
            device = ("ams-" if ams else "waage-")+secrets.token_hex(6)
            key = secrets.token_bytes(32)
            with self.database(True) as db:
                try:
                    if not ams: snapshot(db)
                except (ValueError,OverflowError):
                    raise HTTPException(409,"Serverbestand prüfen. Ungültige Felder oder mehr als 12 KiB.")
                secret=self.cipher().encrypt(key)
                if ams:
                    db.execute("INSERT INTO terminals(device,secret,owner) VALUES(?,?,?)",(device,secret,owner))
                else:
                    db.execute("INSERT INTO scales(device,secret,priority,owner,ams_enabled) VALUES(?,?,?,?,?)",
                               (device,secret,data.priority,owner,int(integrated)))
            try:
                deliver(ip,data.fingerprint,data.pin,device,key)
            except (OSError,ValueError,http.client.HTTPException):
                with self.database(True) as db:
                    db.execute(f"DELETE FROM {device_table(device)} WHERE device=?",(device,))
                raise HTTPException(409,"Kopplung fehlgeschlagen. PIN, LCD und Erreichbarkeit prüfen.")
            self.until = 0
            self.seen.clear()
            return {"device":device}

    def revoke(self,device:str):
        with self.database(True) as db:
            db.execute(f"DELETE FROM {device_table(device)} WHERE device=?",(device,))
        self.controls.forget(device)
        return True
