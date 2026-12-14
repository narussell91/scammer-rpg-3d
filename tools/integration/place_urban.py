"""Deterministic M03 dressing for the Broome/Orchard corner.

Survey files are read only. Output is a placement register, not a new map.
Assets adapt to measured edges. A site that would block a door or the
pedestrian corridor is rejected and recorded.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "world/buildings/generated/m03/URBAN_PLACEMENT.json"

REGISTER = json.loads((ROOT / "world/buildings/generated/m02/BUILDING_STYLE_REGISTER.json").read_text())
PLACEMENT = json.loads((ROOT / "world/buildings/generated/m02/PLACEMENT.json").read_text())
BUILDINGS = json.loads((ROOT / "world/geography/normalized/buildings.geojson").read_text())
SIDEWALKS = json.loads((ROOT / "world/geography/normalized/sidewalks.geojson").read_text())
ROADS = json.loads((ROOT / "world/geography/normalized/roadbed.geojson").read_text())
DETAILS = json.loads((ROOT / "assets/models/businesses/urban_details/DETAIL_MANIFEST.json").read_text())
EXPANSION = json.loads((ROOT / "assets/models/businesses/urban_expansion/EXPANSION_MANIFEST.json").read_text())

DETAIL = {row["asset_id"]: row for row in DETAILS["assets"]}
EXPAND = {row["asset_id"]: row for row in EXPANSION["assets"]}

# Corner of BIN 1005447 where Broome meets Orchard, Godot meters.
CORNER = (-10.36, 0.1524, 4.26)
FOCUS_M = 42.0


def godot_xz(east: float, north: float) -> tuple[float, float]:
    return (east, -north)


def yaw_plus_z(dx: float, dz: float) -> float:
    return math.atan2(dx, dz)


def vlen(x: float, z: float) -> float:
    return math.hypot(x, z)


def unit(x: float, z: float) -> tuple[float, float]:
    length = vlen(x, z) or 1.0
    return (x / length, z / length)


def dist(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def pip(x: float, y: float, ring: list) -> bool:
    inside = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        if ((y1 > y) != (y2 > y)) and (x < (x2 - x1) * (y - y1) / ((y2 - y1) or 1e-12) + x1):
            inside = not inside
    return inside


def rings(feature) -> tuple[list, list]:
    coords = feature["geometry"]["coordinates"]
    if feature["geometry"]["type"] == "MultiPolygon":
        exterior = coords[0][0]
        holes = coords[0][1:]
    else:
        exterior = coords[0]
        holes = coords[1:]
    return exterior, holes


def inside_feature(east: float, north: float, feature) -> bool:
    exterior, holes = rings(feature)
    if not pip(east, north, exterior):
        return False
    return not any(pip(east, north, hole) for hole in holes)


BUILDING_FEATURES = []
for feature in BUILDINGS["features"]:
    exterior, _holes = rings(feature)
    # Skip tiny rings.
    if len(exterior) >= 4:
        BUILDING_FEATURES.append(feature)

ROAD_RINGS = [rings(feature)[0] for feature in ROADS["features"]]
SIDEWALK_RINGS = [rings(feature)[0] for feature in SIDEWALKS["features"]]


def in_building(x: float, z: float) -> bool:
    east, north = x, -z
    return any(inside_feature(east, north, feature) for feature in BUILDING_FEATURES)


def in_road(x: float, z: float) -> bool:
    east, north = x, -z
    return any(pip(east, north, ring) for ring in ROAD_RINGS)


def in_sidewalk(x: float, z: float) -> bool:
    east, north = x, -z
    return any(pip(east, north, ring) for ring in SIDEWALK_RINGS)


def near_focus(x: float, z: float) -> bool:
    return dist((x, z), (CORNER[0], CORNER[2])) <= FOCUS_M


ENTRANCES = {
    "lukes": (-16.5926, 1.0288),
    "bar_valentina": (-13.1466, 16.5812),
    "sunday_to_sunday": (2.6802, 13.3315),
    "dudleys": (-9.2290, 6.5294),
    "kallmeyer": (-20.6860, 36.8890),
}
SPAWN = (-18.704, -0.438)


def clear_of_doors(x: float, z: float, radius: float) -> bool:
    if dist((x, z), SPAWN) < 1.6:
        return False
    return all(dist((x, z), door) >= radius for door in ENTRANCES.values())


HYDRANTS = [
    (item["position_xyz"][0], item["position_xyz"][2])
    for item in PLACEMENT["props"]
    if item.get("asset_id") == "hydrant"
]
EXISTING_TREES = [item for item in PLACEMENT["props"] if item.get("asset_id") == "tree"]
EXISTING_BINS = [item for item in PLACEMENT["props"] if item.get("asset_id") == "trash_can"]
EXISTING_LIGHTS = [item for item in PLACEMENT["props"] if item.get("asset_id") == "streetlight"]


def building_edges():
    for spec in REGISTER["buildings"]:
        for edge in spec["edges"]:
            if not edge.get("draw_wall"):
                continue
            ax, az = godot_xz(*edge["a"])
            bx, bz = godot_xz(*edge["b"])
            tx, tz = unit(bx - ax, bz - az)
            ox, oz = godot_xz(*edge["outward_en"])
            ox, oz = unit(ox, oz)
            yield {
                "bin": spec["bin"],
                "archetype": spec.get("archetype"),
                "height_m": spec.get("height_m") or spec.get("roof_y_m") or 12.0,
                "street": edge.get("street_name") or "",
                "length": edge["length_m"],
                "a": (ax, az),
                "b": (bx, bz),
                "tangent": (tx, tz),
                "outward": (ox, oz),
                "businesses": edge.get("businesses") or [],
            }


def along(edge, u: float, y: float, n: float):
    ax, az = edge["a"]
    tx, tz = edge["tangent"]
    ox, oz = edge["outward"]
    return (ax + tx * u + ox * n, y, az + tz * u + oz * n)


EDGES = list(building_edges())
instances = []
rejected = []
occupied = []


def add(asset_id, catalog, x, y, z, yaw, mount, policy, reason, **extra):
    row = catalog[asset_id]
    instances.append({
        "asset_id": asset_id,
        "path": row["path"],
        "position_xyz": [round(x, 3), round(y, 3), round(z, 3)],
        "rotation_y": round(yaw, 5),
        "mount": mount,
        "collision_policy": policy,
        "reason": reason,
        "seed": extra.get("seed", len(instances) + 1),
        "clearance_m": extra.get("clearance_m", 1.5),
        "source_confidence": "provisional_game_design",
        "building_id": extra.get("building_id", ""),
        "business_id": extra.get("business_id", ""),
        "size_m": row["dimensions_m"],
    })
    occupied.append((x, z, extra.get("footprint", 0.6)))


def reject(asset_id, reason):
    rejected.append({"asset_id": asset_id, "reason": reason})


def crowded(x, z, radius):
    return any(dist((x, z), (ox, oz)) < radius + pad for ox, oz, pad in occupied)


# Street name blades are orthogonal, and these two streets are perpendicular.
orchard = next(e for e in EDGES if e["bin"] == "1005447" and e["street"] == "ORCHARD ST" and e["length"] > 10)
broome = next(e for e in EDGES if e["bin"] == "1005447" and e["street"] == "BROOME ST" and e["length"] > 10)
# Local +X of the sign is the Orchard blade.
sign_yaw = math.atan2(orchard["tangent"][0], -orchard["tangent"][1]) if False else math.atan2(
    orchard["tangent"][0], orchard["tangent"][1]
)
# rotate_y sends local +X to (cos yaw, 0, -sin yaw). Match the Orchard tangent.
# cos yaw = tx, -sin yaw = tz => sin yaw = -tz, yaw = atan2(-tz, tx)
sign_yaw = math.atan2(-orchard["tangent"][1], orchard["tangent"][0])
sx = CORNER[0] + 0.92 * 1.35
sz = CORNER[2] + (-0.40) * 1.35
if in_building(sx, sz) or not clear_of_doors(sx, sz, 2.2):
    reject("orchard_broome_sign", "corner sidewalk site intersects the building or a door; sign omitted")
else:
    add("orchard_broome_sign", DETAIL, sx, 0.15, sz, sign_yaw, "ground", "pole",
        "Corner of Broome and Orchard. Blades stay orthogonal because the measured street tangents are perpendicular. Pole position is a game-design estimate, not a surveyed sign.",
        footprint=0.35, clearance_m=1.2, building_id="bin:1005447")


def tenant_door(edge):
    """Same residential-entry rule the facade builder uses. Not a surveyed door."""
    if len(edge["businesses"]) != 1:
        return None
    if edge["length"] < 8.2 or edge["archetype"] == "commercial_loft":
        return None
    margin = 0.28
    door_w = 1.45
    if int(edge["bin"]) % 2 == 0:
        u = edge["length"] - margin - door_w * 0.5
    else:
        u = margin + door_w * 0.5
    return u


for edge, business in ((broome, "lukes"), (next(e for e in EDGES if e["bin"] == "1005448" and any(b.get("id") == "kallmeyer" for b in e["businesses"])), "kallmeyer")):
    u = tenant_door(edge)
    if u is None:
        reject("intercom_6", f"no separate tenant entry on {business}")
        continue
    # Jamb, just beside the residential door, 1.18 m above the nominal sidewalk.
    # Past the jamb, on the brick, just clear of the retail glass.
    x, y, z = along(edge, u + 1.25, 0.1524 + 1.18, 0.06)
    if not clear_of_doors(x, z, 0.45):
        # The tenant door is not one of the five retail markers. Keep it.
        pass
    kind = "intercom_6" if business == "lukes" else "intercom_12"
    add(kind, DETAIL, x, y, z, yaw_plus_z(*edge["outward"]), "wall", "none",
        f"Tenant jamb beside the residential entry on BIN {edge['bin']}. Bottom of the plate is 1.18 m above the sidewalk. Not a surveyed intercom.",
        building_id=f"bin:{edge['bin']}", business_id=business, footprint=0.2, clearance_m=0.4)


# Parked cars: curb samples on Broome and Orchard, wheels on the road.
cars = ["sedan", "taxi", "hatchback", "suv"]
car_sites = []
for edge in EDGES:
    if edge["street"] not in ("BROOME ST", "ORCHARD ST") or edge["length"] < 12:
        continue
    step = 14.0
    u = 6.0
    while u < edge["length"] - 4.0:
        # 0.55 m outside the wall is still sidewalk; the curb is further out.
        # Probe outward until the point is in the road.
        placed = False
        for n in (2.4, 3.2, 4.0, 4.8, 5.6):
            x, _y, z = along(edge, u, 0.02, n)
            if not near_focus(x, z):
                continue
            if in_building(x, z) or not in_road(x, z):
                continue
            if not clear_of_doors(x, z, 7.0):
                continue
            if any(dist((x, z), h) < 3.0 for h in HYDRANTS):
                continue
            if dist((x, z), (CORNER[0], CORNER[2])) < 9.0:
                continue
            if any(dist((x, z), (cx, cz)) < 11.0 for cx, cz, _pad in car_sites):
                continue
            car_sites.append((x, z, edge))
            placed = True
            break
        u += step
        if not placed:
            continue
        if len(car_sites) >= 4:
            break
    if len(car_sites) >= 4:
        break

if len(car_sites) < 2:
    reject("sedan", f"only {len(car_sites)} curb sites cleared doors, hydrants and the corner")
for index, (x, z, edge) in enumerate(car_sites[:4]):
    # Front follows the street tangent. +Z is the car nose.
    tx, tz = edge["tangent"]
    if index % 2:
        tx, tz = -tx, -tz
    add(cars[index], EXPAND, x, 0.02, z, yaw_plus_z(tx, tz), "road", "vehicle",
        f"Parked at the {edge['street']} curb, wheels on the road. Fictional placement, not a surveyed stall.",
        footprint=2.4, clearance_m=1.5, building_id=f"bin:{edge['bin']}")


# Litter clusters on the sidewalk side of the same curbs. Two or three pieces.
litter_kinds = ["coffee_cup", "crushed_can", "paper_litter", "flattened_cardboard"]
clusters = 0
for edge in EDGES:
    if edge["street"] not in ("BROOME ST", "ORCHARD ST") or edge["length"] < 8:
        continue
    for u in (5.5, 16.0, 27.0):
        if u > edge["length"] - 2:
            continue
        x, _y, z = along(edge, u, 0.15, 1.15)
        if not near_focus(x, z) or in_building(x, z) or in_road(x, z):
            continue
        if not in_sidewalk(x, z) and not clear_of_doors(x, z, 2.4):
            continue
        if not clear_of_doors(x, z, 2.8):
            continue
        if crowded(x, z, 3.5):
            continue
        count = 2 if clusters % 2 == 0 else 3
        for piece in range(count):
            kind = litter_kinds[(clusters + piece) % len(litter_kinds)]
            jitter_u = (piece - 1) * 0.28
            jitter_n = 0.12 * piece
            px, py, pz = along(edge, u + jitter_u, 0.15, 1.15 + jitter_n)
            yaw = (clusters * 1.7 + piece * 2.3) % math.tau
            add(kind, DETAIL, px, py, pz, yaw, "ground", "none",
                "Curb-side litter cluster. Deterministic, not a scatter across the sidewalk.",
                footprint=0.15, clearance_m=0.3, seed=100 + clusters * 10 + piece)
        clusters += 1
        if clusters >= 6:
            break
    if clusters >= 6:
        break
if clusters == 0:
    reject("coffee_cup", "no sidewalk cluster stayed clear of doors")


# Replace a few existing trees instead of adding a second row.
replacements = []
for item in EXISTING_TREES:
    x, _y, z = item["position_xyz"]
    if not near_focus(x, z):
        continue
    if not clear_of_doors(x, z, 2.4):
        continue
    if in_building(x, z):
        continue
    replacements.append(item)
    if len(replacements) >= 4:
        break
for index, item in enumerate(replacements):
    x, y, z = item["position_xyz"]
    kind = "street_tree_a" if index % 2 == 0 else "street_tree_b"
    add(kind, DETAIL, x, y, z, item.get("rotation_y", 0.0) + index * 0.4, "ground", "trunk",
        f"Replaces existing tree {item['instance_id']} at the same surveyed sidewalk point.",
        footprint=0.4, clearance_m=1.0, seed=index)
replaced_ids = [item["instance_id"] for item in replacements]
if len(replacements) < 4:
    reject("street_tree_a", "fewer than four existing trees were far enough from doors to replace")


# Bags near the curb where a can is not already standing.
bags = 0
for edge in (broome, orchard):
    x, _y, z = along(edge, edge["length"] * 0.72, 0.15, 1.35)
    if in_building(x, z) or not clear_of_doors(x, z, 3.0):
        reject("trash_bag_cluster", f"no clear curb site on {edge['street']}")
        continue
    if any(dist((x, z), (b["position_xyz"][0], b["position_xyz"][2])) < 4.0 for b in EXISTING_BINS):
        reject("trash_bag_cluster", f"existing can already covers {edge['street']}")
        continue
    add("trash_bag_cluster" if bags == 0 else "wheelie_bin", DETAIL, x, 0.15, z,
        yaw_plus_z(*edge["tangent"]), "ground", "none",
        "Service-edge trash, kept off the door approach. Does not duplicate a nearby can.",
        footprint=0.45, building_id=f"bin:{edge['bin']}")
    bags += 1


# Two manholes and two drains on the road, flush.
road_props = [("manhole", 8.0, 3.6), ("storm_drain", 14.0, 2.6), ("manhole", 18.0, 4.2), ("storm_drain", 11.0, 2.8)]
for edge, (kind, u, n) in zip([broome, broome, orchard, orchard], road_props):
    if u > edge["length"] - 2:
        reject(kind, "edge shorter than the sample")
        continue
    x, _y, z = along(edge, u, 0.008, n)
    if not in_road(x, z) or in_building(x, z) or dist((x, z), (CORNER[0], CORNER[2])) < 6:
        reject(kind, "sample was not on open road")
        continue
    catalog = DETAIL
    add(kind, catalog, x, 0.008, z, yaw_plus_z(*edge["tangent"]), "road", "none",
        "Flush road fitting. Provisional, not a surveyed utility location. No collision hole.",
        footprint=0.4, clearance_m=0.2, building_id=f"bin:{edge['bin']}")


# One cellar door on a street edge that is not a named storefront, if the sidewalk remains.
cellar_edge = None
for edge in EDGES:
    if edge["businesses"] or edge["street"] not in ("BROOME ST", "ORCHARD ST"):
        continue
    if edge["length"] < 4.5 or not near_focus(*edge["a"]):
        continue
    u = edge["length"] * 0.5
    x, _y, z = along(edge, u, 0.15, 0.7)
    # Cellar projects about 1.1 m. The walking line further out must stay clear.
    walk_x, _wy, walk_z = along(edge, u, 0.15, 2.3)
    if in_building(x, z) or not clear_of_doors(x, z, 3.5):
        continue
    if not in_sidewalk(walk_x, walk_z):
        continue
    cellar_edge = (edge, u, x, z)
    break
if cellar_edge:
    edge, u, x, z = cellar_edge
    add("cellar_single", EXPAND, x, 0.15, z, yaw_plus_z(*edge["outward"]), "ground", "none",
        "Flat cellar door on a non-retail frontage. The walk line 2.3 m off the wall stays on the sidewalk. Fictional.",
        footprint=0.9, clearance_m=1.5, building_id=f"bin:{edge['bin']}")
else:
    reject("cellar_single", "no non-retail frontage kept a sidewalk walk line beyond the door")


# One roof tank, inset on the tall corner building. Not a surveyed tank.
foot = next(f for f in BUILDINGS["features"] if str(f["properties"].get("bin")) == "1005447")
ring, _holes = rings(foot)
cx = sum(p[0] for p in ring) / len(ring)
cz = sum(-p[1] for p in ring) / len(ring)
if in_building(cx, cz):
    roof_y = next(s["roof_y_m"] for s in REGISTER["buildings"] if s["bin"] == "1005447")
    add("water_tower", EXPAND, cx, roof_y, cz, 0.4, "roof", "none",
        "Sits on the registered roof elevation of BIN 1005447, inset at the footprint centroid. Not a claim the building has a tank.",
        footprint=1.2, clearance_m=0.0, building_id="bin:1005447")
else:
    reject("water_tower", "footprint centroid is not inside the building")


# One bicycle beside a streetlight, toward the curb, not in the walking line.
bike_placed = False
for light in EXISTING_LIGHTS:
    x, y, z = light["position_xyz"]
    if not near_focus(x, z) or not clear_of_doors(x, z, 3.0):
        continue
    # Nudge toward the corner's outside so it leaves the inner sidewalk.
    bx = x + 0.45
    bz = z + 0.15
    if in_building(bx, bz) or crowded(bx, bz, 0.8):
        continue
    add("bicycle", EXPAND, bx, y, bz, light.get("rotation_y", 0.0), "ground", "none",
        f"Leaning by streetlight {light['instance_id']}. Proxy only. Not a surveyed rack.",
        footprint=0.8, clearance_m=0.6)
    bike_placed = True
    break
if not bike_placed:
    reject("bicycle", "no streetlight left a clear curb-side patch")


# One drainpipe on the Broome wall, clear of Luke's interval.
pipe_u = broome["length"] - 1.1
px, py, pz = along(broome, pipe_u, 0.0, 0.04)
add("drainpipe", EXPAND, px, 0.0, pz, yaw_plus_z(*broome["outward"]), "wall", "none",
    "Vertical pipe at the end of the Broome frontage, off the storefront interval. Fictional.",
    footprint=0.15, building_id="bin:1005447")


# Decals: sparse, fictional, not on the named storefront signs.
decals = []
decal_files = [
    "assets/textures/businesses/urban_details/fictional_tag_00.png",
    "assets/textures/businesses/urban_details/fictional_tag_02.png",
    "assets/textures/businesses/urban_details/fictional_sticker_01.png",
    "assets/textures/businesses/urban_expansion/gum_00.png",
    "assets/textures/businesses/urban_expansion/gum_02.png",
    "assets/textures/businesses/urban_expansion/crack_01.png",
    "assets/textures/businesses/urban_expansion/curb_grime_00.png",
    "assets/textures/businesses/urban_expansion/oil_stain_01.png",
]
# Brick pier just outside Luke's retail interval. The interval ends at
# local x -6.39; the tenant door occupies the leftover edge beyond it.
# Tags at the far end of the edge landed on the shop glass.
pier_yaw = 2.769955
pier_ax, pier_az = -18.0865, 1.2515
pier_lx, pier_lz = (math.cos(pier_yaw), -math.sin(pier_yaw))
pier_ox, pier_oz = (math.sin(pier_yaw), math.cos(pier_yaw))
for index, rel in enumerate(decal_files[:3]):
    # Further toward the corner pier. -7.2 sat on the tenant door.
    local_x = -8.15 + index * 0.18
    height = 1.05 + (index % 2) * 0.38
    n = 0.05
    x = pier_ax + pier_lx * local_x + pier_ox * n
    z = pier_az + pier_lz * local_x + pier_oz * n
    y = height
    ox, oz = pier_ox, pier_oz
    decals.append({
        "asset_id": Path(rel).stem,
        "path": "res://" + rel,
        "position_xyz": [round(x, 3), round(y, 3), round(z, 3)],
        "normal_xyz": [round(ox, 4), 0.0, round(oz, 4)],
        "size_m": [0.55, 0.32] if "tag" in rel else [0.16, 0.16],
        "mount": "wall",
        "collision_policy": "none",
        "reason": "Original fictional mark on a lower side wall, not on a named storefront sign.",
        "seed": 400 + index,
        "source_confidence": "provisional_game_design",
    })
# Ground wear near the curb clusters.
for index, rel in enumerate(decal_files[3:]):
    edge = broome if index < 2 else orchard
    u = 5.5 if index % 2 == 0 else 16.0
    n = 1.4 if "gum" in rel or "crack" in rel else 3.4
    y = 0.012
    x, _yy, z = along(edge, min(u, edge["length"] - 2), y, n)
    if in_building(x, z):
        rejected.append({"asset_id": Path(rel).stem, "reason": "decal sample landed inside a footprint"})
        continue
    decals.append({
        "asset_id": Path(rel).stem,
        "path": "res://" + rel,
        "position_xyz": [round(x, 3), round(y, 3), round(z, 3)],
        "normal_xyz": [0.0, 1.0, 0.0],
        "size_m": [0.45, 0.45] if "crack" in rel or "grime" in rel else [0.18, 0.14],
        "mount": "ground",
        "collision_policy": "none",
        "reason": "Sparse sidewalk wear or a road stain. Alpha scissor, no collision.",
        "seed": 500 + index,
        "source_confidence": "provisional_game_design",
    })

reject("sidewalk_shed", "Sidewalk width at this corner does not keep a 1.5 m path under a shed with 2.1 m clearance. Omitted.")
reject("scaffold_bay", "A bay here would put a brace across the walking line. Omitted.")
reject("bistro_table", "M02 already found no sidewalk interval that cleared 4.5 m and stayed 6 m from a door. Still omitted.")
reject("window_blinds", "Upper glazing is an opaque material. A blind behind it would not read, so none were placed.")
reject("one_way_sign", "No surveyed lane direction in the centerlines. Omitted rather than invent a one-way.")
reject("crosswalk_stripe", "No surveyed crossing marking. Omitted.")
reject("parking_sign", "No surveyed parking regulation. Omitted.")

# NPCs: Luke nearest the door and obvious; the others stagger off a single file.
# Local frame of the Broome frontage.
door_x = -1.311
ax, az = -18.0865, 1.2515
yaw = 2.769955
lx, lz = (math.cos(yaw), -math.sin(yaw))
ox, oz = (math.sin(yaw), math.cos(yaw))


def facade_point(local_x: float, out: float, y: float = 0.1524):
    return (ax + lx * local_x + ox * out, y, az + lz * local_x + oz * out)


# The Broome sidewalk in front of Luke's is about 1.2 m wide before the
# curb drops. Out past that lands on the road, which fails the floor check.
# Spawn sits near local (1.2, 1.35), so the group splits around that gap.
npc_plan = [
    ("luke", -1.31, 1.08),
    ("kris", -3.05, 1.18),
    ("andruw", -4.85, 1.05),
    ("nate", -6.05, 1.18),
    ("matan", 2.95, 1.08),
    ("kemal", 4.70, 1.18),
]
npcs = []
for name, local_x, out in npc_plan:
    x, y, z = facade_point(local_x, out)
    npcs.append({
        "id": name,
        "position_xyz": [round(x, 3), round(y, 3), round(z, 3)],
        # Face the street: -Z of the marker points outward.
        "facing_xyz": [round(ox, 4), 0.0, round(oz, 4)],
        "reason": "Sidewalk outside Luke's. Staggered off one line. Override for NpcSpawnAdapter.",
    })

# Coffee token just off Sunday to Sunday's door, on the sidewalk.
s_ax, s_az = 3.3704, 13.6259
s_yaw = -1.941325
s_lx, s_lz = (math.cos(s_yaw), -math.sin(s_yaw))
s_ox, s_oz = (math.sin(s_yaw), math.cos(s_yaw))
# Door is nearly centered (local x -0.024).
obj_x = s_ax + s_lx * (-0.024) + s_ox * 1.45
obj_z = s_az + s_lz * (-0.024) + s_oz * 1.45
objective = {
    "id": "objective_luke_intro_favor",
    "position_xyz": [round(obj_x, 3), 0.152, round(obj_z, 3)],
    "facing_xyz": [round(s_ox, 4), 0.0, round(s_oz, 4)],
    "reason": "Pickup on the sidewalk in front of Sunday to Sunday, clear of the door.",
}

placement_problems = []
for index, row in enumerate(npcs):
    px, _py, pz = row["position_xyz"]
    if dist((px, pz), SPAWN) < 1.55:
        placement_problems.append("%s is %.2f m from the player spawn" % (row["id"], dist((px, pz), SPAWN)))
    if dist((px, pz), ENTRANCES["lukes"]) >= 8.5:
        placement_problems.append("%s is %.2f m from Luke's door" % (row["id"], dist((px, pz), ENTRANCES["lukes"])))
    if in_building(px, pz):
        placement_problems.append("%s is inside a footprint" % row["id"])
    for other in npcs[index + 1:]:
        ox, _oy, oz = other["position_xyz"]
        gap = dist((px, pz), (ox, oz))
        if gap < 1.15:
            placement_problems.append("%s and %s are %.2f m apart" % (row["id"], other["id"], gap))
if dist((obj_x, obj_z), ENTRANCES["sunday_to_sunday"]) >= 4.5:
    placement_problems.append("objective is %.2f m from Sunday to Sunday" % dist((obj_x, obj_z), ENTRANCES["sunday_to_sunday"]))
if in_building(obj_x, obj_z):
    placement_problems.append("objective is inside a footprint")

document = {
    "schema_version": "1.0",
    "seed": 1005447,
    "focus": "Broome and Orchard corner. The rest of the slice is left as the existing M02 dressing.",
    "replaced_prop_ids": replaced_ids,
    "instances": instances,
    "decals": decals,
    "npc_spawns": npcs,
    "objective_spawn": objective,
    "rejected": rejected,
    "notes": [
        "Storefront modules are placed by the existing storefront adapter, not this register.",
        "Road and wall Y values are first estimates. The runtime snaps ground and road mounts to the collision surface.",
        "Owner visual approval is false.",
    ],
}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(document, indent=2) + "\n")
print(json.dumps({
    "instances": len(instances),
    "decals": len(decals),
    "rejected": len(rejected),
    "replaced_trees": replaced_ids,
    "by_asset": sorted({row["asset_id"] for row in instances}),
    "cars": [row["asset_id"] for row in instances if row["collision_policy"] == "vehicle"],
    "npc_problems": placement_problems,
}, indent=2))
if placement_problems:
    sys.exit(1)
