"""M02 repeatable environment asset build. Run in disposable background Blender.
Produces building variants from approved studies plus modular shop and street details.
No geographic placement, characters, or changes to existing scenes.
"""
import bpy, math, json, random, tempfile
from pathlib import Path
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/"assets/models/environment"
OUT.mkdir(parents=True,exist_ok=True)
TEX=ROOT/"assets/textures/environment"
TEX.mkdir(parents=True,exist_ok=True)
manifest=[]
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def mat(name,c):
    m=bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color=(*c,1); m.use_nodes=True
    s=m.node_tree.nodes.get("Principled BSDF")
    s.inputs["Base Color"].default_value=(*c,1)
    s.inputs["Roughness"].default_value=.88
    return m
def box(name,p,size,m):
    bpy.ops.mesh.primitive_cube_add(size=1,location=p)
    o=bpy.context.object; o.name=name; o.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    o.data.materials.append(m); return o
def cyl(name,p,r,h,m,n=10):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n,radius=r,depth=h,location=p)
    o=bpy.context.object;o.name=name;o.data.materials.append(m);return o
def rod(name,a,b,r,m):
    a,b=Vector(a),Vector(b); o=cyl(name,(a+b)/2,r,(b-a).length,m,8)
    o.rotation_euler=(b-a).to_track_quat("Z","Y").to_euler();return o
def ico(name,p,r,m):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1,radius=r,location=p)
    o=bpy.context.object;o.name=name;o.data.materials.append(m);return o
