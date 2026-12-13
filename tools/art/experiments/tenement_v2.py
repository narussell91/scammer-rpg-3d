"""Blender 5.x architectural study. Run from Text Editor in Object Mode.
Local front = -Y, up = +Z. All measurements in meters by convention.
Only replaces the collection Tenement_V2; hides the earlier Tenement_Lab.
"""
import bpy
import math
from mathutils import Vector

SPEC = dict(width=8.0, depth=12.0, floors=5, ground_height=3.6,
            floor_height=2.9, bays=4, storefront=True,
            fire_escape=True, side_facade=False, side_bays=5)
NAME = 'Tenement_V2'
w,d,g,f = (SPEC[k] for k in ('width','depth','ground_height','floor_height'))
h = g+(SPEC['floors']-1)*f
assert w>=6 and d>=5 and g>=3 and f>=2.6 and SPEC['floors']>=3
assert SPEC['bays']>=2 and w/SPEC['bays']>=1.3
if SPEC['side_facade']:
    assert d/SPEC['side_bays']>=1.3
if bpy.context.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
old = bpy.data.collections.get(NAME)
if old:
    for obj in list(old.objects):
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if isinstance(data,bpy.types.Mesh) and data.users==0:
            bpy.data.meshes.remove(data)
    bpy.data.collections.remove(old)
previous = bpy.data.collections.get('Tenement_Lab')
if previous:
    previous.hide_viewport = True
    previous.hide_render = True
coll = bpy.data.collections.new(NAME)
bpy.context.scene.collection.children.link(coll)

def material(name, color, roughness=.85):
    name = 'V2_'+name
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = (*color,1)
    m.use_nodes = True
    n=m.node_tree.nodes; n.clear()
    s=n.new('ShaderNodeBsdfPrincipled'); s.location=(0,0)
    o=n.new('ShaderNodeOutputMaterial'); o.location=(320,0)
    s.inputs['Base Color'].default_value=(*color,1)
    s.inputs['Roughness'].default_value=roughness
    m.node_tree.links.new(s.outputs['BSDF'],o.inputs['Surface'])
    return m

brick=material('Brick',(.36,.12,.065))
stone=material('Stone',(.48,.41,.32))
iron=material('Iron',(.045,.05,.055))
glass=material('Glass',(.075,.13,.16),.45)
shop=material('Storefront',(.035,.07,.055))
roof=material('Roof',(.10,.10,.095))
# Project brick pattern using explicit per-face UVs measured in meters.
n=brick.node_tree.nodes; links=brick.node_tree.links
uv=n.new('ShaderNodeUVMap'); uv.uv_map='BrickUV'; uv.location=(-650,0)
b=n.new('ShaderNodeTexBrick'); b.location=(-400,0)
for key,value in {'Color1':(.30,.085,.045,1),'Color2':(.46,.17,.09,1),
                  'Mortar':(.22,.20,.17,1),'Scale':1.0,'Brick Width':.22,
                  'Row Height':.075,'Mortar Size':.004}.items():
    b.inputs[key].default_value=value
links.new(uv.outputs['UV'],b.inputs['Vector'])
links.new(b.outputs['Color'],n.get('Principled BSDF').inputs['Base Color'])

def box(name,pos,size,mat,yaw=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=pos)
    obj=bpy.context.object; obj.name=name; obj.dimensions=size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    obj.rotation_euler.z=yaw
    obj.data.materials.append(mat)
    coll.objects.link(obj)
    for c in list(obj.users_collection):
        if c!=coll: c.objects.unlink(obj)
    return obj

shell=box('Building shell',(0,0,h/2),(w,d,h),brick)
mesh=shell.data; uvmap=mesh.uv_layers.new(name='BrickUV')
for face in mesh.polygons:
    for i in face.loop_indices:
        p=mesh.vertices[mesh.loops[i].vertex_index].co
        uvmap.data[i].uv = ((p.x,p.y) if abs(face.normal.z)>.5 else
                            (p.y,p.z+h/2) if abs(face.normal.x)>.5 else
                            (p.x,p.z+h/2))
mesh.update()

