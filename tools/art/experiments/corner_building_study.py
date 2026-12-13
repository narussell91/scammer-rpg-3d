"""Standalone Blender study for a Lower East Side corner mixed-use building.
Run from Blender Text Editor in Object Mode.
Front street faces -Y, side street faces +X, up is +Z.
"""
import bpy
import math
from mathutils import Vector

SPEC = dict(
    width=11.0,              # primary frontage on front street
    depth=17.0,              # secondary frontage on side street
    floors=5,
    ground_height=3.9,
    floor_height=2.9,
    front_bays=4,
    side_bays=6,
    storefront_wrap=True,
    residential_entry_side='front_right',  # front_left | front_right | side_left | side_right
    residential_entry_width=1.7,
    front_fire_escape=True,
    side_fire_escape=False,
)

NAME = 'Corner_Building_Study'

w = SPEC['width']
d = SPEC['depth']
floors = SPEC['floors']
g = SPEC['ground_height']
f = SPEC['floor_height']
h = g + (floors - 1) * f

assert bpy.context.mode == 'OBJECT', 'Run the script from Object Mode.'
assert SPEC['residential_entry_side'] in {'front_left', 'front_right', 'side_left', 'side_right'}

# Cleanup existing collection and hide older studies.
for old_name in ('Tenement_Lab', 'Tenement_V2', 'Tenement_V3', 'Tenement_Block_Study'):
    old = bpy.data.collections.get(old_name)
    if old:
        old.hide_viewport = True
        old.hide_render = True
existing = bpy.data.collections.get(NAME)
if existing:
    for obj in list(existing.objects):
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if isinstance(data, bpy.types.Mesh) and data.users == 0:
            bpy.data.meshes.remove(data)
    bpy.data.collections.remove(existing)
coll = bpy.data.collections.new(NAME)
bpy.context.scene.collection.children.link(coll)


def material(name, color, roughness=.85):
    name = 'Corner_' + name
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    shader = nodes.new('ShaderNodeBsdfPrincipled')
    shader.location = (0, 0)
    out = nodes.new('ShaderNodeOutputMaterial')
    out.location = (260, 0)
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Roughness'].default_value = roughness
    mat.node_tree.links.new(shader.outputs['BSDF'], out.inputs['Surface'])
    return mat

brick = material('Brick', (.37, .13, .07))
stone = material('Stone', (.48, .42, .34))
iron = material('Iron', (.05, .05, .055))
glass = material('Glass', (.08, .14, .17), .4)
shop = material('Storefront', (.03, .07, .06))
roof = material('Roof', (.1, .1, .095))
door_paint = material('DoorPaint', (.16, .16, .18), .75)

# Brick shader driven by UV map.
n = brick.node_tree.nodes
links = brick.node_tree.links
uv = n.new('ShaderNodeUVMap')
uv.uv_map = 'BrickUV'
uv.location = (-650, 0)
b = n.new('ShaderNodeTexBrick')
b.location = (-380, 0)
b.inputs['Color1'].default_value = (.30, .085, .045, 1)
b.inputs['Color2'].default_value = (.48, .18, .10, 1)
b.inputs['Mortar'].default_value = (.22, .20, .17, 1)
b.inputs['Scale'].default_value = 1.0
b.inputs['Brick Width'].default_value = .22
b.inputs['Row Height'].default_value = .075
b.inputs['Mortar Size'].default_value = .004
links.new(uv.outputs['UV'], b.inputs['Vector'])
links.new(b.outputs['Color'], n.get('Principled BSDF').inputs['Base Color'])


