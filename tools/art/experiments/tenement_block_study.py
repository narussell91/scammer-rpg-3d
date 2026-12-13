"""Five-building streetscape study derived from tenement_v3.py.
Run in Blender Object Mode. Replaces only its own generated collections.
Frontages align at Y=0, +X runs along street. Not geographic data.
"""
import bpy
import math
import random
from mathutils import Vector

BASE = dict(width=10.5, depth=12., floors=5, ground_height=3.8,
            floor_height=2.9, bays=4, storefront=True,
            residential_entry_side='right', residential_entry_width=1.7,
            fire_escape=True, side_facade=False, side_bays=5)
# Brick colors 1/2, mortar, storefront (linear RGB).
PALETTES = {
    'red': ((.30,.085,.045),(.46,.17,.09),(.22,.20,.17),(.035,.07,.055)),
    'brown': ((.17,.065,.038),(.26,.115,.065),(.17,.15,.13),(.085,.045,.03)),
    'painted': ((.48,.40,.29),(.55,.47,.36),(.42,.36,.27),(.05,.075,.095)),
    'rust': ((.34,.12,.07),(.42,.19,.11),(.20,.17,.14),(.12,.045,.035)),
    'dark': ((.15,.055,.035),(.24,.085,.05),(.16,.14,.12),(.04,.04,.045)),
}
LOTS = [
    dict(width=10.5, floors=5, palette='red', seed=42),
    dict(width=8., depth=14., floors=4, bays=3, palette='brown', seed=43, residential_entry_side='left'),
    dict(width=11., depth=13., floors=6, palette='painted', seed=44, fire_escape=False),
    dict(width=9., depth=11., floors=5, palette='rust', seed=45, residential_entry_side='left'),
    dict(width=12., depth=15., floors=5, bays=5, palette='dark', seed=46, side_facade=True),
]
ROOT='Tenement_Block_Study'
if bpy.context.mode!='OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
old=bpy.data.collections.get(ROOT)
if old:
    for child in list(old.children):
        for obj in list(child.objects):
            mesh=obj.data
            bpy.data.objects.remove(obj,do_unlink=True)
            if isinstance(mesh,bpy.types.Mesh) and mesh.users==0: bpy.data.meshes.remove(mesh)
        bpy.data.collections.remove(child)
    bpy.data.collections.remove(old)
for name in ('Tenement_Lab','Tenement_V2','Tenement_V3'):
    previous=bpy.data.collections.get(name)
    if previous: previous.hide_viewport=True; previous.hide_render=True
root=bpy.data.collections.new(ROOT)
bpy.context.scene.collection.children.link(root)

