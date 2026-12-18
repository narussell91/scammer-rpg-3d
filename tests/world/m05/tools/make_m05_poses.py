#!/usr/bin/env python3
"""Generate the frozen M05 hero-block pose manifest (QA only).

    python3 tests/world/m05/tools/make_m05_poses.py [--check]

Writes tests/visual/poses/m05_hero_block_poses.json, consumed unchanged by the
M04 capture runner (tests/visual/capture.gd --poses=...). Poses are derived
once from *source* geography (centerlines, sidewalks, footprints, the
location register), never from rendered geometry, so a later world revision
is shot from identical cameras. --check regenerates in memory and exits 1 if
the committed file differs (the poses must stay frozen; bump POSE_VERSION and
regenerate deliberately if a camera has to change).

Conventions (AGENTS.md): metres, Y up, +X east, -Z north. Normalised GeoJSON
stores (x, y) with y = -z, hence W().
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "tests/visual/poses/m05_hero_block_poses.json"
GEO = ROOT / "world/geography"
POSE_VERSION = 1

EYE = 1.62  # pedestrian eye height on a 0.15 m curb-height sidewalk
FIG = {"radius": 0.32, "height": 1.8, "color": [0.95, 0.2, 0.6]}  # player capsule size


def W(p):
    return (float(p[0]), -float(p[1]))


def unit(v):
    n = math.hypot(*v)
    return (v[0] / n, v[1] / n)


def r3(v):
    return [round(float(x), 3) for x in v]


def leg_dirs():
    """Unit direction (world x, z) of each street leg leaving the Broome/Orchard origin."""
    c = json.loads((GEO / "normalized/centerlines.geojson").read_text())
    legs = {}
    for f in c["features"]:
        name = f["properties"].get("full_street_name")
        pts = [W(p) for p in f["geometry"]["coordinates"]]
        if name not in ("BROOME ST", "ORCHARD ST"):
            continue
        for a, b in ((pts[0], pts[-1]), (pts[-1], pts[0])):
            if math.hypot(*a) < 0.01:
                d = unit(b)
                key = ("orchard" if name == "ORCHARD ST" else "broome") + "_" + (
                    ("north" if d[1] < 0 else "south") if name == "ORCHARD ST" else ("east" if d[0] > 0 else "west"))
                legs[key] = d
    assert set(legs) == {"orchard_north", "orchard_south", "broome_east", "broome_west"}, legs
    return legs


def footprints():
    b = json.loads((GEO / "normalized/buildings.geojson").read_text())
    out = {}
    for f in b["features"]:
        g = f["geometry"]
        rings = [g["coordinates"][0]] if g["type"] == "Polygon" else [p[0] for p in g["coordinates"]]
        out.setdefault(f["properties"]["building_id"], []).extend(W(p) for r in rings for p in r)
    return out


def junction(fp, a, b, d, side):
    """Midpoint of the closest pair of *street-front* vertices of two footprints
    (within 9 m of the leg centreline on the given side), and their distance."""
    def front(k):
        n = (-d[1] * side, d[0] * side)
        return [p for p in fp[k] if 0.0 < p[0] * n[0] + p[1] * n[1] < 9.0 and p[0] * d[0] + p[1] * d[1] > 0.0]
    best = None
    for p in front(a):
        for q in front(b):
            dist = math.hypot(p[0] - q[0], p[1] - q[1])
            if best is None or dist < best[0]:
                best = (dist, ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2))
    return best


def art(pid, pos, look, fov=55.0, group="", note="", **kw):
    p = {"id": pid, "kind": "art", "projection": "perspective", "ortho_size": 0.0, "fov": float(fov),
         "position": r3(pos), "look_at": r3(look), "up": [0.0, 1.0, 0.0], "m05_group": group}
    if note:
        p["note"] = note
    p.update(kw)
    return p


def main():
    legs = leg_dirs()
    N, S, E, Wd = legs["orchard_north"], legs["orchard_south"], legs["broome_east"], legs["broome_west"]
    fp = footprints()
    # Locations without a surveyed entrance (out_of_scope rows) get no camera.
    reg = [l for l in json.loads((GEO / "LOCATION_REGISTER.json").read_text())["locations"]
           if l.get("entrance_position") and l.get("entrance_facing")]
    m03 = json.loads((ROOT / "tests/visual/poses/m03_poses.json").read_text())
    poses = []

    # Q02.1 intersection from all four approaches (road centreline, 26 m out).
    for key in ("orchard_north", "orchard_south", "broome_east", "broome_west"):
        d = legs[key]
        poses.append(art("m05_xing_from_" + key, (d[0] * 26, EYE, d[1] * 26), (0, 4.0, 0), 60.0, "intersection",
                         "Approach view along the %s leg centreline toward the Broome/Orchard origin." % key))

    # Q02.2 pedestrian eye level from each sidewalk corner, diagonally across.
    # (a = distance from the Broome centreline along Orchard, b = distance from
    # the Orchard centreline along Broome.) a = 7.1 m stands inside the Broome
    # sidewalk band (curb ~4.7 m, building line ~7.7 m); b = 5.0 m keeps the
    # camera off the corner signal/lamp poles, which stand near the diagonal.
    corners = {}
    for qn, (a, b) in {"ne": (1, 1), "nw": (1, -1), "se": (-1, 1), "sw": (-1, -1)}.items():
        x = a * 7.1 * N[0] + b * 5.0 * E[0]
        z = a * 7.1 * N[1] + b * 5.0 * E[1]
        corners[qn] = (x, z)
    opp = {"ne": "sw", "sw": "ne", "nw": "se", "se": "nw"}
    for qn, (x, z) in corners.items():
        ox, oz = corners[opp[qn]]
        poses.append(art("m05_ped_corner_" + qn, (x, EYE, z), (ox, 2.6, oz), 62.0, "pedestrian",
                         "Pedestrian eye level standing on the %s sidewalk corner, looking across the intersection." % qn.upper()))

    # Q02.3 third-person player perspective: four corners + approach to each entrance.
    def tp(pid, pos, fwd, note):
        f = unit(fwd)
        return {"id": pid, "kind": "third_person", "player_position": r3((pos[0], 0.1524, pos[1])),
                "player_basis_z": r3((-f[0], 0.0, -f[1])), "camera": "default CameraController at spawn",
                "m05_group": "third_person", "note": note, "reference_images": {}}
    for qn, (x, z) in corners.items():
        poses.append(tp("m05_tp_corner_" + qn, (x, z), (-x, -z),
                        "Player on the %s corner facing the intersection centre." % qn.upper()))
    for loc in reg:
        e, f = loc["entrance_position"], loc["entrance_facing"]
        pos = (e[0] + f[0] * 3.0, e[2] + f[2] * 3.0)
        poses.append(tp("m05_tp_entrance_" + loc["business_id"], pos, (-f[0], -f[2]),
                        "Player 3 m out from the %s gameplay entrance marker, facing the door." % loc["display_name"]))

    # Q02.4/5 storefront frontal and oblique: the M03 shop cameras, frozen verbatim
    # so M04 and M05 captures of the same storefront stay directly comparable.
    for p in m03["poses"]:
        if p["id"].startswith("shop_"):
            q = dict(p)
            q["id"] = "m05_" + p["id"]
            q["m05_group"] = "storefront_" + ("front" if p["id"].endswith("_front") else "oblique")
            q["source_pose"] = "tests/visual/poses/m03_poses.json#" + p["id"]
            q["reference_images"] = {}
            poses.append(q)

    # Q02.7 sidewalk and entrance clearance: player-size figure on each marker.
    for loc in reg:
        e, f = loc["entrance_position"], loc["entrance_facing"]
        side = (-f[2], f[0])
        cam = (e[0] + f[0] * 4.5 + side[0] * 1.6, 1.7, e[2] + f[2] * 4.5 + side[1] * 1.6)
        fig = dict(FIG, position=r3((e[0], e[1] + 0.9, e[2])))
        poses.append(art("m05_clear_" + loc["business_id"], cam, (e[0], 1.1, e[2]), 55.0, "clearance",
                         "Entrance clearance: 0.32 x 1.8 m player capsule stands on the gameplay marker.",
                         scale_figure=fig))
        plan = art("m05_plan_" + loc["business_id"], (e[0], 30.0, e[2]), (e[0], 0.0, e[2]), 55.0, "clearance",
                   "Top-down 12 m plan of the entrance: sidewalk width, door position, obstructions.",
                   scale_figure=fig)
        plan.update(projection="ortho", ortho_size=12.0, up=r3((-f[0], 0.0, -f[2])))
        poses.append(plan)

    # Q02.6 building boundary and party walls along the pilot frontages.
    # Pairs are adjacent footprints on the four pilot frontages; gaps > 0.5 m
    # in the *source* footprints are listed in the defect audit.
    pairs = [
        ("bin:1005447", "bin:1090650", "broome_west", -1, "corner building / west neighbour on Broome (south side)"),
        ("bin:1005447", "bin:1005448", "orchard_south", 1, "corner building / Kallmeyer building on Orchard (west side); 1.35 m source gap"),
        ("bin:1005448", "bin:1005449", "orchard_south", 1, "Kallmeyer building / south neighbour on Orchard (west side)"),
        ("bin:1005274", "bin:1005273", "orchard_south", -1, "Sunday to Sunday corner building / south neighbour on Orchard (east side)"),
        ("bin:1005274", "bin:1005275", "broome_east", 1, "Sunday to Sunday corner building / east neighbour on Broome (south side); 1.42 m source gap"),
        ("bin:1005298", "bin:1005284", "orchard_north", 1, "NE corner block / north neighbour on Orchard (east side); 1.82 m source gap"),
    ]
    for a, b, leg, side, desc in pairs:
        d = legs[leg]
        gap, j = junction(fp, a, b, d, side)
        n = (-d[1] * side, d[0] * side)  # normal pointing from the street toward this frontage
        out = (-n[0], -n[1])              # toward the street
        tag = "%s_%s" % (a[4:], b[4:])
        poses.append(art("m05_party_" + tag, (j[0] + out[0] * 10 + d[0] * 3, 1.7, j[1] + out[1] * 10 + d[1] * 3),
                         (j[0], 7.0, j[1]), 62.0, "party_wall",
                         "Party wall / boundary at the %s junction (source gap %.2f m)." % (desc, gap),
                         m05_junction=r3((j[0], 0.0, j[1])), m05_source_gap_m=round(gap, 3)))
        # 11 m out keeps the camera over the roadbed (building lines are ~15.4 m apart).
        poses.append(art("m05_roofline_" + tag, (j[0] + out[0] * 11, 22.0, j[1] + out[1] * 11),
                         (j[0], 10.0, j[1]), 55.0, "party_wall",
                         "Elevated view of the roofline / exposed party wall at the %s junction." % desc))

    # Pilot-area plan (overview of footprints, gaps, entrances).
    poses.append({"id": "m05_pilot_plan", "kind": "art", "projection": "ortho", "ortho_size": 90.0, "fov": 55.0,
                  "position": [0.0, 60.0, 0.0], "look_at": [0.0, 0.0, 0.0], "up": [0.0, 0.0, -1.0],
                  "m05_group": "overview", "note": "90 m orthographic plan centred on the intersection, camera 60 m up (above the tallest pilot roof, short fog path)."})

    doc = {
        "schema": "m04_pose_manifest/1",
        "m05_pose_version": POSE_VERSION,
        "generated_by": "tests/world/m05/tools/make_m05_poses.py",
        "resolution": [1280, 720],
        "renderer": "gl_compatibility",
        "world": "res://world/lower_east_side/broome_orchard.tscn",
        "defaults": {"near": 0.05, "far": 4000.0, "warmup_frames": 40, "settle_frames": 6},
        "note": ("M05 Broome/Orchard hero-block baseline poses, derived from source geography only. "
                 "Same schema as m03_poses.json, captured by tests/visual/capture.gd. Compare like with like "
                 "(same machine, driver and renderer)."),
        "groups": sorted({p["m05_group"] for p in poses}),
        "poses": poses,
    }
    text = json.dumps(doc, indent=2) + "\n"
    if "--check" in sys.argv:
        same = OUT.exists() and OUT.read_text() == text
        print("poses frozen: %s (%d poses)" % ("OK" if same else "DIFFERS", len(poses)))
        sys.exit(0 if same else 1)
    OUT.write_text(text)
    print("wrote %s (%d poses)" % (OUT.relative_to(ROOT), len(poses)))


if __name__ == "__main__":
    main()
