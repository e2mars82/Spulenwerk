"""Read-only implicit FTPS, using the identity already established over MQTT."""
import ftplib
import hashlib
import re
import socket
import tempfile
import time
from urllib.parse import unquote
import bambu
from gcode_analysis import AnalysisError, read_job


class PrinterFTP(ftplib.FTP_TLS):
    def __init__(self,host,pin,port=990):
        super().__init__(context=bambu.device_tls(),timeout=10)
        self.host,self.port,self.pin=host,port,pin
        try:
            raw=socket.create_connection((host,port),timeout=self.timeout)
            self.af=raw.family
            self.sock=self.secure(raw)
            self.file=self.sock.makefile("r",encoding=self.encoding)
            self.welcome=self.getresp()
        except Exception:
            self.close()
            raise

    def secure(self,raw,session=None):
        with raw:
            tls=self.context.wrap_socket(raw,server_hostname=self.host,session=session)
        if not self.pin or hashlib.sha256(tls.getpeercert(binary_form=True)).hexdigest()!=self.pin:
            tls.close()
            raise AnalysisError("FTPS-Zertifikat weicht vom Drucker ab. Identität prüfen.")
        return tls

    def read(self,command,limit,write,stop):
        self.voidcmd("TYPE I")
        deadline=time.monotonic()+120
        # The passive data channel must connect to the same LAN address.
        raw,_=ftplib.FTP.ntransfercmd(self,command)
        with self.secure(raw,self.sock.session) as data:
            while True:
                if stop.is_set():
                    raise InterruptedError
                if time.monotonic()>deadline:
                    raise TimeoutError
                chunk=data.recv(65536)
                if not chunk:
                    break
                limit-=len(chunk)
                if limit<0:
                    raise AnalysisError("FTPS-Datei oder Dateiliste zu groß.")
                write(chunk)
        self.voidresp()


def stem(name):
    name=unquote(name).replace("\\","/").rsplit("/",1)[-1].strip()
    return re.sub(r"(?:\.gcode)?\.3mf$|\.gcode$","",name,flags=re.I).casefold()


def locate(ftp,report,stop):
    filename=stem(report.get("gcode_file",""))
    if re.fullmatch(r"plate_\d+",filename):
        filename=""
    title=stem(report.get("subtask_name",""))
    matches=set()
    for folder in ("/cache","/"):
        data=bytearray()
        try:
            detailed=False
            try:
                ftp.read("NLST "+folder,2*1024**2,data.extend,stop)
            except ftplib.error_perm as e:
                if not str(e).startswith(("500","501","502","504","550")):
                    raise
                detailed=True
                data.clear()
                ftp.read("LIST "+folder,2*1024**2,data.extend,stop)
        except ftplib.error_perm as e:
            if not str(e).startswith("550"):
                raise
            continue
        for line in data.decode("utf8","replace").splitlines():
            if detailed or line.startswith("-rw"):
                fields=line.split(None,8)
                if len(fields)!=9 or not fields[0].startswith("-"):
                    continue
                line=fields[-1]
            name=line.rsplit("/",1)[-1]
            if not re.fullmatch(r'[^/\\\x00-\x1f]{1,250}\.(?:3mf|gcode)',name,re.I):
                continue
            base=stem(name)
            if base and base in (filename,title):
                matches.add((2 if base==filename else 1,folder.rstrip("/")+"/"+name))
    if matches:
        best=max(score for score,_ in matches)
        paths=[path for score,path in matches if score==best]
        if len(paths)==1:
            return paths[0]
    raise AnalysisError("Keine eindeutige Druckdatei im Hauptordner oder in /cache. Dateiname und SD-Karte prüfen.")


def download(profile,code,report,stop,preview=None):
    with tempfile.TemporaryFile() as file:
        ftp=PrinterFTP(profile["ip"],profile["fingerprint"])
        try:
            ftp.login("bblp",code)
            ftp.prot_p()
            path=locate(ftp,report,stop)
            ftp.read("RETR "+path,256*1024**2,file.write,stop)
        finally:
            ftp.close()
        if path.lower().endswith(".3mf") and not file.tell():
            raise AnalysisError("Leere Druckdatei.")
        return path.rsplit("/",1)[-1],read_job(file,report,stop,preview)
