"""Sweep a low-poly cross-section along a horizontal or sloping facade path.

Coordinates: u along frontage, z above ground, depth inward from survey edge.
Open back is buried in masonry; only visible surface and two end caps emitted.
Each profile segment costs two triangles per span. The shared mesh builder
maps each face to an atlas tile. No operator per ornament.
"""
def sweep(front, path, profile, height, projection, material, back=.25, caps=True, allowed_overhang=0):
    if len(path)<2 or height<=0 or projection<=0 or not 0<=allowed_overhang<=.20 or projection>back+allowed_overhang+1e-8:
        raise ValueError("invalid sweep")
    t,n,a=front.t,front.n,front.a
    def point(u,z,d): return (a[0]+u*t[0]+d*n[0], a[1]+u*t[1]+d*n[1],z)
    def section(u,z):
        return [point(u,z+height*v,back-projection*d) for v,d in profile]
    sections=[section(u,z) for u,z in path]
    for left,right in zip(sections,sections[1:]):
        for i in range(len(profile)-1):
            front.m.face([left[i],right[i],right[i+1],left[i+1]],material)
    if caps:
        # Each height interval closes independently. Zero-height ledges have no cap area.
        for k,reverse in ((0,False),(-1,True)):
            u,z=path[k]
            for i,((v,d),(v2,d2)) in enumerate(zip(profile,profile[1:])):
                if v==v2: continue
                poly=[point(u,z+height*v,back),sections[k][i],sections[k][i+1],point(u,z+height*v2,back)]
                # Remove coincident vertices at zero projection.
                clean=[]
                for p in poly:
                    if p not in clean:clean.append(p)
                if len(clean)>=3:
                    front.m.face(list(reversed(clean)) if reverse else clean,material)
