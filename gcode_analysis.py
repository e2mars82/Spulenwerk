"""Read the sliced plate without extracting any paths. Quantities in mg."""
import base64
import io
import math
import re
import zipfile
from bisect import bisect_right
from collections import defaultdict
from xml.etree import ElementTree as ET
from PIL import Image
from layer_paths import Paths, Plan


class AnalysisError(ValueError):
    pass


def thumbnail(raw):
    # Decode only raster images, discard metadata and cap memory and output size.
    try:
        with Image.open(io.BytesIO(raw),formats=("PNG","JPEG","WEBP")) as img:
            if img.width*img.height>4096**2:
                return None
            img.thumbnail((640,640))
            buf=io.BytesIO()
            clean=img.convert("RGBA")
            clean.info.clear()
            clean.save(buf,format="PNG")
            return buf.getvalue()
    except (OSError,ValueError,SyntaxError,Image.DecompressionBombError):
        return None


def embedded_preview(stream):
    # Slicers can include both an icon and a larger thumbnail in the header.
    images=[]
    block=None
    for line in stream.read(4*1024**2).splitlines():
        if not line.startswith(b";"):
            continue
        text=line[1:].strip()
        if text.lower().startswith(b"thumbnail"):
            match=re.match(rb"thumbnail(?:_jpg|_png|_jpeg)? begin (\d{1,5})x(\d{1,5})",text,re.I)
            if match:
                block=bytearray()
                area=int(match[1])*int(match[2])
            elif block is not None and text.lower().endswith(b" end"):
                images.append((area,block))
                block=None
                if len(images)>=8:
                    break
        elif block is not None:
            block.extend(text)
    for _,data in sorted(images,reverse=True):
        try:
            image=thumbnail(base64.b64decode(data,validate=True))
            if image:
                return image
        except ValueError:
            continue


def plate_preview(package,plate):
    idx=re.search(r"\d+",plate.filename)[0]
    paths={i.filename.lower():i for i in package.infolist()}
    stems=[f"metadata/plate_{idx}",f"metadata/plate_{idx}_small",f"metadata/top_{idx}"]
    if sum(name.endswith(".gcode") for name in paths)==1:
        stems+=["metadata/thumbnail","auxiliaries/.thumbnails/thumbnail_3mf"]
    for stem in stems:
        for ext in (".png",".jpg",".jpeg",".webp"):
            entry=paths.get(stem+ext)
            if entry and entry.file_size<=5*1024**2:
                try:
                    image=thumbnail(package.read(entry))
                    if image:
                        return image
                except (zipfile.BadZipFile,OSError,RuntimeError):
                    continue
    with package.open(plate) as stream:
        return embedded_preview(stream)


def read_job(file, report, stop,preview=None):
    file.seek(0)
    if not zipfile.is_zipfile(file):
        file.seek(0)
        if preview:
            preview(embedded_preview(file))
            file.seek(0)
        return parse(file, {}, stop)
    with zipfile.ZipFile(file) as package:
        plates = [i for i in package.infolist() if re.fullmatch(r"(?:Metadata/)?plate_\d+\.gcode",i.filename,re.I)]
        wanted = re.search(r"plate_(\d+)\.gcode",report.get("plate_path") or report.get("gcode_file",""),re.I)
        if wanted:
            plates = [i for i in plates if i.filename.lower().endswith(wanted[0].lower())]
        if len(plates)!=1:
            raise AnalysisError("Druckplatte im 3MF nicht eindeutig. Warte auf die Plattennummer.")
        plate = plates[0]
        if plate.file_size>512*1024**2:
            raise AnalysisError("G-Code größer als 512 MiB.")
        if preview:
            preview(plate_preview(package,plate))
        meta = {}
        name = "Metadata/slice_info.config"
        if name in package.namelist() and package.getinfo(name).file_size<2**20:
            raw = package.read(name)
            if b"<!DOCTYPE" not in raw:
                root = ET.fromstring(raw)
                number = int(re.search(r"\d+",plate.filename)[0])
                for i,node in enumerate(root.iter("plate"),1):
                    index = next((m.get("value") for m in node.findall("metadata")
                                  if m.get("key")=="index"),str(i))
                    if index==str(number):
                        for f in node.iter("filament"):
                            if f.get("id","").isdigit():
                                meta[int(f.get("id"))-1] = f.attrib
        with package.open(plate) as stream:
            return parse(stream,meta,stop)


