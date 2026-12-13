"""Load a Blender-space mesh spec and export Godot-ready GLB files.

Blender is Z-up, +Y north, +X east. The glTF exporter converts that to
Y-up once. This script does not rotate the neighborhood on its own.
"""

from __future__ import annotations

import json
import sys

import bpy


def _argv() -> list[str]:
    return sys.argv[sys.argv.index("--") + 1 :]


def _material(name: str, color: list[float]):
    material = bpy.data.materials.get(name)
    if material is None:
        material = bpy.data.materials.new(name)
        material.use_nodes = True
        principled = next((node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED"), None)
        if principled is not None:
            color_input = principled.inputs.get("Base Color") or principled.inputs.get("Color")
            if color_input is not None:
                color_input.default_value = (color[0], color[1], color[2], 1.0)
            if "Metallic" in principled.inputs:
                principled.inputs["Metallic"].default_value = 0.0
            if "Roughness" in principled.inputs:
                principled.inputs["Roughness"].default_value = 1.0
        material.diffuse_color = (color[0], color[1], color[2], 1.0)
    return material


def _add_object(spec: dict):
    mesh = bpy.data.meshes.new(spec["name"])
    mesh.from_pydata(spec["vertices"], [], spec["faces"])
    mesh.update()
    for polygon in mesh.polygons:
        polygon.use_smooth = False
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for polygon in mesh.polygons:
        for loop_index in polygon.loop_indices:
            vertex_index = mesh.loops[loop_index].vertex_index
            uv_layer.data[loop_index].uv = spec["uvs"][vertex_index]
    if spec["name"].endswith("_roof"):
        average = sum(polygon.normal.z for polygon in mesh.polygons) / max(1, len(mesh.polygons))
        if average <= 0.0:
            raise RuntimeError(f"{spec['name']} roof normals point down ({average})")
    obj = bpy.data.objects.new(spec["name"], mesh)
    obj.data.materials.append(_material(spec["material"], spec["base_color"]))
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _export(path: str, objects: list) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
        export_animations=False,
    )


def main() -> None:
    spec_path, buildings_glb, streets_glb, report_path = _argv()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    spec = json.loads(open(spec_path).read())
    grouped = {"buildings": [], "streets": []}
    for item in spec["objects"]:
        grouped[item["group"]].append(_add_object(item))
    if not grouped["buildings"] or not grouped["streets"]:
        raise RuntimeError("Mesh spec is missing buildings or streets.")
    _export(buildings_glb, grouped["buildings"])
    _export(streets_glb, grouped["streets"])
    report = {
        "blender_version": bpy.app.version_string,
        "building_objects": len(grouped["buildings"]),
        "street_objects": len(grouped["streets"]),
        "coordinate_space_in": spec["coordinate_space"],
        "export_yup": True,
        "buildings_glb": buildings_glb,
        "streets_glb": streets_glb,
    }
    with open(report_path, "w") as handle:
        json.dump(report, handle, indent=2)
    print("BLENDER_EXPORT_OK")


if __name__ == "__main__":
    main()