# Facade-local coordinates: u across wall, v outward from wall, z upward.
# A side facade is the same component rotated 90 degrees around Z.
def facade(name, origin, yaw, width, bays, retail=False, escape=False):
    def point(u,v,z):
        return Vector((origin[0]+u*math.cos(yaw)+v*math.sin(yaw),
                       origin[1]+u*math.sin(yaw)-v*math.cos(yaw),z))
    def part(label,u,v,z,a,b,c,mat):
        return box(name+'_'+label,point(u,v,z),(a,b,c),mat,yaw)
    def beam(label,a,b,thick,mat=iron):
        p,q=point(*a),point(*b); delta=q-p
        ob=box(name+'_'+label,(p+q)/2,(thick,thick,delta.length),mat)
        ob.rotation_euler=delta.to_track_quat('Z','Y').to_euler()
        return ob
    def window(u,z,label):
        ww=min(1.15,width/bays*.65)
        part(label+'_surround',u,.05,z,ww+.18,.10,1.78,stone)
        part(label+'_glass',u,.12,z,ww,.045,1.56,glass)
        for off in (-ww/2,ww/2):
            part(label+'_jamb',u+off,.16,z,.055,.06,1.65,iron)
        for off in (-.79,0,.79):
            part(label+'_sash',u,.16,z+off,ww,.06,.055,iron)
        part(label+'_sill',u,.18,z-.90,ww+.30,.34,.12,stone)
    # Repeating windows. Two paired bays on the default four-window front.
    centers=[-width/2+(i+.5)*width/bays for i in range(bays)]
    if bays==4:
        centers=[width*k for k in (-.36,-.13,.13,.36)]
    for floor in range(SPEC['floors']-1):
        z=g+floor*f+1.45
        for i,u in enumerate(centers): window(u,z,f'F{floor+1}_W{i+1}')
    if retail:
        part('fascia',0,.13,g-.35,width-.28,.26,.52,shop)
        door=1.15; display=(width-door-1.0)/2
        for sign in (-1,1):
            u=sign*(door/2+.15+display/2)
            part('display',u,.10,1.55,display,.14,2.35,glass)
            for off in (-display/2,0,display/2):
                part('display_post',u+off,.20,1.55,.09,.10,2.48,shop)
            for z in (.34,2.77): part('display_frame',u,.20,z,display,.10,.10,shop)
        part('door_frame',0,.13,1.32,door,.25,2.64,shop)
        part('door_glass',0,.28,1.32,door-.18,.04,2.38,glass)
        part('handle',.39,.33,1.10,.06,.08,.24,stone)
        part('plinth',0,.11,.15,width-.3,.22,.30,stone)
    else:
        for i,u in enumerate(centers): window(u,1.65,f'Ground_W{i}')
    if not escape: return
    # Platforms span the central facade, with stairs alternating direction.
    half=width/2-.48; outer=1.42; inner=.12
    levels=[g+i*f+.40 for i in range(SPEC['floors']-1)]
    run=2*half-1.5; stair_w=.68; stair_v=.80
    steps=math.ceil(f/.19)
    for i,z in enumerate(levels):
        # Use separate slats rather than a solid slab; omit a stairwell strip
        # at the incoming upper landing. Keep an unobstructed rear walkway.
        part('rear_walkway',0,.32,z,2*half,.40,.09,iron)
        incoming_sign=1 if (i-1)%2==0 else -1
        opening_center=incoming_sign*run/2
        for j in range(math.ceil(2*half/.17)):
            u=-half+(j+.5)*(2*half/math.ceil(2*half/.17))
            if i>0 and abs(u-opening_center)<.45:
                continue
            part('grate_slat',u,.97,z,.095,.90,.065,iron)
        part('front_edge',0,outer,z,2*half,.08,.12,iron)
        part('top_rail',0,outer,z+.98,2*half,.055,.055,iron)
        for j in range(math.ceil(2*half/.22)+1):
            u=-half+j*2*half/math.ceil(2*half/.22)
            part('baluster',u,outer,z+.49,.035,.035,.98,iron)
        for u in (-half,half):
            part('side_rail',u,.77,z+.98,.055,1.30,.055,iron)
            for v in (.12,.55,.98,1.42): part('side_post',u,v,z+.49,.035,.035,.98,iron)
            beam('brace',(u,.12,z-.55),(u,outer,z),.055)
        if i==len(levels)-1: continue
        sign=1 if i%2==0 else -1
        start=-sign*run/2; end=sign*run/2
        for j in range(steps):
            t=(j+.5)/steps
            part('stair_tread',start+(end-start)*t,stair_v,z+f*t,
                 run/steps+.025,stair_w,.055,iron)
        for v in (stair_v-stair_w/2,stair_v+stair_w/2):
            beam('stringer',(start,v,z),(end,v,z+f),.095)
            beam('stair_handrail',(start,v,z+.85),(end,v,z+f+.85),.045)
            for t in (0,.25,.5,.75,1):
                u=start+(end-start)*t; zz=z+f*t
                beam('stair_post',(u,v,zz),(u,v,zz+.85),.035)

facade('Front',(0,-d/2),0,w,SPEC['bays'],SPEC['storefront'],SPEC['fire_escape'])
if SPEC['side_facade']:
    facade('Side',(w/2,0),math.pi/2,d,SPEC['side_bays'],False,False)
# Rear residential windows, with no street-facing retail.
facade('Rear',(0,d/2),math.pi,w,SPEC['bays'],False,False)
# Party walls remain blank; keep roof projections on the front/rear only.
box('Roof cap',(0,0,h+.08),(w,d+.22,.16),roof)
for sign in (-1,1):
    for dz,depth,height in ((-.30,.14,.10),(-.17,.24,.16),(-.045,.34,.10)):
        box('Cornice',(0,sign*(d/2+depth/2),h+dz),(w,depth,height),stone)
if SPEC['side_facade']:
    box('Side cornice',(w/2+.12,0,h-.17),(.24,d,.16),stone)
bpy.ops.object.select_all(action='DESELECT')
for obj in coll.objects: obj.select_set(True)
bpy.context.view_layer.objects.active=shell
print(f'{NAME}: {len(coll.objects)} mesh objects; {sum(len(o.data.polygons)*2 for o in coll.objects)} estimated triangles (quad faces).')