def box(name, pos, size, mat, yaw=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.rotation_euler.z = yaw
    obj.data.materials.append(mat)
    coll.objects.link(obj)
    for c in list(obj.users_collection):
        if c != coll:
            c.objects.unlink(obj)
    return obj


def beam(name, p, q, thickness, mat=iron):
    p = Vector(p)
    q = Vector(q)
    delta = q - p
    obj = box(name, (p + q) / 2, (thickness, thickness, delta.length), mat)
    obj.rotation_euler = delta.to_track_quat('Z', 'Y').to_euler()
    return obj

# Shell and UVs.
shell = box('Building shell', (0, 0, h / 2), (w, d, h), brick)
mesh = shell.data
uvmap = mesh.uv_layers.new(name='BrickUV')
for face in mesh.polygons:
    for i in face.loop_indices:
        p = mesh.vertices[mesh.loops[i].vertex_index].co
        if abs(face.normal.z) > .5:
            uvmap.data[i].uv = (p.x, p.y)
        elif abs(face.normal.x) > .5:
            uvmap.data[i].uv = (p.y, p.z + h / 2)
        else:
            uvmap.data[i].uv = (p.x, p.z + h / 2)
mesh.update()

# Slight chamfer illusion at the outside corner using a corner pier.
box('Corner pier', (w/2 - .18, -d/2 + .18, g/2), (.36, .36, g), stone)


def facade_point(origin, yaw, u, v, z):
    return Vector((origin[0] + u * math.cos(yaw) + v * math.sin(yaw),
                   origin[1] + u * math.sin(yaw) - v * math.cos(yaw),
                   z))


def facade_part(prefix, origin, yaw, label, u, v, z, sx, sy, sz, mat):
    return box(f'{prefix}_{label}', facade_point(origin, yaw, u, v, z), (sx, sy, sz), mat, yaw)


def make_window(prefix, origin, yaw, u, z, width=1.02, height=1.56):
    facade_part(prefix, origin, yaw, 'surround', u, .05, z, width + .18, .10, height + .22, stone)
    facade_part(prefix, origin, yaw, 'glass', u, .11, z, width, .045, height, glass)
    for off in (-width/2, width/2):
        facade_part(prefix, origin, yaw, 'jamb', u + off, .16, z, .055, .06, height + .1, iron)
    for off in (-height/2, 0, height/2):
        facade_part(prefix, origin, yaw, 'sash', u, .16, z + off, width, .06, .055, iron)
    facade_part(prefix, origin, yaw, 'sill', u, .18, z - .90, width + .32, .34, .12, stone)


def make_retail_zone(prefix, origin, yaw, center_u, width_zone):
    # display / door / display within a zone; door slightly off-center for more NYC realism
    fascia_h = .52
    facade_part(prefix, origin, yaw, 'fascia', center_u, .12, g - .34, width_zone, .24, fascia_h, shop)
    display_w = max(1.9, (width_zone - 1.35 - .45) / 2)
    door_w = 1.1
    left_center = center_u - (door_w/2 + .12 + display_w/2)
    right_center = center_u + (door_w/2 + .22 + display_w/2)
    for c_u in (left_center, right_center):
        facade_part(prefix, origin, yaw, 'display', c_u, .10, 1.55, display_w, .14, 2.35, glass)
        for off in (-display_w/2, 0, display_w/2):
            facade_part(prefix, origin, yaw, 'display_post', c_u + off, .20, 1.55, .09, .10, 2.48, shop)
        for zz in (.34, 2.77):
            facade_part(prefix, origin, yaw, 'display_frame', c_u, .20, zz, display_w, .10, .10, shop)
    facade_part(prefix, origin, yaw, 'shop_door_frame', center_u + .05, .13, 1.32, door_w, .24, 2.64, shop)
    facade_part(prefix, origin, yaw, 'shop_door_glass', center_u + .05, .28, 1.32, door_w - .18, .04, 2.38, glass)
    facade_part(prefix, origin, yaw, 'shop_handle', center_u + .42, .33, 1.08, .05, .08, .24, stone)
    facade_part(prefix, origin, yaw, 'plinth', center_u, .11, .15, width_zone, .22, .30, stone)


def make_residential_entry(prefix, origin, yaw, center_u, width_zone):
    # Recessed tenant entrance.
    facade_part(prefix, origin, yaw, 'entry_surround', center_u, .10, 1.35, width_zone, .20, 2.70, stone)
    facade_part(prefix, origin, yaw, 'entry_recess', center_u, .36, 1.35, width_zone - .18, .46, 2.52, door_paint)
    facade_part(prefix, origin, yaw, 'entry_door', center_u, .55, 1.18, width_zone - .42, .08, 2.20, door_paint)
    facade_part(prefix, origin, yaw, 'entry_glass', center_u, .60, 1.52, width_zone - .55, .02, 1.15, glass)
    facade_part(prefix, origin, yaw, 'entry_transom', center_u, .58, 2.36, width_zone - .46, .04, .26, glass)
    facade_part(prefix, origin, yaw, 'threshold', center_u, .34, .06, width_zone - .18, .26, .10, stone)
    facade_part(prefix, origin, yaw, 'intercom', center_u - width_zone/2 + .17, .52, 1.45, .08, .03, .26, iron)
    facade_part(prefix, origin, yaw, 'entry_handle', center_u + width_zone/2 - .20, .61, 1.18, .05, .02, .22, stone)


def upper_centers(width_span, count):
    return [-width_span/2 + (i + .5) * width_span / count for i in range(count)]


def make_fire_escape(prefix, origin, yaw, width_span):
    half = width_span / 2 - .5
    outer = 1.42
    run = max(2.8, 2 * half - 1.4)
    stair_w = .68
    stair_v = .80
    levels = [g + i * f + .40 for i in range(floors - 1)]
    steps = math.ceil(f / .19)
    for i, z in enumerate(levels):
        facade_part(prefix, origin, yaw, f'rear_walkway_{i}', 0, .32, z, 2 * half, .40, .09, iron)
        opening_center = run / 2
        count = math.ceil(2 * half / .17)
        spacing = 2 * half / count
        for j in range(count):
            u = -half + (j + .5) * spacing
            if i > 0 and abs(u - opening_center) < .45:
                continue
            facade_part(prefix, origin, yaw, f'grate_slat_{i}_{j}', u, .97, z, .095, .90, .065, iron)
        facade_part(prefix, origin, yaw, f'front_edge_{i}', 0, outer, z, 2 * half, .08, .12, iron)
        facade_part(prefix, origin, yaw, f'top_rail_{i}', 0, outer, z + .98, 2 * half, .055, .055, iron)
        rail_posts = math.ceil(2 * half / .22)
        for j in range(rail_posts + 1):
            u = -half + j * (2 * half / rail_posts)
            facade_part(prefix, origin, yaw, f'baluster_{i}_{j}', u, outer, z + .49, .035, .035, .98, iron)
        for u in (-half, half):
            facade_part(prefix, origin, yaw, f'side_rail_{i}_{u}', u, .77, z + .98, .055, 1.30, .055, iron)
            for v in (.12, .55, .98, 1.42):
                facade_part(prefix, origin, yaw, f'side_post_{i}_{u}_{v}', u, v, z + .49, .035, .035, .98, iron)
            p = facade_point(origin, yaw, u, .12, z - .55)
            q = facade_point(origin, yaw, u, outer, z)
            beam(f'{prefix}_brace_{i}_{u}', p, q, .055)
        if i == len(levels) - 1:
            continue
        start = -run / 2
        end = run / 2
        for j in range(steps):
            t = (j + .5) / steps
            u = start + (end - start) * t
            zz = z + f * t
            facade_part(prefix, origin, yaw, f'stair_tread_{i}_{j}', u, stair_v, zz, run / steps + .025, stair_w, .055, iron)
        for v in (stair_v - stair_w/2, stair_v + stair_w/2):
            p = facade_point(origin, yaw, start, v, z)
            q = facade_point(origin, yaw, end, v, z + f)
            beam(f'{prefix}_stringer_{i}_{v}', p, q, .095)
            beam(f'{prefix}_handrail_{i}_{v}',
                 facade_point(origin, yaw, start, v, z + .85),
                 facade_point(origin, yaw, end, v, z + f + .85), .045)
            for t in (0, .25, .5, .75, 1):
                u = start + (end - start) * t
                zz = z + f * t
                beam(f'{prefix}_stair_post_{i}_{v}_{t}',
                     facade_point(origin, yaw, u, v, zz),
                     facade_point(origin, yaw, u, v, zz + .85), .035)

# Origins for visible streets.
front_origin = (0, -d/2)
side_origin = (w/2, 0)
rear_origin = (0, d/2)

# Front facade composition.
front_entry = SPEC['residential_entry_side'].startswith('front')
entry_w = SPEC['residential_entry_width']
front_entry_right = SPEC['residential_entry_side'] == 'front_right'
if front_entry:
    retail_w = w - entry_w - .30
    entry_center = w/2 - entry_w/2 - .15 if front_entry_right else -w/2 + entry_w/2 + .15
    retail_center = -(w/2 - retail_w/2) + .15 if front_entry_right else (w/2 - retail_w/2) - .15
    make_retail_zone('FrontRetail', front_origin, 0, retail_center, retail_w)
    make_residential_entry('FrontEntry', front_origin, 0, entry_center, entry_w)
else:
    make_retail_zone('FrontRetail', front_origin, 0, 0, w - .30)

# Side facade composition (wraparound storefront unless entry lives on side).
side_entry = SPEC['residential_entry_side'].startswith('side')
side_entry_top = SPEC['residential_entry_side'] == 'side_right'  # towards positive Y end
if SPEC['storefront_wrap']:
    if side_entry:
        side_retail = d - entry_w - .30
        entry_center = d/2 - entry_w/2 - .15 if side_entry_top else -d/2 + entry_w/2 + .15
        retail_center = -(d/2 - side_retail/2) + .15 if side_entry_top else (d/2 - side_retail/2) - .15
        make_retail_zone('SideRetail', side_origin, math.pi/2, retail_center, side_retail)
        make_residential_entry('SideEntry', side_origin, math.pi/2, entry_center, entry_w)
    else:
        make_retail_zone('SideRetail', side_origin, math.pi/2, 0, d - .30)

# Upper windows.
front_window_band = (w - entry_w - .3) if front_entry else (w - .4)
front_offset = (-w/2 + front_window_band/2 + .15) if front_entry_right else (w/2 - front_window_band/2 - .15) if front_entry and not front_entry_right else 0
front_centers = [front_offset + u for u in upper_centers(front_window_band, SPEC['front_bays'])]
for floor in range(floors - 1):
    z = g + floor * f + 1.45
    for i, u in enumerate(front_centers):
        make_window(f'Front_F{floor+1}_W{i+1}', front_origin, 0, u, z)
    # Stair-hall windows stack above the tenant entry when the entry is on the front.
    if front_entry:
        make_window(f'Front_Stair_{floor+1}', front_origin, 0, entry_center, z, width=.62, height=1.42)

side_window_band = (d - entry_w - .3) if side_entry else (d - .4)
side_offset = (-d/2 + side_window_band/2 + .15) if side_entry_top else (d/2 - side_window_band/2 - .15) if side_entry and not side_entry_top else 0
side_centers = [side_offset + u for u in upper_centers(side_window_band, SPEC['side_bays'])]
for floor in range(floors - 1):
    z = g + floor * f + 1.45
    for i, u in enumerate(side_centers):
        make_window(f'Side_F{floor+1}_W{i+1}', side_origin, math.pi/2, u, z)
    if side_entry:
        make_window(f'Side_Stair_{floor+1}', side_origin, math.pi/2, entry_center, z, width=.62, height=1.42)

# Rear windows, residential only.
rear_centers = upper_centers(w - .4, 4)
for floor in range(floors - 1):
    z = g + floor * f + 1.45
    for i, u in enumerate(rear_centers):
        make_window(f'Rear_F{floor+1}_W{i+1}', rear_origin, math.pi, u, z)

# Fire escapes.
if SPEC['front_fire_escape']:
    make_fire_escape('FrontEscape', front_origin, 0, front_window_band)
if SPEC['side_fire_escape']:
    make_fire_escape('SideEscape', side_origin, math.pi/2, side_window_band)

# Roof / cornice.
box('Roof slab', (0, 0, h + .08), (w, d, .16), roof)
for sign in (-1, 1):
    box(f'Cornice_front_rear_{sign}_1', (0, sign * (d/2 + .08), h - .30), (w, .14, .10), stone)
    box(f'Cornice_front_rear_{sign}_2', (0, sign * (d/2 + .12), h - .17), (w, .24, .16), stone)
    box(f'Cornice_front_rear_{sign}_3', (0, sign * (d/2 + .17), h - .04), (w, .34, .10), stone)
for sign in (-1, 1):
    box(f'Cornice_sides_{sign}_1', (sign * (w/2 + .08), 0, h - .30), (.14, d, .10), stone)
    box(f'Cornice_sides_{sign}_2', (sign * (w/2 + .12), 0, h - .17), (.24, d, .16), stone)
    box(f'Cornice_sides_{sign}_3', (sign * (w/2 + .17), 0, h - .04), (.34, d, .10), stone)

# Selection for framing.
bpy.ops.object.select_all(action='DESELECT')
for obj in coll.objects:
    obj.select_set(True)
bpy.context.view_layer.objects.active = shell
print(f'{NAME}: {len(coll.objects)} objects generated. Front entry: {SPEC["residential_entry_side"]}.')
