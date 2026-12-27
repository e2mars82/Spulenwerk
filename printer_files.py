"""Read-only implicit FTPS, using the identity already established over MQTT."""
from datetime import datetime, timezone
import ftplib
import hashlib
import re
import socket
import tempfile
import time
import unicodedata
import zipfile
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


def local_path(value):
    """Only keep local path components. Never connect to a reported URL."""
    if not isinstance(value,str) or len(value)>1024:
        return ""
    value=value.strip().replace("\\","/")
    if "://" in value:
        scheme,_,value=value.partition("://")
        if scheme.lower() not in ("file","ftp","ftps","brtc") or "@" in value:
            return ""
        value=value.split("?",1)[0]
    value=value.strip("/")
    if not value or re.search(r"[\x00-\x1f\\:*?<>|]",value):
        return ""
    parts=value.split("/")
    if len(parts)>12 or any(not part or part.startswith(".") or len(part)>255 for part in parts):
        return ""
    return "/"+value


def stem(name):
    name=unicodedata.normalize("NFC",name.rsplit("/",1)[-1].strip())
    return re.sub(r"(?:\.gcode)?\.3mf$|\.gcode$","",name,flags=re.I).casefold()


def listing(ftp,folder,stop,methods=("NLST","LIST")):
    for method in methods:
        data=bytearray()
        try:
            ftp.read(method+" "+folder,2*1024**2,data.extend,stop)
        except ftplib.error_perm as e:
            if not str(e).startswith(("500","501","502","504","550")):
                raise
            continue
        if data:
            break
    for line in data.decode("utf8","replace").splitlines():
        is_dir=line.endswith("/")
        if re.match(r"^[-dl][rwx-]{9}\s",line):
            fields=line.split(None,8)
            if len(fields)!=9 or line.startswith("l"):
                continue
            is_dir=line.startswith("d")
            line=fields[-1]
        elif method=="LIST":
            # Some FTPS servers emit DOS-style date, time, size and basename.
            entry=re.fullmatch(r"\d{2}[-/]\d{2}[-/]\d{2,4}\s+\d{1,2}:\d{2}(?:AM|PM)?\s+(<DIR>|\d+)\s+(.+)",line,re.I)
            if not entry:
                continue
            is_dir=entry[1].upper()=="<DIR>"
            line=entry[2]
        name=line.rstrip("/").rsplit("/",1)[-1]
        if not name or name.startswith(".") or re.search(r"[\x00-\x1f\\:*?<>|\ufffd]",name):
            continue
        yield name,is_dir


def job_files(ftp,stop,methods=("NLST","LIST")):
    for folder in ("/cache","/"):
        if stop.is_set():
            raise InterruptedError
        for name,directory in listing(ftp,folder,stop,methods):
            if not directory and re.search(r"\.(?:3mf|gcode)$",name,re.I):
                yield folder.rstrip("/")+"/"+name


def loose_name(value):
    # Slicers and firmware can replace separators or encode spaces as "+".
    # Preserve the sequence of letters and digits, including version numbers.
    return re.sub(r"[\W_]+"," ",value,flags=re.UNICODE).strip()


def direct_matches(ftp,hints,stop):
    """Some printer listings omit names. Probe exact, safe basenames only."""
    paths=set()
    checked=set()
    ftp.voidcmd("TYPE I")
    for hint in hints:
        name=hint[3]
        if not name or name.startswith(".") or re.search(r"[/\\\x00-\x1f:*?<>|]",name):
            continue
        candidates=[name] if re.search(r"\.(?:3mf|gcode)$",name,re.I) else [
            name+".gcode.3mf",name+".3mf",name+".gcode"]
        for candidate in candidates:
            for folder in ("/cache/","/"):
                if stop.is_set():
                    raise InterruptedError
                path=folder+candidate
                if path in checked:
                    continue
                checked.add(path)
                try:
                    if ftp.size(path):
                        paths.add(path)
                except ftplib.error_perm as exc:
                    if str(exc).startswith(("500","501","502","504")):
                        return set()
                    if not str(exc).startswith("550"):
                        raise
        if paths:
            break
    return paths


