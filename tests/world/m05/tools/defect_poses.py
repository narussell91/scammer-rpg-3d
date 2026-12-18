#!/usr/bin/env python3
"""Turn world-audit findings into close-up evidence poses (QA only).

    python3 tests/world/m05/tools/defect_poses.py AUDIT.json OUT_POSES.json [--max-per-check 3]

The output uses the m04_pose_manifest/1 schema, so tests/visual/capture.gd
renders it unchanged:

    tests/visual/run_capture.sh OUT LABEL --poses=res://<path to OUT_POSES.json>

(the manifest must live inside the project for res:// access; the runner
writes it under tests/world/m05/evidence/ by default). One camera per finding,
a few metres in front of the measured location, looking at it.
"""
import json
import math
import sys


def unit(x, z):
    n = math.hypot(x, z) or 1.0
    return x / n, z / n


def r3(v):
    return [round(float(a), 3) for a in v]


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    audit = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    cap = 3
    if "--max-per-check" in sys.argv:
        cap = int(sys.argv[sys.argv.index("--max-per-check") + 1])
    poses, per_check = [], {}
    for f in audit.get("findings", []):
        c, w = f["check"], f["where"]
        if per_check.get(c, 0) >= cap:
            continue
        pose = None
        if "world_xz" in w and "leg" in w:          # gaps, cracks, alleys
            x, z = w["world_xz"]
            a = (w["along_m"][0] + w["along_m"][1]) / 2.0
            # The leg direction d is recovered from the record itself:
            # world = d*a + perp(d)*lat, perp(d) = (-dz, dx), lat = 7.7*side.
            lat = 7.7 * w["side"]
            # world = (a*dx - lat*dz, a*dz + lat*dx)  ->  d = M^-1 world
            det = a * a + lat * lat
            dx = (a * x + lat * z) / det
            dz = (a * z - lat * x) / det
            nx, nz = unit(-dz * w["side"], dx * w["side"])   # street -> building
            cam = (x - nx * 4.0, 1.5, z - nz * 4.0)
            pose = {"position": r3(cam), "look_at": r3((x, 1.5, z)), "fov": 40.0}
        elif "edge_mid" in w:                        # missing faces
            x, z = w["edge_mid"]
            ox, oz = w["outward"]
            cam = (x + ox * 9.0, w["height_m"], z + oz * 9.0)
            pose = {"position": r3(cam), "look_at": r3((x, w["height_m"], z)), "fov": 50.0}
        elif "center" in w and "size" in w:          # floating / intersecting props
            x, y, z = w["center"]
            pose = {"position": r3((x + 1.6, max(y, 0.6) + 0.5, z + 1.6)), "look_at": r3((x, y, z)), "fov": 35.0}
        if pose is None:
            continue
        per_check[c] = per_check.get(c, 0) + 1
        poses.append(dict({"id": "defect_" + f["id"], "kind": "art", "projection": "perspective", "ortho_size": 0.0,
                           "up": [0.0, 1.0, 0.0], "finding": f["id"], "note": f["summary"]}, **pose))
    doc = {"schema": "m04_pose_manifest/1", "generated_by": "tests/world/m05/tools/defect_poses.py",
           "source_audit": sys.argv[1], "resolution": [1280, 720], "renderer": "gl_compatibility",
           "world": audit.get("world", "res://world/lower_east_side/broome_orchard.tscn"),
           "defaults": {"near": 0.05, "far": 4000.0, "warmup_frames": 40, "settle_frames": 6}, "poses": poses}
    json.dump(doc, open(out, "w"), indent=2)
    print("wrote %s (%d poses)" % (out, len(poses)))


if __name__ == "__main__":
    main()
