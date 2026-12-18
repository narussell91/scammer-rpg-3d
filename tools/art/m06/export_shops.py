"""Run with blender -b --python-exit-code 1 --python tools/art/m06/export_shops.py"""

import runpy
import sys
import tempfile
from pathlib import Path
import bpy

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "world/m06/shops"
OUT.mkdir(parents=True, exist_ok=True)


def bake(asset, generator):
    with tempfile.TemporaryDirectory() as temp:
        sys.argv = ["blender", "--", "--out", temp]
        if asset != "lukes":
            sys.argv.extend(["--asset", asset])
        source = ROOT / "tools/art/m05" / ("generate_" + generator + ".py")
        study = runpy.run_path(str(source))
        graph = bpy.context.evaluated_depsgraph_get()
        bpy.ops.object.select_all(action="DESELECT")
        copies = []
        for key, collection in study["C"].items():
            if not ("01" <= key[:2] <= "06"):
                continue
            for obj in list(collection.objects):
                if obj.type not in ("MESH", "FONT"):
                    continue
                mesh = bpy.data.meshes.new_from_object(
                    obj.evaluated_get(graph), depsgraph=graph
                )
                mesh.transform(obj.matrix_world)
                copy = bpy.data.objects.new(asset, mesh)
                bpy.context.scene.collection.objects.link(copy)
                copies.append(copy)
        for copy in copies:
            copy.select_set(True)
        bpy.context.view_layer.objects.active = copies[0]
        bpy.ops.object.join()
        bpy.ops.export_scene.gltf(
            filepath=str(OUT / (asset + ".glb")),
            use_selection=True,
            export_format="GLB",
            export_yup=True,
            export_apply=True,
        )


bake("lukes", "lukes")
for name in ["bar_valentina", "sunday_to_sunday", "colbo", "scarrs", "leisure_centre"]:
    bake(name, "authored_storefronts")
for name in ["corner_restaurant_red", "corner_cafe_blue", "narrow_bar"]:
    bake(name, "location_studies")