def mqtt_path(report):
    """Distinguish a reported root path from a bare title or internal plate."""
    for key in ("gcode_file","job_path"):
        raw=report.get(key)
        path=local_path(raw)
        if not path or "/" not in raw.replace("\\","/"):
            continue
        path=re.sub(r"^/(?:mnt/)?(?:sdcard|sd|emmc)/","/",path,flags=re.I)
        if re.fullmatch(r"/(?:cache/)?[^/]+\.(?:3mf|gcode)",path,re.I) and not re.search(
                r"/plate_\d+\.gcode$",path,re.I):
            return path
    return None


def compatible(identity,report):
    if not identity or identity.get("source")=="Manuelle Auswahl":
        return True
    explicit=mqtt_path(report)
    return not explicit or unquote(identity["path"]).casefold()==unquote(explicit).casefold()


def locate(ftp,report,stop):
    hints=[]
    for field in ("job_path","gcode_file","subtask_name"):
        path=local_path(report.get(field))
        if not path:
            continue
        name=unquote(path.rsplit("/",1)[-1])
        base=stem(name)
        if base and not re.fullmatch(r"plate_\d+",base):
            parent=path.rpartition("/")[0].lower()
            folder="/cache" if parent.endswith("/cache") else ""
            hints.append((name.casefold(),base,folder,name))
    matches={}
    available=set()
    # NLST may be incomplete on a manual reprint. Try the detailed listing
    # before falling back to exact SIZE probes or a manual choice.
    for method in ("NLST","LIST"):
        for path in job_files(ftp,stop,(method,)):
            available.add(path)
            folder,name=path.rsplit("/",1)
            for candidate in {name,unquote(name)}:
                base=stem(candidate)
                for index,(hint,wanted,parent,original) in enumerate(hints):
                    if not base:
                        continue
                    if base==wanted:
                        quality=3 if candidate.casefold()==hint else 2
                    elif loose_name(base) and loose_name(base)==loose_name(wanted):
                        quality=1
                    else:
                        continue
                    score=(quality,-index,bool(parent) and folder==parent,candidate==name)
                    matches[path]=max(matches.get(path,score),score)
        if matches:
            break
    if not hints:
        raise FileChoice("Drucker meldet keinen eindeutigen Dateinamen.",available)
    explicit=mqtt_path(report)
    if explicit and not report.get("_selected_file"):
        exact=[p for p in available if p==explicit]
        if not exact:
            exact=[p for p in available if unquote(p).casefold()==unquote(explicit).casefold()]
        if len(exact)==1:
            return exact[0]
        if not exact and hasattr(ftp,"size"):
            decoded=unquote(explicit)
            if re.fullmatch(r"/(?:cache/)?[^./\\\x00-\x1f][^/\\\x00-\x1f]*\.(?:3mf|gcode)",decoded,re.I):
                try:
                    ftp.voidcmd("TYPE I")
                    if ftp.size(decoded):
                        return decoded
                except ftplib.error_perm:
                    pass
        raise FileChoice("Gemeldeter MQTT-Pfad nicht eindeutig verfügbar. "+explicit,available)
    if not matches and hasattr(ftp,"size"):
        matches={path:(1,) for path in direct_matches(ftp,hints,stop)}
        available.update(matches)
    if matches:
        best=max(matches.values())
        paths=[path for path,score in matches.items() if score==best]
        if len(paths)==1:
            return paths[0]
        raise FileChoice("Mehrere passende Druckdateien in / und /cache.",available,paths)
    if report.get("job_path","").lower().startswith("/emmc/"):
        raise FileChoice("Interner Speicher gemeldet. Keine passende Kopie über FTPS erkannt.",available)
    raise FileChoice("Kein passender Dateiname in / oder /cache für „"+hints[0][3]+"“.",available)