def generate_building(SPEC, index, x, palette_name, seed):
    palette=PALETTES[palette_name]
    rng=random.Random(seed)
    coll=bpy.data.collections.new(f'Block_Lot_{index:02d}')
    root.children.link(coll)
    w,d,g,f=(SPEC[k] for k in ('width','depth','ground_height','floor_height'))
    h=g+(SPEC['floors']-1)*f
    assert w>=7 and d>=5 and g>=3.2 and f>=2.7 and SPEC['floors']>=3
    assert SPEC['residential_entry_side'] in ('left','right')
    assert 1.2<=SPEC['residential_entry_width']<=w-4.5
    assert SPEC['bays']>=2 and w/SPEC['bays']>=1.4
    if SPEC['side_facade']: assert d/SPEC['side_bays']>=1.4
    def material(name,color,roughness=.85):
        name='Block_'+palette_name+'_'+name
        m=bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.diffuse_color=(*color,1); m.use_nodes=True
        n=m.node_tree.nodes; n.clear()
        s=n.new('ShaderNodeBsdfPrincipled'); s.location=(0,0)
        o=n.new('ShaderNodeOutputMaterial'); o.location=(320,0)
        s.inputs['Base Color'].default_value=(*color,1)
        s.inputs['Roughness'].default_value=roughness
        m.node_tree.links.new(s.outputs['BSDF'],o.inputs['Surface'])
        return m
    brick=material('Brick',palette[0])
    stone=material('Stone',(.48,.41,.32))
    iron=material('Iron',(.045,.05,.055))
    glass=material('Glass',(.075,.13,.16),.45)
    shop=material('Storefront',palette[3])
    roof=material('Roof',(.10,.10,.095))
    glass_variants=[glass,material('Glass dark',(.035,.055,.065),.5),material('Glass muted',(.16,.18,.17),.6)]
    door_mat=material('Tenant door',(.075,.052,.035))
    recess=material('Shadow',(.025,.023,.020))
    brass=material('Brass',(.40,.27,.10),.45)
    n=brick.node_tree.nodes; links=brick.node_tree.links
    uv=n.new('ShaderNodeUVMap'); uv.uv_map='BrickUV'; uv.location=(-650,0)
    b=n.new('ShaderNodeTexBrick'); b.location=(-400,0)
    for key,val in {'Color1':(*palette[0],1),'Color2':(*palette[1],1),'Mortar':(*palette[2],1),'Scale':1.,'Brick Width':.22,'Row Height':.075,'Mortar Size':.004}.items(): b.inputs[key].default_value=val
    links.new(uv.outputs['UV'],b.inputs['Vector']); links.new(b.outputs['Color'],n.get('Principled BSDF').inputs['Base Color'])

    def box(name,pos,size,mat,yaw=0):
        # Direct mesh construction avoids repeated operator overhead.
        a,b,c=(v/2 for v in size)
        verts=[(-a,-b,-c),(a,-b,-c),(a,b,-c),(-a,b,-c),(-a,-b,c),(a,-b,c),(a,b,c),(-a,b,c)]
        faces=[(3,2,1,0),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)]
        mesh=bpy.data.meshes.new(name); mesh.from_pydata(verts,[],faces); mesh.update()
        obj=bpy.data.objects.new(name,mesh); coll.objects.link(obj)
        obj.location=pos; obj.rotation_euler.z=yaw; mesh.materials.append(mat)
        if mat==brick:
            uvmap=mesh.uv_layers.new(name='BrickUV')
            for face in mesh.polygons:
                for i in face.loop_indices:
                    p=mesh.vertices[mesh.loops[i].vertex_index].co+Vector(pos)
                    uvmap.data[i].uv=((p.x,p.y) if abs(face.normal.z)>.5 else (p.y,p.z) if abs(face.normal.x)>.5 else (p.x,p.z))
        return obj

    # Ground floor front wall is segmented to create a genuine shallow entry recess.
    # The upper shell remains a single volume; no interior is modeled.
    entry_w=SPEC['residential_entry_width']; sign=1 if SPEC['residential_entry_side']=='right' else -1
    entry_u=sign*(w/2-entry_w/2-.22)
    opening_w=entry_w-.34
    left=entry_u-opening_w/2; right=entry_u+opening_w/2
    shell=box('Upper shell',(0,0,(g+h)/2),(w,d,h-g),brick)
    box('Ground core',(0,.24,g/2),(w,d-.48,g),brick)
    for a,b in [(-w/2,left),(right,w/2)]:
        if b>a: box('Ground front pier',((a+b)/2,-d/2+.24,g/2),(b-a,.48,g),brick)
    box('Entry lintel',(entry_u,-d/2+.24,(g+2.85)/2),(opening_w,.48,g-2.85),brick)

    # Facade-local axes: u along frontage, v outward, z up.
    def facade(name,origin,yaw,width,bays,retail=False,escape=False,entry=False):
        def point(u,v,z):
            return Vector((origin[0]+u*math.cos(yaw)+v*math.sin(yaw),origin[1]+u*math.sin(yaw)-v*math.cos(yaw),z))
        def part(label,u,v,z,a,b,c,mat): return box(name+'_'+label,point(u,v,z),(a,b,c),mat,yaw)
        def beam(label,a,b,thick,mat=iron):
            p,q=point(*a),point(*b); delta=q-p
            ob=box(name+'_'+label,(p+q)/2,(thick,thick,delta.length),mat)
            ob.rotation_euler=delta.to_track_quat('Z','Y').to_euler(); return ob
        def window(u,z,label):
            ww=min(1.28,width/bays*.65)
            part(label+'_surround',u,.05,z,ww+.18,.10,1.78,stone)
            part(label+'_glass',u,.12,z,ww,.045,1.56,rng.choice(glass_variants))
            for off in (-ww/2,ww/2): part(label+'_jamb',u+off,.16,z,.055,.06,1.65,iron)
            for off in (-.79,0,.79): part(label+'_sash',u,.16,z+off,ww,.06,.055,iron)
            part(label+'_sill',u,.18,z-.90,ww+.30,.34,.12,stone)
            if rng.random()<.12:
                part(label+'_AC',u,.32,z-.58,.58,.48,.36,stone)
                part(label+'_AC_vent',u,.57,z-.58,.48,.035,.25,iron)
        centers=[-width/2+(i+.5)*width/bays for i in range(bays)]
        if bays==4: centers=[width*k for k in (-.35,-.15,.15,.35)]
        for floor in range(SPEC['floors']-1):
            for i,u in enumerate(centers): window(u,g+floor*f+1.45,f'F{floor+1}_W{i+1}')
        if entry:
            u=entry_u; ew=opening_w
            # Door set into the recess, with transom, frame, threshold and intercom.
            part('Entry_back',u,-.43,1.42,ew,.08,2.84,recess)
            part('Tenant_door',u,-.36,1.15,ew-.18,.08,2.30,door_mat)
            part('Tenant_glass',u,-.305,1.68,ew-.40,.035,.85,glass)
            part('Transom',u,-.30,2.57,ew-.18,.05,.40,glass)
            for x in (-ew/2,ew/2): part('Entry_stone_jamb',u+x,.04,1.43,.17,.20,2.86,stone)
            part('Entry_stone_header',u,.04,2.91,ew+.34,.20,.18,stone)
            part('Threshold',u,-.17,.07,ew,.68,.14,stone)
            part('Door_handle',u+ew*.32,-.24,1.04,.045,.08,.22,brass)
            part('Intercom',u+sign*(ew/2+.09),.17,1.35,.095,.06,.22,iron)
        if retail:
            lo,hi=-width/2+.22,width/2-.22
            if entry:
                if sign==1: hi=entry_u-entry_w/2-.14
                else: lo=entry_u+entry_w/2+.14
            rw=hi-lo; center=(lo+hi)/2
            door=1.10; display=(rw-door-.30)/2
            part('Sign_band',center,.16,g-.40,rw,.32,.58,shop)
            part('Awning',center,.48,g-.78,rw,.95,.12,shop)
            part('Retail_door_frame',center,.13,1.37,door,.25,2.74,shop)
            part('Retail_door_glass',center,.28,1.37,door-.18,.04,2.48,glass)
            part('Retail_handle',center+.36,.33,1.1,.055,.08,.24,brass)
            for s in (-1,1):
                u=center+s*(door/2+.15+display/2)
                part('Display',u,.12,1.55,display,.14,2.35,glass)
                for x in (-display/2,0,display/2): part('Display_post',u+x,.22,1.55,.09,.10,2.48,shop)
                for z in (.34,2.77): part('Display_frame',u,.22,z,display,.10,.10,shop)
                part('Display_plinth',u,.13,.15,display,.26,.30,stone)
        else:
            for i,u in enumerate(centers):
                if not entry or abs(u-entry_u)>opening_w/2+.8: window(u,1.65,f'Ground_W{i}')
        if not escape: return
        # Parallel flights. A rear walkway bypasses each incoming stair opening.
        half=width/2-.48; outer=1.83; rear=.76; stair_v=1.25; stair_w=.78
        run=min(3.9,2*half-1.8); start=-run/2; end=run/2
        levels=[g+i*f+.40 for i in range(SPEC['floors']-1)]
        steps=math.ceil(f/.18)
        # Leave clearance above the descending flight for a 1.95 m visual headroom target.
        opening_lo=end-run*min(1.,1.95/f)-.08; opening_hi=end+.12
        for i,z in enumerate(levels):
            part('Rear_walkway',0,.44,z,2*half,.64,.09,iron)
            count=math.ceil(2*half/.16); spacing=2*half/count
            for j in range(count):
                u=-half+(j+.5)*spacing
                if i>0 and u+spacing/2>opening_lo and u-spacing/2<opening_hi: continue
                part('Grate_slat',u,1.29,z,.09,1.04,.065,iron)
            for v in (.12,outer): part('Platform_edge',0,v,z,2*half,.08,.12,iron)
            part('Top_rail',0,outer,z+.98,2*half,.055,.055,iron)
            for j in range(math.ceil(2*half/.22)+1):
                u=-half+j*2*half/math.ceil(2*half/.22)
                part('Baluster',u,outer,z+.49,.035,.035,.98,iron)
            for u in (-half,half):
                part('Side_rail',u,.98,z+.98,.055,1.70,.055,iron)
                for v in (.12,.55,.98,1.42,outer): part('Side_post',u,v,z+.49,.035,.035,.98,iron)
                beam('Brace',(u,.12,z-.55),(u,outer,z),.055)
            if i==len(levels)-1: continue
            for j in range(steps):
                t=(j+.5)/steps
                part('Stair_tread',start+run*t,stair_v,z+f*t,run/steps+.025,stair_w,.055,iron)
            for v in (stair_v-stair_w/2,stair_v+stair_w/2):
                beam('Stringer',(start,v,z),(end,v,z+f),.095)
                beam('Stair_handrail',(start,v,z+.85),(end,v,z+f+.85),.045)
                for t in (0,.25,.5,.75,1): beam('Stair_post',(start+run*t,v,z+f*t),(start+run*t,v,z+f*t+.85),.035)

    facade('Front',(0,-d/2),0,w,SPEC['bays'],SPEC['storefront'],SPEC['fire_escape'],True)
    if SPEC['side_facade']: facade('Side',(w/2,0),math.pi/2,d,SPEC['side_bays'])
    facade('Rear',(0,d/2),math.pi,w,SPEC['bays'])
    box('Roof cap',(0,0,h+.08),(w,d+.22,.16),roof)
    for s in (-1,1):
        for dz,depth,height in ((-.30,.14,.10),(-.17,.24,.16),(-.045,.34,.10)):
            box('Cornice',(0,s*(d/2+depth/2),h+dz),(w,depth,height),stone)
    if SPEC['side_facade']: box('Side cornice',(w/2+.12,0,h-.17),(.24,d,.16),stone)
    # Shift the completed building so its front wall aligns with Y=0.
    for obj in coll.objects:
        obj.location += Vector((x+w/2,d/2,0))
    return len(coll.objects)

cursor=0.
total=0
for index, lot in enumerate(LOTS,1):
    spec={**BASE, **lot}
    total+=generate_building(spec,index,cursor,lot['palette'],lot['seed'])
    cursor+=spec['width']+.025
bpy.ops.object.select_all(action='DESELECT')
print(f'{ROOT}: {len(LOTS)} buildings, {total} mesh objects, {cursor-.025:.2f} m frontage')
