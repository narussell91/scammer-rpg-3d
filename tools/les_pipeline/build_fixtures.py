"""Build the SYNTHETIC test block: five made-up buildings, GLBs and manifest.

These are not real buildings. They exist to exercise the contract, and this
file is also the reference for how a Blender exporter should meet it.

    pip install bpy pyproj numpy
    python3 tools/les_pipeline/build_fixtures.py

Asset frame: origin at the frontage midpoint on the ground, metres.
    Blender  +X along the frontage, -Y out of the front, +Z up
    Godot    +X along the frontage, +Z out of the front, +Y up
"""

import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/geography"))
from crs_util import unproject  # noqa: E402

OUT = ROOT / "tests/les_pipeline/fixtures"
ORIGIN = json.loads((ROOT / "world/geography/WORLD_ORIGIN.json").read_text())["origin"]
BEARING = 111.3  # synthetic street direction, close to Orchard's west side
ROW_START = np.array([-6.0, 0.0])
GROUND = 3.7
FLOOR = 3.1

# name, width, depth, floors, archetype, tier, wall colour, extras
SPECS = [
    dict(n="syn:slot_01", w=9.0, d=18.0, floors=5, arch="corner_mixed_use", tier=1, rgb=(150, 84, 66), left="street", fe=(0, -1.0)),
    dict(n="syn:slot_02", w=7.6, d=18.0, floors=4, arch="midblock_mixed_use", tier=1, rgb=(176, 148, 112), fe=(0, 0.0)),
    dict(n="syn:slot_03", w=6.1, d=16.0, floors=4, arch="narrow_tenement", tier=2, rgb=(112, 74, 62), notch=True),
    dict(n="syn:slot_04", w=8.0, d=14.0, floors=3, arch="exception", tier=3, rgb=(140, 140, 140)),
    dict(n="syn:slot_05", w=8.0, d=20.0, floors=5, arch="commercial_loft", tier=2, rgb=(124, 110, 98), right="exposed", slot=("dudleys", 6.737), mesh_collision=True),
]


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def texture(name, rgb, kind):
    """128 px. A visible check grid says 'placeholder' at a glance."""
    px = np.ones((128, 128, 4), np.float32)
    px[..., :3] = np.array(rgb, np.float32) / 255
    if kind == "brick":
        for row in range(16):
            px[row * 8, :, :3] *= 0.72
            for col in range(4):
                px[row * 8 : row * 8 + 8, (col * 32 + (row % 2) * 16) % 128, :3] *= 0.72
        px[:64, :64, :3] *= 0.93
        px[64:, 64:, :3] *= 0.93
    img = bpy.data.images.new(name, 128, 128)
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