class FileChoice(AnalysisError):
    def __init__(self,message,paths,candidates=(),details=None):
        self.paths=sorted(paths,key=str.casefold)
        self.candidates=candidates
        self.details=details or []
        super().__init__(message+(" Bitte die Druckdatei zuordnen." if paths else " Keine Druckdateien aufgelistet."))


def modified(ftp,path):
    if not hasattr(ftp,"sendcmd"):
        return None
    try:
        reply=ftp.sendcmd("MDTM "+path)
        match=re.fullmatch(r"213 (\d{14})(?:\.\d+)?",reply.strip())
        if match:
            return int(datetime.strptime(match[1],"%Y%m%d%H%M%S").replace(tzinfo=timezone.utc).timestamp())
    except (ftplib.error_perm,ftplib.error_temp,ValueError):
        pass
    return None


def read_candidate(ftp,path,report,stop):
    if not re.fullmatch(r"/(?:cache/)?[^./\\\x00-\x1f][^/\\\x00-\x1f]*\.(?:3mf|gcode)",path,re.I):
        raise AnalysisError("Ungültiger Druckdateipfad.")
    images=[]
    with tempfile.TemporaryFile() as file:
        ftp.read("RETR "+path,256*1024**2,file.write,stop)
        if not file.tell():
            raise AnalysisError("Leere Druckdatei.")
        plan=read_job(file,report,stop,images.append)
    return plan,images


def download(profile,code,report,stop,preview=None):
    ftp=PrinterFTP(profile["ip"],profile["fingerprint"])
    try:
        ftp.login("bblp",code)
        ftp.prot_p()
        selected=report.get("_selected_file")
        expected=report.get("total_layer_num")
        try:
            candidates=[selected or locate(ftp,report,stop)]
            available=candidates
        except FileChoice as exc:
            if not exc.candidates or len(exc.candidates)>6:
                raise
            candidates=exc.candidates
            available=exc.paths
        details=[]
        chosen=None
        unknown=False
        for path in candidates:
            if stop.is_set():
                raise InterruptedError
            info=dict(path=path,modified=modified(ftp,path))
            if info["modified"] and report.get("job_start"):
                info["delta"]=info["modified"]-report["job_start"]
            details.append(info)
            try:
                plan,images=read_candidate(ftp,path,report,stop)
            except (ValueError,zipfile.BadZipFile,RuntimeError,ftplib.error_perm) as error:
                if len(candidates)==1:
                    raise
                info["error"]=str(error) if isinstance(error,AnalysisError) else "Datei nicht lesbar"
                unknown=True
                continue
            info["layers"]=plan[0]
            info["declared"]=getattr(plan,"declared",None)
            if (expected and plan[0]!=expected) or (report.get("layer_num") or 0)>plan[0]:
                continue
            if chosen is None:
                chosen=(plan,images,info)
            else:
                unknown=True
        # A local reprint can intentionally use an older copy. Timestamp
        # proximity is useful to sort suggestions, never proof for billing.
        if not chosen or unknown or (len(candidates)>1 and not expected):
            details.sort(key=lambda i:(i.get("layers")!=expected,abs(i.get("delta",float("inf"))),-(i["modified"] or 0)))
            reason="Layerzahl passt nicht zum laufenden Druck." if not chosen and not unknown else "Datei anhand der Layer nicht eindeutig."
            if selected:
                raise AnalysisError(reason+" Andere Datei wählen.")
            raise FileChoice(reason,available,details=details)
        plan,images,info=chosen
        source=("Manuelle Auswahl" if selected else "MQTT-Pfad" if mqtt_path(report)
                else "Layervergleich" if len(candidates)>1 else "Dateiname")
        plan.identity=dict(info,source=source,verified=bool(expected),compared=len(candidates))
        if preview and images:
            preview(images[0])
        return info["path"].rsplit("/",1)[-1],plan
    finally:
        ftp.close()
