"""Short, shared listener for Bambu printer announcements. No network probes."""
import math
import errno
import re
import select
import socket
import threading
import time
from contextlib import ExitStack
from ipaddress import IPv4Address

from bambu import LAN


MODELS = {
    "N2S":"A1", "N1":"A1 mini", "C12":"P1S", "O1C":"H2C", "O1C2":"H2C",
    "039":"A1", "030":"A1 mini", "01P":"P1S", "31B":"H2C",
    "C11":"P1P", "N7":"P2S", "BL-P001":"X1 Carbon", "BL-P002":"X1",
    "C13":"X1E", "O1D":"H2D", "O1S":"H2S",
}
PORTS = (2021,1990)
GROUP = "239.255.255.250"


def announcement(packet, source):
    if len(packet)>8192 or not any(IPv4Address(source) in net for net in LAN):
        return None
    lines=packet.decode("utf-8","replace").splitlines()
    if not lines or lines[0].strip().upper()!="NOTIFY * HTTP/1.1":
        return None
    fields={}
    for line in lines[1:]:
        if not line:
            break
        name,sep,value=line.partition(":")
        if sep:
            fields[name.strip().lower()]=value.strip()
    kind=fields.get("nt") or fields.get("st","")
    if kind.lower()!="urn:bambulab-com:device:3dprinter:1" or fields.get("nts","ssdp:alive").lower()!="ssdp:alive":
        return None
    # Never follow an advertised URL or redirect a login to a different host.
    if fields.get("location",source)!=source:
        return None
    serial=fields.get("usn","").upper()
    if not re.fullmatch("[A-Z0-9]{6,32}",serial):
        return None
    model=fields.get("devmodel.bambu.com","").upper()
    label=MODELS.get(model) or next((m for m in MODELS.values() if m.upper()==model),"")
    if not label:
        label=MODELS.get(serial[:3],"")
    name=fields.get("devname.bambu.com","")
    name="".join(c for c in name if c.isprintable()).strip()[:70]
    return dict(ip=source,serial=serial,model=label,name=name or label or "Bambu Lab")


def listen(port):
    sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        sock.bind(("",port))
        sock.setblocking(False)
    except OSError:
        sock.close()
        raise
    interfaces={"0.0.0.0"}
    try:
        interfaces.update(socket.gethostbyname_ex(socket.gethostname())[2])
    except OSError:
        pass
    for ip in interfaces:
        try:
            sock.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,
                            socket.inet_aton(GROUP)+socket.inet_aton(ip))
        except OSError:
            pass  # Broadcast announcements can still arrive without multicast.
    return sock


class Discovery:
    def __init__(self):
        self.lock=threading.Lock()
        self.thread=None
        self.stop_event=threading.Event()
        self.until=0
        self.devices={}
        self.warning=""

    def start(self):
        with self.lock:
            if not self.thread or not self.thread.is_alive():
                self.devices.clear()
                self.warning=""
                self.until=time.monotonic()+45
                self.stop_event.clear()
                self.thread=threading.Thread(target=self.collect,daemon=True)
                self.thread.start()
        return self.status()

    def status(self):
        with self.lock:
            seconds=max(0,math.ceil(self.until-time.monotonic()))
            return dict(seconds=seconds,warning=self.warning,
                        devices=sorted(self.devices.values(),key=lambda d:(d["name"],d["serial"])))

    def collect(self):
        try:
            with ExitStack() as stack:
                sockets=[]
                for port in PORTS:
                    try:
                        sockets.append(stack.enter_context(listen(port)))
                    except OSError:
                        with self.lock:
                            self.warning+=f"UDP {port} nicht verfügbar. "
                while sockets and not self.stop_event.is_set() and time.monotonic()<self.until:
                    for sock in select.select(sockets,[],[],.3)[0]:
                        try:
                            packet,(ip,_)=sock.recvfrom(8193)
                        except (BlockingIOError,ConnectionResetError):
                            continue
                        except OSError as exc:
                            if exc.errno==errno.EMSGSIZE or getattr(exc,"winerror",None)==10040:
                                continue
                            raise
                        entry=announcement(packet,ip)
                        if entry:
                            with self.lock:
                                key=entry["serial"]
                                if key in self.devices or len(self.devices)<64:
                                    self.devices[key]=entry
        except OSError:
            with self.lock:
                self.warning="Empfang unterbrochen. Netzwerk prüfen."
        finally:
            with self.lock:
                self.until=0

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=1)
        with self.lock:
            self.devices.clear()
            self.until=0