def material(name, rgb, kind=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Base Color"].default_value = (*[(c / 255) ** 2.2 for c in rgb], 1)
    if kind:
        node = m.node_tree.nodes.new("ShaderNodeTexImage")
        node.image = texture(name, rgb, kind)
        node.interpolation = "Closest"
        m.node_tree.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
    return m


class Mesh:
    """Quads in asset-plan coordinates: x along the front, o out of it, z up."""

    def __init__(self, name):
        self.name, self.v, self.f, self.uv, self.mi, self.mats = name, [], [], [], [], []

    def quad(self, pts, mat, uv=None):
        if mat not in self.mats:
            self.mats.append(mat)
        i = len(self.v)
        self.v += [(x, -o, z) for x, o, z in pts]
        self.f.append(tuple(range(i, i + len(pts))))
        self.uv += uv or [(0, 0), (1, 0), (1, 1), (0, 1)][: len(pts)]
        self.mi.append(self.mats.index(mat))

    def box(self, lo, hi, mat):
        (x0, o0, z0), (x1, o1, z1) = lo, hi
        self.quad([(x0, o1, z0), (x1, o1, z0), (x1, o1, z1), (x0, o1, z1)], mat)
        self.quad([(x1, o0, z0), (x0, o0, z0), (x0, o0, z1), (x1, o0, z1)], mat)
        self.quad([(x1, o1, z0), (x1, o0, z0), (x1, o0, z1), (x1, o1, z1)], mat)
        self.quad([(x0, o0, z0), (x0, o1, z0), (x0, o1, z1), (x0, o0, z1)], mat)
        self.quad([(x0, o1, z1), (x1, o1, z1), (x1, o0, z1), (x0, o0, z1)], mat)
        self.quad([(x0, o0, z0), (x1, o0, z0), (x1, o1, z0), (x0, o1, z0)], mat)

    def build(self):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", self.mi)
        layer = me.uv_layers.new(name="UVMap")
        layer.uv.foreach_set("vector", np.array(self.uv, np.float32).ravel())
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def ring_of(s):
    """Local plan (x, o), same order as the manifest ring. Edge 0 is the front."""
    a, d = s["w"] / 2, s["d"]
    ring = [(-a, 0), (a, 0), (a, -d), (-a, -d)]
    if s.get("notch"):  # light well on the right-hand side
        ring = [(-a, 0), (a, 0), (a, -6), (a - 1.4, -6), (a - 1.4, -11), (a, -11), (a, -d), (-a, -d)]
    return ring


def conditions(s):
    if s.get("notch"):
        return ["street", "party", "courtyard", "courtyard", "courtyard", "party", "exposed", "party"]
    return ["street", s.get("right", "party"), "exposed", s.get("left", "party")]


def roof_of(s):
    return round(GROUND + s["floors"] * FLOOR + 0.3, 3)


def on_edge(p, q, u, o, z):
    """u metres along edge p->q, o metres out of it."""
    d = np.subtract(q, p) / math.dist(p, q)
    return (p[0] + d[0] * u - d[1] * o, p[1] + d[1] * u + d[0] * o, z)


def make_building(s, path, wall_rgb=None, faults=()):
    reset()
    brick = material("les_brick_" + s["n"][4:], wall_rgb or s["rgb"], "brick")
    trim = material("les_trim", (206, 198, 180))
    glass = material("les_glass", (52, 62, 74))
    iron = material("les_iron", (44, 44, 46))
    shop = material("les_shop_generic", (92, 112, 98))
    roof_m = material("les_roof", (84, 82, 80))
    ring, cond, h = ring_of(s), conditions(s), roof_of(s)
    n = len(ring)
    body = Mesh("body")
    for i, c in enumerate(cond):
        p, q = ring[i], ring[(i + 1) % n]
        length = math.dist(p, q)

        def at(u, o, z, p=p, q=q):
            return on_edge(p, q, u, o, z)

        body.quad([at(0, 0, 0), at(length, 0, 0), at(length, 0, h), at(0, 0, h)], brick,
                  [(0, 0), (length / 2, 0), (length / 2, h / 2), (0, h / 2)])
        # Windows are recess-coloured panels. None on party walls.
        if c != "party" and length > 2:
            count = max(1, int(length // 2.4))
            for k in range(count):
                mid = length * (k + 0.5) / count
                for fl in range(s["floors"]):
                    z = GROUND + fl * FLOOR + 0.8
                    body.quad([at(mid - 0.6, 0.02, z - 0.1), at(mid + 0.6, 0.02, z - 0.1), at(mid + 0.6, 0.02, z + 1.8), at(mid - 0.6, 0.02, z + 1.8)], trim)
                    body.quad([at(mid - 0.48, 0.04, z), at(mid + 0.48, 0.04, z), at(mid + 0.48, 0.04, z + 1.68), at(mid - 0.48, 0.04, z + 1.68)], glass)
        if c == "street":  # cornice: front, top and underside
            z0, z1, out = h - 0.45, h + 0.15, 0.35
            body.quad([at(0, out, z0), at(length, out, z0), at(length, out, z1), at(0, out, z1)], trim)
            body.quad([at(0, out, z1), at(length, out, z1), at(length, 0, z1), at(0, 0, z1)], trim)
            body.quad([at(0, 0, z0), at(length, 0, z0), at(length, out, z0), at(0, out, z0)], trim)
            body.quad([at(0, 0, z0), at(0, out, z0), at(0, out, z1), at(0, 0, z1)], trim)
            body.quad([at(length, out, z0), at(length, 0, z0), at(length, 0, z1), at(length, out, z1)], trim)
    body.quad([(x, o, h) for x, o in ring], roof_m, [(x, o) for x, o in ring])
    objects = [body.build()]

    slot_id, slot_w = s.get("slot", (s["n"][4:], s["w"] - 1.0))
    front = Mesh("storefront_" + slot_id)
    a = slot_w / 2
    front.box((-a, 0.0, 0.0), (a, 0.12, 3.5), shop)
    for k in range(3):
        c = -a + slot_w * (k + 0.5) / 3
        lo = 0.1 if k == 1 else 0.7
        front.quad([(c - slot_w * 0.13, 0.14, lo), (c + slot_w * 0.13, 0.14, lo), (c + slot_w * 0.13, 0.14, 2.6), (c - slot_w * 0.13, 0.14, 2.6)], glass)
    objects.append(front.build())

    if "fe" in s and "no_fire_escape" not in faults:
        edge, offset = s["fe"]
        fe = Mesh("fire_escape_a")
        p = ring[edge]
        mid = math.dist(p, ring[edge + 1]) / 2 + offset + p[0]
        for fl in range(s["floors"]):
            z = GROUND + fl * FLOOR + 0.35
            fe.box((mid - 1.6, 0.0, z), (mid + 1.6, 1.1, z + 0.08), iron)
            fe.box((mid - 1.6, 1.04, z + 0.9), (mid + 1.6, 1.1, z + 0.98), iron)
            for x in (-1.6, -0.8, 0.0, 0.8, 1.54):
                fe.box((mid + x, 1.04, z), (mid + x + 0.06, 1.1, z + 0.9), iron)
            if fl:  # stair flight from the landing below
                x0, x1 = (mid - 1.2, mid + 0.9) if fl % 2 else (mid + 0.9, mid - 1.2)
                fe.quad([(x0, 0.3, z - FLOOR + 0.08), (x0, 0.85, z - FLOOR + 0.08), (x1, 0.85, z), (x1, 0.3, z)], iron)
                fe.quad([(x0, 0.85, z - FLOOR + 0.08), (x0, 0.3, z - FLOOR + 0.08), (x1, 0.3, z), (x1, 0.85, z)], iron)
        objects.append(fe.build())

    if s.get("mesh_collision"):
        hull = Mesh("hull-colonly")
        x, d = s["w"] / 2, s["d"]
        hull.box((-x, -d, 0), (x, 0, h), roof_m)
        objects.append(hull.build())

    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_yup=True,
                              export_apply=True, export_animations=False, export_image_format="AUTO")
    visible = [o for o in objects if not o.name.endswith("-colonly")]
    tris = sum(len(f.vertices) - 2 for o in visible for f in o.data.polygons)
    mats = sorted({m.name for o in visible for m in o.data.materials})
    return tris, mats


def entry(s, anchor, neighbors, model, tris, mats):
    b = math.radians(BEARING)
    out = np.array([math.sin(b), math.cos(b)])  # east, north
    along = np.array([-out[1], out[0]])  # local +X
    en = lambda x, o: [round(float(v), 4) for v in anchor + along * x + out * o]  # noqa: E731
    ring, cond = ring_of(s), conditions(s)
    edges = []
    for i, c in enumerate(cond):
        e = dict(index=i, condition=c, max_projection_m=0.0 if c == "party" else 0.1)
        if c == "street":
            e["max_projection_m"] = 1.15 if "fe" in s and s["fe"][0] == i else 0.4
            e["street_name"] = "SYNTHETIC ST" if i == 0 else "SYNTHETIC AVE"
        p, q = ring[i], ring[(i + 1) % len(ring)]
        if c == "party":
            neighbor = neighbors[1] if p[0] > 0 and q[0] > 0 else neighbors[0]
            if neighbor:
                e["neighbor_id"] = neighbor
        edges.append(e)
    slot_id, slot_w = s.get("slot", (s["n"][4:], s["w"] - 1.0))
    lon, lat = unproject(ORIGIN["easting_m"] + anchor[0], ORIGIN["northing_m"] + anchor[1])
    return {
        "building_id": s["n"], "name": "SYNTHETIC " + s["n"][4:], "tier": s["tier"], "archetype": s["arch"],
        "geo": {"anchor_lonlat": [round(lon, 9), round(lat, 9)]},
        "placement": {"anchor_en_m": en(0, 0), "base_elevation_m": 0.0, "front_bearing_deg": BEARING},
        "footprint_en_m": [en(x, o) for x, o in ring],
        "frontage_edges": [0], "edges": edges,
        "dimensions": {"width_m": s["w"], "depth_m": s["d"], "roof_height_m": roof_of(s), "rooftop_allowance_m": 0.3, "floors": s["floors"] + 1},
        "fire_escape_status": "referenced" if "fe" in s else "none_observed",
        "fire_escapes": [{"node": "fire_escape_a", "edge_index": s["fe"][0], "reference_ids": ["syn_facade"], "confidence": "unknown"}] if "fe" in s else [],
        "storefront_slots": [{"slot_id": slot_id, "edge_index": 0, "anchor_en_m": en(0, 0), "width_m": round(slot_w, 3), "height_m": 3.7}],
        "asset": {
            "model": "models/" + model.name,
            "sha256": hashlib.sha256(model.read_bytes()).hexdigest(),
            "origin": "frontage_midpoint_ground", "front": "+Z", "triangle_count": tris,
            "materials": [{"name": m, "textured": m.startswith("les_brick"), **({} if m.startswith("les_brick") else {"shared_key": m})} for m in mats],
        },
        "collision": {"mode": "asset_mesh" if s.get("mesh_collision") else "footprint_extrusion"},
        "confidence": dict(footprint="unknown", height="unknown", facade="unknown", storefront="unknown"),
        "reference_ids": ["syn_facade"], "verification_status": "generated",
    }


def main():
    b = math.radians(BEARING)
    along = np.array([-math.cos(b), math.sin(b)])
    cursor, rows = 0.0, []
    for i, s in enumerate(SPECS):
        anchor = ROW_START + along * (cursor + s["w"] / 2)
        cursor += s["w"]
        path = OUT / "models" / (s["n"].replace(":", "_") + ".glb")
        tris, mats = make_building(s, path)
        near = (SPECS[i - 1]["n"] if i else None, SPECS[i + 1]["n"] if i + 1 < len(SPECS) else None)
        rows.append(entry(s, anchor, near, path, tris, mats))
        if s["n"] == "syn:slot_02":  # same lot, different building, for the swap test
            alt = {**s, "floors": 5, "rgb": (92, 120, 132)}
            alt.pop("fe")
            alt_path = OUT / "models/syn_slot_02_alt.glb"
            replacement = entry(alt, anchor, near, alt_path, *make_building(alt, alt_path))
    frame = {"frame_id": "les-epsg32118-broome-orchard", "crs_epsg": "EPSG:32118",
             "origin_easting_m": ORIGIN["easting_m"], "origin_northing_m": ORIGIN["northing_m"]}
    doc = {
        "schema": "les-building-manifest", "schema_version": "0.1.0", "manifest_id": "synthetic_block_01", "synthetic": True,
        "generator": {"name": "tools/les_pipeline/build_fixtures.py", "version": "1", "seed": 0},
        "frame": frame,
        "references": [{"ref_id": "syn_facade", "kind": "synthetic", "source": "Invented for testing. Not a real building.", "license": "Project-owned",
                        "retrieved_at": "2026-12-21", "used_for": ["footprint", "height", "facade", "storefront", "fire_escape"]}],
        "buildings": rows,
    }
    (OUT / "synthetic_block_01.json").write_text(json.dumps(doc, indent=1) + "\n")
    (OUT / "slot_02_replacement.json").write_text(json.dumps({**doc, "manifest_id": "synthetic_slot_02_replacement", "buildings": [replacement]}, indent=1) + "\n")
    print("built", [r["building_id"] for r in rows])


if __name__ == "__main__":
    main()
