"""Architectural facade composition: typed catalog + shared molding sweep."""
import math
from m09_components import Front, storefront
from molding import sweep

CROWN_BAND=.78
def molding(f,catalog,part,path,material,back=.25,caps=True,allowed_overhang=0):
    sweep(f,path,catalog["profiles"][part["profile"]],part["height"],part["depth"]+allowed_overhang,material,back,caps,allowed_overhang)

def cornice(f,catalog,style):
    w,h=f.w,f.h; part=style["cornice"]; trim=part["material"]
    f.rect(0,w,h-CROWN_BAND,h,.25,f.p["wall"],True)
    # Distinct crown, deep frieze and lower bed molding, all recessed from surveyed edge.
    top=h-.025; crown_bottom=top-part["height"]; low=crown_bottom-part["frieze_height"]
    molding(f,catalog,part,[(.12,crown_bottom),(w-.12,crown_bottom)],trim,allowed_overhang=part["overhang"])
    f.relief(.10,w-.10,low,crown_bottom,trim,.075,.25)
    if part["id"]!="masonry_parapet":
        molding(f,catalog,{"profile":"lip","height":.085,"depth":.18},[(.04,low-.085),(w-.04,low-.085)],trim)
    count=part["brackets"]
    if count:
        # Large brackets establish rhythm, decorative frieze panels between them.
        xs=[.23+(w-.46)*k/(count-1) for k in range(count)]
        for x in xs:
            f.relief(x-.095,x+.095,low-.07,crown_bottom+.025,trim,-min(.08,part["overhang"]),.075)
            f.relief(x-.13,x+.13,crown_bottom-.065,crown_bottom+.06,trim,-min(.12,part["overhang"]),.075)
        for l,r in zip(xs,xs[1:]):
            f.rect(l+.20,r-.20,low+.075,crown_bottom-.065,.069,"frieze")
    if part["dentils"]:
        # Fine dentils are a painted band, not hundreds of cubes.
        for k in range(max(1,math.ceil(w/.65))):
            l=w*k/math.ceil(w/.65); r=w*(k+1)/math.ceil(w/.65)
            f.rect(l+.02,r-.02,crown_bottom-.075,crown_bottom-.025,.062,"frieze")

def windows(f,catalog,style):
    p=f.p;w=f.w;g=p["base"];h=f.h;trim=p["trim"];wall=p["wall"]
    pitch=(h-CROWN_BAND-g)/p["stories"]
    for i in range(p["stories"]):
        lo=g+i*pitch;hi=lo+pitch
        centers=[w*(k+1)/(p["bays"]+1) for k in range(p["bays"])]
        ww=min(1.46 if p["bays"]==2 else 1.16,w/(p["bays"]+1)*.64)
        wh=min(1.83,pitch*.58)
        bottom=lo+(pitch-wh)*.43;top=bottom+wh
        # Deep enough to read the silhouette of the masonry molding, but not off-lot.
        f.rect(0,w,lo,bottom,.25,wall,True);f.rect(0,w,top,hi,.25,wall,True)
        edge=0
        for k,u in enumerate(centers):
            l=u-ww/2;r=u+ww/2
            f.rect(edge,l,bottom,top,.25,wall,True);edge=r
            f.m.reveal(f.a,f.b,l,r,bottom,top,.25,.35,trim)
            f.rect(l,r,bottom,top,.35,"shadow")
            f.rect(l+.075,r-.075,bottom+.08,top-.08,.32,"warmglass" if (i+k)%5==0 else "glass")
            f.rect(l+.075,r-.075,bottom+wh*.5-.032,bottom+wh*.5+.032,.29,p["shop"])
            if (i+k)%3==0:f.rect(u-.027,u+.027,bottom+.08,top-.08,.29,p["shop"])
            # Molded sill and hood; the masonry is behind the section, not a texture illusion.
            sill=style["sill"];ext=sill["extension"]
            molding(f,catalog,sill,[(l-ext,bottom-sill["height"]),(r+ext,bottom-sill["height"])],trim)
            if sill["corbels"]:
                for x in (l+.045,r-.045):
                    f.relief(x-.055,x+.055,bottom-sill["height"]-.095,bottom-sill["height"]+.015,trim,.10,.25)
            head=style["window_head"];ext=head["extension"];base=top+.012
            left,right=l-ext,r+ext
            path=[(left,base),(right,base)]
            if head["shape"]=="segmental":
                path=[(left,base),(u-ww*.26,base+.085),(u+ww*.26,base+.085),(right,base)]
            elif head["shape"]=="pediment":
                path=[(left,base),(u,base+.15),(right,base)]
            molding(f,catalog,head,path,trim)
            f.rect(left,right,top-.005,top+.012,.248,"shadow")
            # Casing and sash independent of hood and sill.
            surround=style["surround"];width=surround["width"];depth=.25-surround["depth"]
            casing=wall if surround["id"]=="minimal" else trim
            f.relief(l-width,l-.015,bottom+.02,top-.005,casing,depth,.25)
            f.relief(r+.015,r+width,bottom+.02,top-.005,casing,depth,.25)
            if surround["id"]=="layered":
                # Inset narrow painted bands preserve silhouette/readability without more geometry.
                f.rect(l-width+.015,l-width+.035,bottom+.025,top-.01,depth-.004,"frieze")
                f.rect(r+width-.035,r+width-.015,bottom+.025,top-.01,depth-.004,"frieze")
        f.rect(edge,w,bottom,top,.25,wall,True)
        if i==0 and style["stringcourse"]=="base":
            molding(f,catalog,{"profile":"square","height":.08,"depth":.15},[(.04,lo+.02),(w-.04,lo+.02)],trim)

def facade(m,a,b,h,p,catalog,style):
    f=Front(m,a,b,h,p)
    f.rect(0,f.w,0,h,.37,"shadow")
    f.rect(0,.055,0,h,0,p["wall"])
    f.rect(f.w-.055,f.w,0,h,0,p["wall"])
    storefront(f); windows(f,catalog,style);cornice(f,catalog,style)
