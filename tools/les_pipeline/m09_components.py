"""Original, budget-conscious architectural components and diffuse atlas."""
import math,struct,zlib
from archetype_study import Mesh

# 16 tiles at 64 px per tile; one 256 px atlas. Original pixels, no photo transfer.
TILES={
 "red":((143,79,60),"brick"),"brown":((116,83,65),"brick"),
 "tan":((178,155,111),"brick"),"paint":((144,149,131),"painted"),
 "cream":((194,179,145),"plaster"),"stone":((143,131,110),"stone"),
 "black":((44,45,40),"paint"),"green":((47,67,50),"paint"),
 "wood":((92,57,40),"wood"),"blue":((50,65,71),"paint"),
 "gray":((91,91,82),"paint"),"glass":((54,70,75),"glass"),
 "warmglass":((92,82,60),"glass"),"roof":((66,63,57),"roof"),
 "shadow":((30,29,25),"paint"),"frieze":((139,124,95),"ornament"),
}
NAMES=list(TILES)
def atlas(path):
    rows=[]
    for y in range(256):
        row=bytearray([0])
        for x in range(256):
            key=NAMES[(y//64)*4+x//64];rgb,kind=TILES[key]
            X=max(2,min(61,x%64));Y=max(2,min(61,y%64))
            # Low-frequency original wear; stronger patches near material edges.
            cloud=((X//7*13+Y//9*19+(X//11)*(Y//13)*3)%17)-8
            streak=((X//4*11)%9-4)*(1 if Y>24 else .3)
            grain=(X*31+Y*23+X*Y*5)%9-4
            noise=cloud+streak+grain
            if kind=="brick":
                r=Y//4;c=(X+(4 if r%2 else 0))//8
                if Y%4==0 or (X+(4 if r%2 else 0))%8==0:
                    rgb=(117,107,91);noise*=.30
                else:noise+=((r*13+c*19)%17)-8+(4 if Y%4==1 else -3 if Y%4==3 else 0)
            elif kind in ("plaster","painted"):
                # Chunky scuffs/peeling patches; no photographic data.
                if (X//5*7+Y//6*11+(X//8)*(Y//8))%23<2:noise-=27
                if kind=="painted" and Y%9==0:noise-=10
            elif kind=="stone":
                noise*=.65;noise+=-9 if Y<5 or Y>58 else 0
            elif kind=="wood":
                noise+=((X//3)%5-2)*4
            elif kind=="glass":
                noise=grain*.25+(Y-32)*.32
                if (X+Y//2)%45<3:noise+=12
            elif kind=="roof":
                noise=(X//7*13+Y//8*11)%9-4
                if X%31==0 or Y%31==0:noise-=6
            elif kind=="ornament":
                # Flat relief motif echoes dentils; highlights/shadows baked in.
                if Y<9 or Y>54:noise-=24
                elif (X//8)%2==0:noise+=13
                else:noise-=15
            else:noise*=.45
            row.extend(max(0,min(255,round((v+noise)/8)*8)) for v in rgb)
        rows.append(bytes(row))
    def chunk(t,d):return struct.pack(">I",len(d))+t+d+struct.pack(">I",zlib.crc32(t+d)&0xffffffff)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">2I5B",256,256,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(b"".join(rows),9))+chunk(b"IEND",b""))
def uv(name,s,t):
    i=NAMES.index(name)
    return ((i%4*64+2+s*59)/256,1-(i//4*64+2+(1-t)*59)/256)

class DetailMesh(Mesh):
    def __init__(self):super().__init__(True)
    def face(self,pts,tile,coords=None):
        k=len(self.v);self.v.extend(pts);self.f.append(tuple(range(k,k+len(pts))))
        coords=coords or [(0,0),(1,0),(1,1),(0,1)][:len(pts)]
        self.uv.append([uv(tile,s,t) for s,t in coords])
    def large_wall(self,a,b,h,tile):
        w=math.dist(a,b);nx=max(1,math.ceil(w/2.7));nz=max(1,math.ceil(h/1.8))
        for i in range(nx):
            for j in range(nz):
                self.wall(a,b,w*i/nx,w*(i+1)/nx,h*j/nz,h*(j+1)/nz,0,tile)

class Front:
    def __init__(self,m,a,b,h,p):
        self.m=m;self.a=a;self.b=b;self.w=math.dist(a,b);self.h=h;self.p=p
        self.t=((b[0]-a[0])/self.w,(b[1]-a[1])/self.w);self.n=(-self.t[1],self.t[0])
    def rect(self,l,r,b,t,d,tex,repeat=False):
        self.m.wall(self.a,self.b,l,r,b,t,d,tex,repeat)
    def relief(self,l,r,b,t,tex,d=.035,back=.16):
        self.m.panel(self.a,self.b,l,r,b,t,d,back,tex)
    def shape(self,points,d,back,tex):
        # Convex planar polygon relief with 3/4 vertices, all inside survey edge.
        def p(u,z,v):return (self.a[0]+u*self.t[0]+v*self.n[0],self.a[1]+u*self.t[1]+v*self.n[1],z)
        xs=[u for u,z in points];zs=[z for u,z in points];w=max(xs)-min(xs);h=max(zs)-min(zs)
        front=[p(u,z,d) for u,z in points];rear=[p(u,z,back) for u,z in points]
        self.m.face(front,tex,[((u-min(xs))/w,(z-min(zs))/h) for u,z in points])
        for i in range(len(points)):
            j=(i+1)%len(points);self.m.face([front[i],rear[i],rear[j],front[j]],tex)

def cornice(f):
    w,h,p=f.w,f.h,f.p;trim=p["trim"];typ=p["cornice"]
    f.rect(0,w,h-.52,h,.12,p["wall"],True)
    if typ=="ornate":
        f.relief(.02,w-.02,h-.49,h-.39,trim,.055,.13)
        f.relief(.02,w-.02,h-.38,h-.19,"frieze",.025,.13)
        f.relief(.02,w-.02,h-.18,h-.055,trim,.005,.13)
        for k in range(int(w/.55)):
            x=.28+k*.55
            if x+.06<w:f.relief(x-.065,x+.065,h-.38,h-.24,trim,.012,.029)
    elif typ=="stepped":
        for low,high,dep in ((.42,.32,.085),(.30,.20,.045),(.18,.05,.005)):
            f.relief(.02,w-.02,h-low,h-high,trim,dep,.13)
    elif typ=="parapet":
        f.relief(.04,w-.04,h-.32,h-.21,trim,.025,.13)
        f.relief(.12,w-.12,h-.10,h-.02,p["wall"],.01,.13)
    else:
        f.relief(.02,w-.02,h-.19,h-.06,trim,.01,.13)

def storefront(f):
    w,p=f.w,f.p;g=p["base"];trim=p["trim"];shop=p["shop"]
    # Mirror only storefront layout, not window positions or survey.
    def rect(l,r,b,t,d,tex,rep=False):
        if p["entry_side"]=="right":l,r=w-r,w-l
        f.rect(l,r,b,t,d,tex,rep)
    def relief(l,r,b,t,tex,d=.025,back=.15):
        if p["entry_side"]=="right":l,r=w-r,w-l
        f.relief(l,r,b,t,tex,d,back)
    rect(0,w,0,g,.36,"shadow")
    rect(.04,w-.04,0,g,.34,shop)
    # Distinct residential entry: dark recessed aperture plus transom and kick panel.
    left=.32;end=1.18
    rect(left,end,.04,min(2.52,g-.44),.30,"shadow")
    rect(left+.09,end-.09,.14,1.05,.25,shop)
    rect(left+.09,end-.09,1.12,min(2.18,g-.72),.25,"warmglass")
    rect(left+.09,end-.09,min(2.23,g-.67),min(2.48,g-.48),.23,"glass")
    relief(.08,.31,.12,g-.22,trim)
    relief(end,end+.17,.12,g-.22,trim)
    relief(w-.30,w-.08,.12,g-.22,trim)
    start=end+.19;stop=w-.31;available=stop-start
    # Actual separate retail door; not a confirmed real-world business entrance.
    width=min(.95,available*.22);mid=(start+stop)/2
    if p["shop_style"]=="recessed":door0=mid-width/2
    elif p["shop_style"]=="wide":door0=stop-width-.06
    else:door0=start+.08
    door1=door0+width
    rect(door0,door1,.04,g-.72,.30,"shadow")
    rect(door0+.07,door1-.07,.12,.52,.23,shop)
    rect(door0+.07,door1-.07,.55,g-.87,.23,"glass")
    relief(door0+.03,door0+.08,.05,g-.75,shop,.08,.21)
    relief(door1-.08,door1-.03,.05,g-.75,shop,.08,.21)
    for l,r in ((start,door0),(door1,stop)):
        if r-l<.25:continue
        rect(l+.04,r-.04,.53,g-.82,.22,"glass")
        rect(l+.04,r-.04,.15,.49,.12,shop)
        rect(l+.04,r-.04,g-1.20,g-1.13,.09,shop)
        # Flat dark horizontal / vertical bars preserve low tris.
        if p["shop_style"]!="wide":
            for k in range(1,max(1,math.ceil((r-l)/1.25))):
                u=l+(r-l)*k/max(1,math.ceil((r-l)/1.25))
                rect(u-.038,u+.038,.53,g-.82,.08,shop)
        if p["shop_style"]=="traditional":rect(l+.04,r-.04,1.25,1.32,.08,shop)
        relief(l+.02,r-.02,.48,.56,trim,.035,.14)
    # Blank sign fascia with trim; no invented business signage.
    relief(start,stop,g-.70,g-.30,shop,.025,.16)
    relief(start,stop,g-.75,g-.69,trim,.014,.16)
    relief(.04,w-.04,g-.21,g-.035,trim,.006,.16)

def windows(f):
    p=f.p;w=f.w;g=p["base"];h=f.h;trim=p["trim"];wall=p["wall"]
    pitch=(h-.52-g)/p["stories"]
    for i in range(p["stories"]):
        lo=g+i*pitch;hi=lo+pitch
        # Exact fit to surveyed roof; width and ornament scaled to available bay.
        centers=[w*(k+1)/(p["bays"]+1) for k in range(p["bays"])]
        ww=min(1.46 if p["bays"]==2 else 1.16,w/(p["bays"]+1)*.64);wh=min(1.83,pitch*.62)
        bottom=lo+(pitch-wh)*.40;top=bottom+wh
        f.rect(0,w,lo,bottom,.17,wall,True);f.rect(0,w,top,hi,.17,wall,True)
        edge=0
        for k,u in enumerate(centers):
            l=u-ww/2;r=u+ww/2
            f.rect(edge,l,bottom,top,.17,wall,True);edge=r
            f.m.reveal(f.a,f.b,l,r,bottom,top,.17,.32,trim)
            f.rect(l,r,bottom,top,.32,"shadow")
            glaze="warmglass" if (i+k)%5==0 else "glass"
            f.rect(l+.075,r-.075,bottom+.08,top-.08,.29,glaze)
            f.rect(l+.075,r-.075,bottom+wh*.5-.032,bottom+wh*.5+.032,.25,p["shop"])
            if (i+k)%3==0:f.rect(u-.027,u+.027,bottom+.08,top-.08,.25,p["shop"])
            f.relief(l-.12,r+.12,bottom-.13,bottom-.03,trim,.014,.19)
            # Broad shadowed lintels; wedge and arch expressed with flat angular facets.
            style=p["lintel"]
            if style in ("pediment","arched"):
                f.relief(l-.12,r+.12,top+.015,top+.095,trim,.035,.19)
                ht=.13 if style=="pediment" else .09
                if style=="pediment":
                    pts=[(l-.12,top+.10),(r+.12,top+.10),(u,top+.10+ht)]
                    f.shape(pts,.018,.17,trim)
                else:
                    pts=[(l-.12,top+.095),(u-.24,top+.095+ht),(u+.24,top+.095+ht),(r+.12,top+.095)]
                    # reverse to maintain outward-facing order
                    f.shape(list(reversed(pts)),.018,.17,trim)
            else:
                f.relief(l-.10,r+.10,top+.015,top+.125,trim,.03,.19)
                if style=="keystone":f.relief(u-.10,u+.10,top+.04,top+.21,trim,.008,.04)
            # Low-poly casing and recessed sash surround on every building.
            casing=p["trim"] if p["cornice"]=="ornate" else p["wall"]
            f.relief(l-.10,l-.018,bottom+.015,top-.005,casing,.068,.18)
            f.relief(r+.018,r+.10,bottom+.015,top-.005,casing,.068,.18)
            # Shallow masonry spandrel / sill shadow band, not extra facade depth.
            f.relief(l-.04,r+.04,bottom-.22,bottom-.155,wall,.085,.18)
        f.rect(edge,w,bottom,top,.17,wall,True)
        if i==0 or p["cornice"]=="ornate":f.relief(.05,w-.05,lo+.014,lo+.07,trim,.045,.18)

def facade(m,a,b,h,p):
    f=Front(m,a,b,h,p)
    # Full inset backing and side closure strips. Relief never projects beyond edge.
    f.rect(0,f.w,0,h,.37,"shadow")
    f.rect(0,.055,0,h,0,p["wall"])
    f.rect(f.w-.055,f.w,0,h,0,p["wall"])
    storefront(f);windows(f);cornice(f)
