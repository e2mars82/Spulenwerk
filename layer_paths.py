"""Temporary, indexed XY extrusion paths. Only raster images leave the server."""
import io
import math
import re
import struct
import tempfile
import threading
from PIL import Image,ImageDraw

SEGMENT=struct.Struct("<Bffff")
PALETTE=("#57e4bb","#ffc572","#88baff","#ff89bb","#caa3ff")


class Plan(tuple):
    def __new__(cls,count,tools,paths):
        obj=super().__new__(cls,(count,tools))
        obj.paths=paths
        return obj


class Paths:
    def __init__(self):
        self.data=None
        self.ranges={}
        self.lock=threading.Lock()
        self.bounds=[math.inf,math.inf,-math.inf,-math.inf]
        self.full=False
        self.cache=(None,None)

    def __del__(self):
        if self.data:
            self.data.close()

    def add(self,layer,tool,start,end,cmd,args):
        if self.full or not 1<=layer<=100000 or not all(v is not None and abs(v)<10000 for v in (*start,*end)):
            return
        if start==end and cmd not in (2,3):
            return
        if not self.data:
            self.data=tempfile.TemporaryFile()
        pos=self.data.tell()
        span=self.ranges.setdefault(layer,[pos,pos])
        if pos!=span[1] or pos>=256*1024**2 or pos-span[0]>=4*1024**2:
            self.full=True
            self.ranges.pop(layer,None)
            return
        x,y=start
        if cmd in (2,3) and (b'I' in args or b'J' in args):
            cx,cy=x+args.get(b'I',0),y+args.get(b'J',0)
            radius=math.hypot(x-cx,y-cy)
            if 0<radius<10000:
                angle=math.atan2(y-cy,x-cx)
                direction=1 if cmd==3 else -1
                sweep=((math.atan2(end[1]-cy,end[0]-cx)-angle)*direction)%(2*math.pi)
                if start==end:
                    sweep=2*math.pi
                steps=min(96,1+int(sweep*radius/0.8))
                for i in range(1,steps):
                    a=angle+direction*sweep*i/steps
                    point=cx+radius*math.cos(a),cy+radius*math.sin(a)
                    self.segment(tool,(x,y),point)
                    x,y=point
        self.segment(tool,(x,y),end)
        span[1]=self.data.tell()

    def segment(self,tool,start,end):
        self.data.write(SEGMENT.pack(tool,*start,*end))
        b=self.bounds
        b[0]=min(b[0],start[0],end[0])
        b[1]=min(b[1],start[1],end[1])
        b[2]=max(b[2],start[0],end[0])
        b[3]=max(b[3],start[1],end[1])

    def render(self,layer,tools):
        if layer not in self.ranges:
            return None
        with self.lock:
            if self.cache[0]==layer:
                return self.cache[1]
            first,last=self.ranges[layer]
            self.data.seek(first)
            data=self.data.read(last-first)
            left,bottom,right,top=self.bounds
            scale=min(900/max(1,right-left),600/max(1,top-bottom))
            dx,dy=480-(right+left)*scale/2,320+(top+bottom)*scale/2
            image=Image.new("RGB",(960,640),"#0d1822")
            draw=ImageDraw.Draw(image)
            for x in range(0,960,40):
                draw.line((x,0,x,640),fill="#192d3a")
            for y in range(0,640,40):
                draw.line((0,y,960,y),fill="#192d3a")
            colors={}
            for t,profile in tools.items():
                color=profile["color"]
                colors[t]=color if re.fullmatch("#[0-9a-fA-F]{6}",color) and int(color[1:],16)>0x101010 else PALETTE[t%len(PALETTE)]
            for t,x,y,u,v in SEGMENT.iter_unpack(data):
                draw.line((dx+x*scale,dy-y*scale,dx+u*scale,dy-v*scale),fill=colors[t],width=3)
            out=io.BytesIO()
            image.resize((720,480),Image.Resampling.LANCZOS).save(out,"PNG")
            self.cache=(layer,out.getvalue())
            return self.cache[1]