def texture(name,kind,base,seed):
    # Original repeating sRGB colors, no directional shadows.
    rng=random.Random(seed); n=256; pixels=[]
    for y in range(n):
        for x in range(n):
            xx=(x+(32 if (y//16)%2 else 0))%64
            mortar=kind=="brick" and (xx<2 or y%16<2)
            c=(.42,.39,.35) if mortar else base
            variation=rng.uniform(-.035,.035)
            if kind=="brick" and not mortar:
                variation+=.035*math.sin((x+(32 if (y//16)%2 else 0))//64*17+y//16*11)
            if kind=="concrete" and (x<2 or y<2): variation-=.09
            pixels.extend([max(0,min(1,v+variation)) for v in c]+[1])
    image=bpy.data.images.new(name,width=n,height=n,alpha=False)
    image.pixels.foreach_set(pixels); image.filepath_raw=str(TEX/(name+".png"));image.file_format="PNG";image.save();image.pack()
    return image
def use_texture(m,img,uv_name=None,scale=(1,1)):
    nodes=m.node_tree.nodes; links=m.node_tree.links
    for node in list(nodes):
        if node.type not in {"BSDF_PRINCIPLED","OUTPUT_MATERIAL"}: nodes.remove(node)
    t=nodes.new("ShaderNodeTexImage");t.image=img;t.interpolation="Closest";t.extension="REPEAT"
    if uv_name:
        uv=nodes.new("ShaderNodeUVMap");uv.uv_map=uv_name
        links.new(uv.outputs["UV"],t.inputs["Vector"])
    links.new(t.outputs["Color"],nodes.get("Principled BSDF").inputs["Base Color"])
def finish(name,objects,budget,kind,notes=""):
    objects=[o for o in objects if o.type=="MESH"]
    assert objects,name
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
    bpy.ops.object.join();o=bpy.context.object;o.name=name
    bpy.context.scene.cursor.location=(0,0,0)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    # Join can leave the render UV on a non-brick map. Buildings authored
    # BrickUV in meters; that layer has to stay active or the glTF bakes
    # the wrong coordinates and Godot shows stretched brick.
    brick_uv=o.data.uv_layers.get("BrickUV")
    if brick_uv:
        o.data.uv_layers.active=brick_uv
        brick_uv.active_render=True
    if kind=="building":
        assert brick_uv is not None, (name, [layer.name for layer in o.data.uv_layers])
    elif any(slot.material and slot.material.node_tree and any(n.type=="TEX_IMAGE" for n in slot.material.node_tree.nodes) for slot in o.material_slots):
        assert o.data.uv_layers.active is not None, name
    o.data.calc_loop_triangles(); tris=len(o.data.loop_triangles)
    assert tris<=budget,(name,tris,budget)
    points=[o.matrix_world@Vector(v) for v in o.bound_box]
    lo=[min(p[i] for p in points) for i in range(3)]
    hi=[max(p[i] for p in points) for i in range(3)]
    path=OUT/(name+".glb")
    bpy.ops.export_scene.gltf(filepath=str(path),export_format="GLB",use_selection=True,export_yup=True)
    assert path.read_bytes()[:4]==b"glTF"
    manifest.append(dict(asset_id=name,path=str(path.relative_to(ROOT)),category=kind,source="Original procedural project geometry",license="Project-owned original asset",dimensions_m=[round(hi[i]-lo[i],3) for i in (0,2,1)],triangle_count=tris,triangle_budget=budget,material_slots=len(o.data.materials),texture_size=256 if kind=="building" else None,verification_status="generated; visual review pending",notes=notes))
def building(name,corner,width,depth,floors,brick_color,shop_color,side):
    reset()
    # Execute approved source with a narrow, explicit configuration substitution.
    import ast
    source=ROOT/"tools/art/experiments"/("corner_building_study.py" if corner else "tenement_v3.py")
    tree=ast.parse(source.read_text(),filename=str(source))
    spec=next(n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="SPEC" for t in n.targets))
    values=dict(width=width,depth=depth,floors=floors)
    if corner: values.update(residential_entry_side="front_"+side)
    else: values.update(residential_entry_side=side,bays=3 if width<8.5 else 4)
    for kw in spec.value.keywords:
        if kw.arg in values:kw.value=ast.Constant(values[kw.arg])
    ast.fix_missing_locations(tree)
    ns={"__name__":"__main__","__file__":str(source)}
    exec(compile(tree,str(source),"exec"),ns)
    brick=ns["brick"]; shop=ns["shop"]
    img=texture(name+"_brick","brick",brick_color,42)
    # Source UVs are meters. Tile 4 brick widths over 0.88m and 16 rows over 1.2m.
    for o in ns["coll"].objects:
        if o.type!="MESH":continue
        uv=o.data.uv_layers.get("BrickUV")
        if uv:
            o.data.uv_layers.active=uv
            uv.active_render=True
            for l in uv.data:l.uv=(l.uv.x/.88,l.uv.y/1.2)
    use_texture(brick,img,"BrickUV")
    shop.diffuse_color=(*shop_color,1)
    shop.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value=(*shop_color,1)
    finish(name,list(ns["coll"].objects),24000,"building","Rectangular reference archetype; front +Z in Godot, footprint not surveyed. Preserve geographic collision separately.")
def props(name):
    reset()
    iron=mat("iron",(.055,.06,.065)); stone=mat("stone",(.4,.38,.34))
    green=mat("green",(.09,.22,.10)); brown=mat("wood",(.23,.13,.075))
    blue=mat("glass",(.10,.22,.25)); cream=mat("cream",(.72,.65,.48))
    red=mat("red",(.5,.07,.04)); gray=mat("gray",(.32,.35,.35))
    if name=="tree":
        cyl("trunk",(0,0,1.25),.14,2.5,brown)
        for i in range(5):
            a=i*math.tau/5
            p=(.65*math.cos(a),.65*math.sin(a),2.8+.25*(i%2))
            rod("branch",(0,0,1.7),p,.065,brown);ico("canopy",p,.85,green)
        ico("crown",(0,0,3.6),.9,green)
    elif name=="bench":
        for x in (-.7,.7):
            for y in (-.2,.2):box("leg",(x,y,.22),(.08,.08,.44),iron)
            rod("back support",(x,.2,.4),(x,.27,.9),.035,iron)
        for i in range(5):box("seat",(0,-.22+i*.11,.45),(1.8,.095,.07),brown)
        for i in range(3):box("back",(0,.27,.64+i*.11),(1.8,.07,.095),brown)
    elif name=="bike_rack":
        for x in (-.35,.35):rod("upright",(x,0,0),(x,0,.8),.035,gray)
        rod("top",(-.35,0,.8),(.35,0,.8),.035,gray)
    elif name=="street_sign":
        cyl("post",(0,0,1.65),.045,3.3,gray)
        box("blade",(0,0,3.05),(.85,.045,.22),green)
        box("blade2",(0,0,3.28),(.045,.85,.22),green)
    elif name=="outdoor_dining":
        for x in (-1.5,1.5):
            for y in (-.8,.8):box("post",(x,y,1.25),(.09,.09,2.5),iron)
        box("roof",(0,0,2.53),(3.2,1.8,.10),gray)
        for x in (-1.5,1.5):box("end panel",(x,0,.43),(.08,1.6,.86),brown)
        box("street panel",(0,-.8,.43),(3,.08,.86),brown)
        for x in (-.75,.75):
            cyl("table pedestal",(x,0,.37),.055,.74,iron)
            box("table",(x,0,.77),(.65,.65,.06),brown)
    elif name=="window_ac":
        box("housing",(0,0,.23),(.68,.56,.46),cream)
        for i in range(8):box("vent",(0,-.29,.08+i*.041),(.56,.022,.017),gray)
    elif name=="awning":
        o=box("canopy",(0,-.48,.23),(3,.98,.08),green);o.rotation_euler.x=.18
        box("valance",(0,-.94,.12),(3,.06,.24),green)
        for x in (-1.4,1.4):rod("brace",(x,0,.04),(x,-.85,.15),.025,iron)
    elif name=="rollup_shutter":
        box("panel",(0,0,1.35),(2.8,.08,2.7),gray)
        for i in range(30):box("slat",(0,-.055,.045+i*.09),(2.8,.025,.025),iron)
        for x in (-1.43,1.43):box("guide",(x,0,1.35),(.06,.13,2.7),gray)
    elif name in ("boutique_front","bodega_front","restaurant_front"):
        color={"boutique_front":iron,"bodega_front":red,"restaurant_front":green}[name]
        box("signband",(0,0,2.95),(5,.18,.5),color)
        for x in (-2.45,-.6,.6,2.45):box("post",(x,0,1.37),(.10,.2,2.74),color)
        for x in (-1.52,1.52):
            box("display",(x,0,1.48),(1.75,.08,2.35),blue)
            box("base",(x,0,.16),(1.75,.2,.32),stone)
        box("door",(0,0,1.3),(1.1,.12,2.6),color)
        box("door glass",(0,-.07,1.55),(.9,.04,1.7),blue)
        if name=="restaurant_front":box("awning",(0,-.48,2.7),(5,.95,.12),green)
        if name=="bodega_front":
            for i in range(6):box("display crate",(-2+i*.35,-.4,.22),(.31,.45,.44),brown)
    elif name=="sidewalk_tile":
        m=mat("paving",(.5,.48,.43));img=texture("concrete","concrete",(.5,.48,.43),41)
        use_texture(m,img);box("sidewalk",(0,0,.075),(2,2,.15),m)
    elif name=="curb":
        box("curb",(0,0,.09),(2,.18,.18),stone)
    elif name=="road_tile":
        m=mat("asphalt",(.21,.21,.20));img=texture("asphalt","noise",(.21,.21,.20),43)
        use_texture(m,img);box("road",(0,0,.025),(4,4,.05),m)
    else:raise ValueError(name)
    finish(name,list(bpy.context.scene.objects),2000,"environment_prop","Generic modular asset; signs intentionally blank; facade modules mount to host geometry.")
if __name__=="__main__":
    for args in [
        ("tenement_red",False,10.5,12.,5,(.51,.24,.16),(.04,.09,.065),"right"),
        ("tenement_brown",False,8.,14.,4,(.36,.23,.18),(.17,.07,.04),"left"),
        ("tenement_painted",False,11.,15.,6,(.68,.63,.53),(.06,.12,.17),"right"),
        ("tenement_dark",False,12.,16.,5,(.32,.16,.12),(.06,.065,.07),"left"),
        ("corner_red",True,11.,17.,5,(.53,.25,.18),(.04,.09,.065),"right"),
        ("corner_brown",True,12.,18.,6,(.39,.25,.18),(.13,.08,.04),"left"),
    ]:building(*args)
    for name in ("tree","bench","bike_rack","street_sign","outdoor_dining","window_ac","awning","rollup_shutter","boutique_front","bodega_front","restaurant_front","sidewalk_tile","curb","road_tile"):props(name)
    (OUT/"ASSET_MANIFEST.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print("Generated",len(manifest),"environment assets")
