"""Export GLB files through Blender and compose the Godot world scene.

Collision triangles are the same vertices the mesh spec sent to Blender,
converted with blender_to_godot. The exported GLB is checked against that
conversion so the visual mesh and the colliders share one frame.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "geography"))

from crs_util import blender_to_godot, godot_basis_floats, yaw_for_forward  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
BLENDER = Path("/Applications/Blender.app/Contents/MacOS/Blender")
SPEC = ROOT / "world" / "buildings" / "generated" / "mesh_spec.json"
BUILDINGS_GLB = ROOT / "world" / "buildings" / "generated" / "buildings.glb"
STREETS_GLB = ROOT / "world" / "streets" / "generated" / "streets.glb"
REPORT = ROOT / "docs" / "world" / "blender_export.json"


def _run_blender() -> dict:
    if not BLENDER.exists():
        raise RuntimeError(f"Blender not found at {BLENDER}")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    command = [
        str(BLENDER),
        "--background",
        "--python",
        str(ROOT / "tools" / "art" / "blender_export.py"),
        "--",
        str(SPEC),
        str(BUILDINGS_GLB),
        str(STREETS_GLB),
        str(REPORT),
    ]
    completed = subprocess.run(command, check=False, capture_output=True, text=True)
    log_path = ROOT / "docs" / "world" / "blender_export.log"
    log_path.write_text(completed.stdout + "\n" + completed.stderr)
    if completed.returncode != 0 or "BLENDER_EXPORT_OK" not in completed.stdout:
        tail = (completed.stdout + completed.stderr)[-4000:]
        raise RuntimeError(f"Blender export failed.\n{tail}")
    return json.loads(REPORT.read_text())


def _glb_span(path: Path) -> list[float]:
    found = _world_vertices(path)
    bounds_min = found.min(axis=0)
    bounds_max = found.max(axis=0)
    return [round(float(bounds_max[i] - bounds_min[i]), 3) for i in range(3)]


def _world_vertices(path: Path) -> np.ndarray:
    scene = trimesh.load(path, force="scene")
    if isinstance(scene, trimesh.Trimesh):
        return np.asarray(scene.vertices, dtype=np.float64)
    dumped = scene.dump(concatenate=True)
    return np.asarray(dumped.vertices, dtype=np.float64)


def _verify_axis(spec: dict) -> dict:
    expected = []
    for item in spec["objects"]:
        if not item["vertices"]:
            continue
        vertex = item["vertices"][0]
        expected.append(blender_to_godot(*vertex))
        if len(expected) >= 12:
            break
    found = np.vstack([_world_vertices(BUILDINGS_GLB), _world_vertices(STREETS_GLB)])
    misses = []
    for point in expected:
        distances = np.linalg.norm(found - np.asarray(point), axis=1)
        if float(distances.min()) > 0.01:
            misses.append({"expected_godot": point, "nearest_m": float(distances.min())})
    bounds_min = found.min(axis=0).tolist()
    bounds_max = found.max(axis=0).tolist()
    span = [bounds_max[i] - bounds_min[i] for i in range(3)]
    if misses:
        raise RuntimeError(f"GLB vertices do not match the Godot mapping. First miss: {misses[0]}")
    if max(span) > 500 or min(span[:1] + span[2:]) < 20:
        raise RuntimeError(f"GLB bounds look wrong for a neighborhood slice: span {span}")
    return {
        "checked_vertices": len(expected),
        "max_miss_m": 0.01,
        "bounds_min": [round(v, 3) for v in bounds_min],
        "bounds_max": [round(v, 3) for v in bounds_max],
        "span_m": [round(v, 3) for v in span],
    }


def _transform(position: list[float], facing: list[float] | None) -> str:
    if facing is None:
        yaw = 0.0
    else:
        yaw = yaw_for_forward(facing[0], facing[2])
    floats = godot_basis_floats(yaw, (position[0], position[1], position[2]))
    return "Transform3D(" + ", ".join(f"{value:.6f}" for value in floats) + ")"


def _write_scene(origin: dict, locations: list[dict]) -> None:
    subresources = []
    nodes = []
    subresources.append(
        "\n".join(
            [
                '[sub_resource type="Environment" id="Environment_les"]',
                "background_mode = 1",
                "background_color = Color(0.58, 0.65, 0.7, 1)",
                "ambient_light_source = 2",
                "ambient_light_color = Color(0.8, 0.8, 0.78, 1)",
                "ambient_light_energy = 0.6",
                "",
            ]
        )
    )
    spawn = origin["player_spawn"]
    nodes.append(
        "\n".join(
            [
                f'[node name="PlayerSpawn" type="Marker3D" parent="."]',
                f'transform = {_transform(spawn["position_godot"], spawn["forward_godot"])}',
                f'metadata/surface = "{spawn["surface"]}"',
                f'metadata/heading_note = "{spawn["method"]}"',
                "",
            ]
        )
    )
    nodes.append('[node name="Buildings" type="Node3D" parent="."]\n')
    nodes.append('[node name="BuildingVisual" parent="Buildings" instance=ExtResource("1_buildings")]\n')
    nodes.append('[node name="Streets" type="Node3D" parent="."]\n')
    nodes.append('[node name="StreetVisual" parent="Streets" instance=ExtResource("2_streets")]\n')
    nodes.append('[node name="Sidewalks" type="Node3D" parent="."]\n')
    nodes.append('[node name="Entrances" type="Node3D" parent="."]\n')
    for location in locations:
        if location.get("verification_status") not in {"estimated", "verified"}:
            continue
        if not location.get("entrance_position"):
            continue
        nodes.append(
            "\n".join(
                [
                    f'[node name="{location["business_id"]}" type="Marker3D" parent="Entrances"]',
                    f'transform = {_transform(location["entrance_position"], location.get("entrance_facing"))}',
                    f'metadata/business_id = "{location["business_id"]}"',
                    f'metadata/verification_status = "{location["verification_status"]}"',
                    f'metadata/confidence = "{location["confidence"]}"',
                    f'metadata/building_id = "{location.get("building_id") or ""}"',
                    "",
                ]
            )
        )
    nodes.append(
        "\n".join(
            [
                '[node name="Environment" type="Node3D" parent="."]',
                "",
                '[node name="WorldEnvironment" type="WorldEnvironment" parent="Environment"]',
                'environment = SubResource("Environment_les")',
                "",
                '[node name="Sun" type="DirectionalLight3D" parent="Environment"]',
                "rotation_degrees = Vector3(-48, 35, 0)",
                "light_energy = 1.2",
                "shadow_enabled = true",
                "",
            ]
        )
    )
    load_steps = 3 + len(subresources) + 1
    header = "\n".join(
        [
            f"[gd_scene load_steps={load_steps} format=3]",
            "",
            '[ext_resource type="PackedScene" path="res://world/buildings/generated/buildings.glb" id="1_buildings"]',
            '[ext_resource type="PackedScene" path="res://world/streets/generated/streets.glb" id="2_streets"]',
            '[ext_resource type="Script" path="res://world/lower_east_side/world_collision.gd" id="3_collision"]',
            "",
        ]
    )
    scene = header + "\n".join(subresources) + '\n[node name="BroomeOrchard" type="Node3D"]\nscript = ExtResource("3_collision")\n\n' + "\n".join(nodes)
    destination = ROOT / "world" / "lower_east_side" / "broome_orchard.tscn"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(scene)
    test_scene = "\n".join(
        [
            "[gd_scene load_steps=2 format=3]",
            "",
            '[ext_resource type="PackedScene" path="res://world/lower_east_side/broome_orchard.tscn" id="1_world"]',
            "",
            '[node name="TestEnvironment" type="Node3D"]',
            "",
            '[node name="World" parent="." instance=ExtResource("1_world")]',
            "",
        ]
    )
    (ROOT / "tests" / "world" / "test_environment.tscn").write_text(test_scene)


def _manifest(spec: dict, blender_report: dict, axis_report: dict, collision: dict) -> None:
    metrics = json.loads((ROOT / "world" / "geography" / "normalized" / "mesh_metrics.json").read_text())
    triangle_count = metrics["triangle_count"]
    materials = metrics["material_names"]
    assets = []
    for path, asset_id in ((BUILDINGS_GLB, "broome_orchard_buildings"), (STREETS_GLB, "broome_orchard_streets")):
        assets.append(
            {
                "asset_id": asset_id,
                "building_id": None,
                "runtime_path": str(path.relative_to(ROOT)),
                "source_path": "world/buildings/generated/mesh_spec.json",
                "source_url": "https://data.cityofnewyork.us/City-Government/Building-Footprints/5zhs-2jue",
                "license": "NYC Open Data, City of New York / OTI. Geometry only; greybox materials are original and untextured.",
                "dimensions_m": axis_report["span_m"],
                "triangle_count": triangle_count if asset_id.endswith("buildings") else None,
                "material_count": len(materials),
                "texture_sizes_px": [],
                "local_transform": {"translation": [0, 0, 0], "note": "Vertices are already in Godot world meters."},
                "verification_status": "glb_vertices_match_blender_to_godot",
                "assumptions": [
                    "Neutral greybox colors. No storefront texture.",
                    "Luke's Broome-facing wall uses material lukes_storefront_placeholder and can be replaced.",
                ],
                "bytes": path.stat().st_size,
            }
        )
    # Split triangle counts honestly.
    building_tris = sum(len(body["triangles"]) // 9 for body in collision["buildings"])
    ground_tris = sum(len(body["triangles"]) // 9 for body in collision["ground"])
    assets[0]["triangle_count"] = building_tris
    assets[0]["dimensions_m"] = _glb_span(BUILDINGS_GLB)
    assets[1]["triangle_count"] = ground_tris
    assets[1]["dimensions_m"] = _glb_span(STREETS_GLB)
    assets[1]["source_url"] = "https://data.cityofnewyork.us/Transportation/NYC-Planimetric-Database-Roadbed/i36f-5ih7"
    document = {
        "assets": assets,
        "totals": {
            "building_count": metrics["building_count"],
            "mesh_object_count": metrics["mesh_object_count"],
            "triangle_count": building_tris + ground_tris,
            "material_count": len(materials),
            "materials": materials,
            "texture_memory_bytes": 0,
            "exported_bytes": sum(item["bytes"] for item in assets),
            "collision_body_count": len(collision["buildings"]) + len(collision["ground"]),
        },
        "blender": blender_report,
        "axis_check": axis_report,
        "visual_approval": False,
    }
    (ROOT / "docs" / "world" / "ASSET_MANIFEST.json").write_text(json.dumps(document, indent=2))


def export() -> dict:
    spec = json.loads(SPEC.read_text())
    blender_report = _run_blender()
    axis_report = _verify_axis(spec)
    collision = json.loads((ROOT / "world" / "geography" / "normalized" / "collision.json").read_text())
    origin = json.loads((ROOT / "world" / "geography" / "WORLD_ORIGIN.json").read_text())
    locations = json.loads((ROOT / "world" / "geography" / "LOCATION_REGISTER.json").read_text())["locations"]
    _write_scene(origin, locations)
    _manifest(spec, blender_report, axis_report, collision)
    print(json.dumps({"axis_check": axis_report, "blender": blender_report.get("blender_version")}, indent=2))
    return axis_report


def compose_scene() -> int:
    collision = json.loads((ROOT / "world" / "geography" / "normalized" / "collision.json").read_text())
    origin = json.loads((ROOT / "world" / "geography" / "WORLD_ORIGIN.json").read_text())
    locations = json.loads((ROOT / "world" / "geography" / "LOCATION_REGISTER.json").read_text())["locations"]
    _write_scene(origin, locations)
    manifest_path = ROOT / "docs" / "world" / "ASSET_MANIFEST.json"
    if manifest_path.exists() and BUILDINGS_GLB.exists() and STREETS_GLB.exists():
        document = json.loads(manifest_path.read_text())
        spans = {
            "broome_orchard_buildings": _glb_span(BUILDINGS_GLB),
            "broome_orchard_streets": _glb_span(STREETS_GLB),
        }
        for asset in document["assets"]:
            if asset["asset_id"] in spans:
                asset["dimensions_m"] = spans[asset["asset_id"]]
        document["totals"]["collision_body_count"] = len(collision["buildings"]) + len(collision["ground"])
        manifest_path.write_text(json.dumps(document, indent=2))
    scene_path = ROOT / "world" / "lower_east_side" / "broome_orchard.tscn"
    print(json.dumps({"scene_bytes": scene_path.stat().st_size, "scene": str(scene_path)}))
    return 0


def main() -> None:
    if "--scene-only" in sys.argv:
        compose_scene()
        return
    export()


if __name__ == "__main__":
    main()