HEADER = re.compile(rb"^;\s*(filament_density|filament_diameter|filament_type|filament_colour|filament used \[g\])\s*[:=]\s*(.+)",re.I)
TOTAL_LAYERS = re.compile(rb"^;\s*total[ _]+layer[ _]+(?:number|count)\s*[:=]\s*(\d{1,6})\b",re.I)
BOUNDARY = re.compile(rb"^;\s*(?:CHANGE_LAYER|LAYER_CHANGE)\s*$",re.I)
NUMBERED = re.compile(rb"^;\s*layer num/total_layer_count\s*:\s*(\d+)",re.I)
CURA = re.compile(rb"^;\s*LAYER:\s*(\d+)",re.I)
COMMAND = re.compile(rb"^(?:N\d+\s*)?([GMT])0*(\d+)",re.I)
VALUE = re.compile(rb"([ESLXYIJ])\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+))",re.I)
DENSITY = {"PLA":1.24,"PETG":1.27,"ABS":1.04,"ASA":1.07,"TPU":1.21,"PA":1.14,"PC":1.2}


def parse(stream,meta,stop):
    # Sparse table includes priming as layer zero. Retractions create a debt
    # per tool, so the subsequent recovery is not counted a second time.
    lengths = defaultdict(float)
    retract = defaultdict(float)
    headers = {}
    declared = None
    # Priming can precede the first tool command. A default T0 would turn
    # these moves into a fictitious second filament when printing with T1+.
    tool=None
    first_tool=None
    layer=0
    paths=Paths()
    xy=[None,None]
    relative_xy=False
    relative = False
    epos, flow = 0., 1.
    boundary = None
    size = 0
    for line_no,raw in enumerate(iter(lambda: stream.readline(65537), b"")):
        size += len(raw)
        if len(raw)>65536 or size>512*1024**2 or len(lengths)>500000:
            raise AnalysisError("G-Code überschreitet das Analyselimit.")
        if line_no%2048==0 and stop.is_set():
            raise InterruptedError
        line = raw.strip()
        if not line:
            continue
        if line.startswith(b";"):
            if match:=TOTAL_LAYERS.match(line):
                declared=int(match[1])
                continue
            header = HEADER.match(line)
            if header:
                headers[header[1].decode().lower()]=re.split(r"\s*[,;]\s*",header[2].decode("utf8","replace"))
                continue
            if BOUNDARY.match(line):
                if boundary in (None,"change"):
                    boundary="change"
                    layer+=1
            elif (m:=NUMBERED.match(line)) and boundary in (None,"num"):
                boundary="num"
                layer=int(m[1])
            elif (m:=CURA.match(line)) and boundary in (None,"cura"):
                boundary="cura"
                layer=int(m[1])+1
            continue
        code = line.partition(b";")[0]
        match = COMMAND.match(code)
        if not match:
            continue
        prefix, n = match[1].upper(),int(match[2])
        if prefix==b"T":
            if n<64:
                tool=n
                if first_tool is None:
                    first_tool=n
                    retract[tool]=retract.pop(None,0.)
            continue
        if prefix==b"M" and n in (82,83):
            relative=n==83
            continue
        if prefix==b"M" and n not in (73,221):
            continue
        if prefix==b"G" and n in (90,91):
            relative_xy=n==91
            continue
        if prefix==b"G" and n not in (0,1,2,3,92):
            continue
        args={k.upper():float(v) for k,v in VALUE.findall(code)}
        if prefix==b"M":
            if n==73 and b"L" in args and boundary in (None,"m73") and args[b"L"]>0:
                boundary="m73"
                layer=int(args[b"L"])
            if n==221 and 0<=args.get(b"S",-1)<=500:
                flow=args[b"S"]/100
            continue
        start=tuple(xy)
        for i,k in enumerate((b"X",b"Y")):
            if k in args:
                xy[i]=args[k]+((xy[i] or 0) if relative_xy and n!=92 else 0)
        if b"E" not in args:
            continue
        pos=args[b"E"]
        if n==92:
            epos=pos
            continue
        if tool is None and layer>0:
            tool=next(iter(meta)) if len(meta)==1 else 0
            first_tool=tool
            retract[tool]=retract.pop(None,0.)
        delta=pos if relative else pos-epos
        epos=epos+delta if relative else pos
        if not math.isfinite(delta) or abs(delta)>100000:
            raise AnalysisError("Ungültige Extrusionslänge.")
        net=delta-retract[tool]
        retract[tool]=max(0.,-net)
        if net>0 and flow:
            lengths[tool,layer]+=net*flow
            if layer and not paths.full:
                try:
                    paths.add(layer,tool,start,tuple(xy),n,args)
                except (OSError,ValueError,OverflowError):
                    paths.full=True
                    paths.ranges.pop(layer,None)
    if not 1<=layer<=100000 or not lengths or max(k[1] for k in lengths)>layer:
        raise AnalysisError("Keine eindeutigen Layer oder Extrusionswege gefunden.")
    if first_tool is None:
        first_tool=next(iter(meta)) if len(meta)==1 else 0
    for key in list(lengths):
        if key[0] is None:
            lengths[first_tool,key[1]]+=lengths.pop(key)
    tools={}
    for t in sorted({k[0] for k in lengths}):
        profile=meta.get(t,{})
        def field(key,default=""):
            values=headers.get(key,[])
            return values[t] if t<len(values) else default
        def number(value):
            try:
                result=float(value)
                if math.isfinite(result) and result>0:
                    return result
            except (TypeError,ValueError):
                pass
            return 0.
        material=(profile.get("type") or field("filament_type"))[:32]
        color=(profile.get("color") or field("filament_colour"))[:7]
        sequence=sorted((l,mm) for (idx,l),mm in lengths.items() if idx==t)
        length=sum(mm for _,mm in sequence)
        grams=number(profile.get("used_g")) or number(field("filament used [g]"))
        diameter=number(field("filament_diameter")) or 1.75
        density=number(field("filament_density"))
        if grams:
            factor=grams*1000/length
            source="Slicer-Gewicht"
        else:
            source="Materialprofil" if density else "Richtwert"
            density=density or DENSITY.get(material.upper().split(" ")[0],1.24)
            factor=math.pi*(diameter/2)**2*density
        if not 0<factor<1000:
            raise AnalysisError("Materialprofil oder Slicer-Gewicht unplausibel.")
        layers,totals=[],[0.]
        for l,mm in sequence:
            layers.append(l)
            totals.append(totals[-1]+mm*factor)
        tools[t]=dict(material=material,color=color,source=source,layers=layers,totals=totals)
    if declared and declared!=layer:
        raise AnalysisError(f"G-Code widersprüchlich. Kopfzeile {declared} Layer, ausgewertet {layer}.")
    plan=Plan(layer,tools,paths)
    plan.declared=declared
    return plan


def summary(plan,done,mapping):
    count,tools=plan
    rows=[]
    for t,profile in tools.items():
        cumulative=profile["totals"]
        def total(n):
            return cumulative[bisect_right(profile["layers"],n)] if n>=0 else 0
        used=total(done) if done else 0
        last=used-total(done-1) if done else 0
        rows.append(dict(tool=t,slot=mapping.get(t),material=profile["material"],color=profile["color"],
                         source=profile["source"],used=round(used),last=round(last),
                         average=round(used/done) if done else 0,total=round(cumulative[-1])))
    return rows
