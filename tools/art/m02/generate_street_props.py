"""Generate original low-poly NYC street furniture GLBs in Blender background mode.
Run: blender --background --python tools/art/m02/generate_street_props.py
No external dependencies. Does not modify existing world or source scenes.
"""
import bpy
import math
import json
from pathlib import Path
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "assets/models/street"
OUT.mkdir(parents=True, exist_ok=True)
manifest = []

def material(name, rgb):
    m = bpy.data.materials.get("M02_" + name) or bpy.data.materials.new("M02_" + name)
    m.diffuse_color = (*rgb, 1)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*rgb, 1)
    p.inputs["Roughness"].default_value = .85
    return m

iron = material("iron", (.065,.075,.075))
gray = material("galvanized", (.36,.39,.39))
red = material("hydrant", (.48,.055,.035))
yellow = material("signal", (.65,.38,.045))
black = material("rubber", (.025,.028,.025))
green = material("green", (.055,.16,.105))
white = material("glass", (.72,.74,.62))
concrete = material("concrete", (.32,.30,.26))
signal_red = material("signal_red", (.65,.025,.02))
signal_amber = material("signal_amber", (.7,.34,.02))
signal_green = material("signal_green", (.025,.48,.08))

def select_material(obj, mat):
    obj.data.materials.append(mat)
    return obj

def box(pos, size, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    o=bpy.context.object
    o.dimensions=size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return select_material(o, mat)

def cylinder(pos, radius, depth, mat, vertices=10):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=pos)
    return select_material(bpy.context.object, mat)

def rod(a,b,r,mat,vertices=8):
    a,b=Vector(a),Vector(b)
    o=cylinder((a+b)/2,r,(b-a).length,mat,vertices)
    o.rotation_euler=(b-a).to_track_quat("Z","Y").to_euler()
    return o

def begin():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

def finish(name, budget):
    meshes=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    assert meshes
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes: o.select_set(True)
    bpy.context.view_layer.objects.active=meshes[0]
    bpy.ops.object.join()
    o=bpy.context.object
    o.name=name
    bpy.context.scene.cursor.location=(0,0,0)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    o.data.calc_loop_triangles()
    tris=len(o.data.loop_triangles)
    assert tris<=budget, (name,tris,budget)
    corners=[o.matrix_world @ Vector(v) for v in o.bound_box]
    mins=[min(v[i] for v in corners) for i in range(3)]
    maxs=[max(v[i] for v in corners) for i in range(3)]
    assert abs(mins[2])<.005, (name,mins)
    path=OUT/(name+".glb")
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True)
    assert path.read_bytes()[:4]==b"glTF"
    manifest.append(dict(asset_id=name,path=str(path.relative_to(ROOT)),source="Original procedural geometry",license="Project-owned original asset",dimensions_m=[round(maxs[i]-mins[i],4) for i in (0,2,1)],axes="GLB X width, Y up, Z depth; front +Z",triangle_count=tris,triangle_budget=budget,texture_size=None,verification_status="generated; visual review pending"))

def hydrant():
    cylinder((0,0,.045),.19,.09,iron)
    cylinder((0,0,.38),.115,.58,red,12)
    cylinder((0,0,.65),.145,.09,red,12)
    cylinder((0,0,.735),.105,.08,red,12)
    cylinder((0,0,.795),.045,.04,iron,6)
    for x in (-1,1):
        rod((x*.08,0,.43),(x*.20,0,.43),.075,red)
        rod((x*.20,0,.43),(x*.23,0,.43),.082,iron)
    rod((0,-.07,.48),(0,-.19,.48),.085,red)
    rod((0,-.19,.48),(0,-.22,.48),.09,iron)

def streetlight():
    cylinder((0,0,.09),.16,.18,iron)
    cylinder((0,0,.45),.105,.65,iron)
    cylinder((0,0,3.0),.065,4.5,gray)
    rod((0,0,5.2),(0,-.55,5.65),.055,gray)
    rod((0,-.55,5.65),(0,-1.45,5.65),.055,gray)
    box((0,-1.48,5.6),(.31,.62,.13),gray)
    box((0,-1.48,5.52),(.24,.48,.04),white)

def traffic_signal():
    cylinder((0,0,.08),.17,.16,iron)
    cylinder((0,0,2.8),.085,5.5,gray)
    rod((0,0,5.4),(0,-2.4,5.4),.055,gray)
    box((0,-2.25,4.9),(.34,.28,.92),yellow)
    rod((0,-2.25,5.35),(0,-2.25,5.4),.05,iron)
    for z,mat in zip((5.19,4.9,4.61),(signal_red,signal_amber,signal_green)):
        rod((0,-2.4,z),(0,-2.43,z),.105,mat,12)
        box((0,-2.5,z+.125),(.25,.18,.045),black)

def trash_can():
    cylinder((0,0,.06),.255,.12,iron,12)
    cylinder((0,0,.45),.22,.78,black,12)
    for i in range(12):
        a=i*math.tau/12
        box((.23*math.cos(a),.23*math.sin(a),.43),(.038,.038,.68),gray)
    cylinder((0,0,.83),.255,.065,iron,12)
    cylinder((0,0,.87),.17,.025,black,12)

def dumpster():
    for x in (-.7,.7):
        for y in (-.38,.38):
            rod((x-.05,y,.12),(x+.05,y,.12),.12,black)
    box((0,0,.69),(1.85,1.0,1.0),green)
    box((0,0,1.25),(1.93,1.07,.12),black)
    for x in (-.9,.9):
        box((x,0,.84),(.10,1.05,.13),gray)
    for x in (-.55,0,.55):
        box((x,-.51,.7),(.045,.045,.78),green)

def bollard():
    cylinder((0,0,.045),.15,.09,iron)
    cylinder((0,0,.52),.085,.92,iron)
    cylinder((0,0,1.0),.09,.06,iron)

def planter():
    cylinder((0,0,.06),.34,.12,concrete,12)
    cylinder((0,0,.34),.38,.56,concrete,12)
    cylinder((0,0,.64),.31,.035,black,12)
    for i in range(7):
        a=i*math.tau/7
        rod((0,0,.65),(.27*math.cos(a),.27*math.sin(a),1.02),.07,green,5)

if __name__=="__main__":
    for name,fn,budget in [
        ("hydrant",hydrant,800),("streetlight",streetlight,500),
        ("traffic_signal",traffic_signal,700),("trash_can",trash_can,500),
        ("dumpster",dumpster,500),("bollard",bollard,250),("planter",planter,500)
    ]:
        begin()
        fn()
        finish(name,budget)
    (OUT/"ASSET_MANIFEST.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(json.dumps(manifest,indent=2))
