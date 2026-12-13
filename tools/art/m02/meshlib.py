"""Shared meters, Godot axes, and glTF export for M02 environment generation.

Godot space is the runtime space. X is east, Y is up, Z is south.
Local geographic files store east/north. Convert once, here:

    godot (x, y, z) = (east, up, -north)

A glTF written by this module is already Y-up. Do not run it through the
Blender glTF basis conversion a second time. Blender's own exporter does
that conversion for the module library; this writer does not.

Node +Z is the facade/prop front. Godot's camera forward is -Z. Those are
different conventions and this module does not treat them as the same.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path

import numpy as np
from pygltflib import (
    GLTF2,
    Accessor,
    Asset,
    Attributes,
    Buffer,
    BufferView,
    Image,
    Material,
    Mesh,
    Node,
    PbrMetallicRoughness,
    Primitive,
    Sampler,
    Scene,
    Texture,
    TextureInfo,
)

UP = np.array([0.0, 1.0, 0.0], dtype=np.float64)
TILE_M = 2.0


def godot_from_en(east: float, north: float, up: float = 0.0) -> np.ndarray:
    return np.array([east, up, -north], dtype=np.float64)


def en_from_godot(point) -> tuple[float, float, float]:
    return float(point[0]), float(-point[2]), float(point[1])


def yaw_for_plus_z(dx: float, dz: float) -> float:
    """Godot rotation.y that points a node's +Z along the horizontal vector (dx, dz).

    Checked: (dx, dz) = (1, 0) -> pi/2, and the Y rotation of +Z is +X.
    """
    return math.atan2(dx, dz)


def rotate_y(point: np.ndarray, yaw: float) -> np.ndarray:
    c = math.cos(yaw)
    s = math.sin(yaw)
    x, y, z = float(point[0]), float(point[1]), float(point[2])
    return np.array([x * c + z * s, y, -x * s + z * c], dtype=np.float64)


def length(vector: np.ndarray) -> float:
    return float(np.linalg.norm(vector))


def unit(vector: np.ndarray) -> np.ndarray:
    scale = length(vector)
    if scale < 1e-12:
        return np.zeros(3, dtype=np.float64)
    return vector / scale


def cross(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.cross(a, b)


class Surface:
    def __init__(self) -> None:
        self.positions: list[tuple[float, float, float]] = []
        self.normals: list[tuple[float, float, float]] = []
        self.uvs: list[tuple[float, float]] = []
        self.indices: list[int] = []

    @property
    def triangles(self) -> int:
        return len(self.indices) // 3


class MeshNode:
    def __init__(self, name: str) -> None:
        self.name = name
        self.surfaces: dict[str, Surface] = {}

    def surface(self, material: str) -> Surface:
        return self.surfaces.setdefault(material, Surface())

    @property
    def triangles(self) -> int:
        return sum(surface.triangles for surface in self.surfaces.values())


class City:
    def __init__(self) -> None:
        self.nodes: list[MeshNode] = []

    def add_node(self, name: str) -> MeshNode:
        node = MeshNode(name)
        self.nodes.append(node)
        return node

    def add_triangle(
        self,
        node: MeshNode,
        material: str,
        a,
        b,
        c,
        uva,
        uvb,
        uvc,
        outward,
    ) -> None:
        a = np.asarray(a, dtype=np.float64)
        b = np.asarray(b, dtype=np.float64)
        c = np.asarray(c, dtype=np.float64)
        normal = cross(b - a, c - a)
        scale = length(normal)
        if scale < 1e-10:
            return
        normal = normal / scale
        if float(np.dot(normal, outward)) < 0.0:
            b, c = c, b
            uvb, uvc = uvc, uvb
            normal = -normal
        surface = node.surface(material)
        base = len(surface.positions)
        for point, uv in ((a, uva), (b, uvb), (c, uvc)):
            surface.positions.append((float(point[0]), float(point[1]), float(point[2])))
            surface.normals.append((float(normal[0]), float(normal[1]), float(normal[2])))
            surface.uvs.append((float(uv[0]), float(uv[1])))
        surface.indices.extend((base, base + 1, base + 2))

    def add_quad(self, node, material, corners, uvs, outward) -> None:
        self.add_triangle(node, material, corners[0], corners[1], corners[2], uvs[0], uvs[1], uvs[2], outward)
        self.add_triangle(node, material, corners[0], corners[2], corners[3], uvs[0], uvs[2], uvs[3], outward)

    def add_panel(self, node, material, origin, tangent, outward, u0, u1, y0, y1, tile=TILE_M, offset=0.0) -> None:
        if u1 - u0 < 0.02 or y1 - y0 < 0.02:
            return

        def point(u, y):
            return origin + tangent * u + UP * y + outward * offset

        corners = [point(u0, y0), point(u1, y0), point(u1, y1), point(u0, y1)]
        uvs = [(u0 / tile, y0 / tile), (u1 / tile, y0 / tile), (u1 / tile, y1 / tile), (u0 / tile, y1 / tile)]
        self.add_quad(node, material, corners, uvs, outward)

    def add_box(self, node, material, center, axis_u, axis_v, axis_w, size_u, size_v, size_w, tile=TILE_M) -> None:
        axis_u = unit(np.asarray(axis_u, dtype=np.float64))
        axis_v = unit(np.asarray(axis_v, dtype=np.float64))
        axis_w = unit(np.asarray(axis_w, dtype=np.float64))
        if float(np.dot(cross(axis_u, axis_v), axis_w)) < 0.0:
            axis_w = -axis_w
        center = np.asarray(center, dtype=np.float64)
        hu, hv, hw = size_u * 0.5, size_v * 0.5, size_w * 0.5
        # (outward, along-width, along-height) with cross(width, height) = outward.
        faces = (
            (axis_w, axis_u, axis_v, hw, hu, hv),
            (-axis_w, axis_v, axis_u, hw, hv, hu),
            (axis_u, axis_v, axis_w, hu, hv, hw),
            (-axis_u, axis_w, axis_v, hu, hw, hv),
            (axis_v, axis_w, axis_u, hv, hw, hu),
            (-axis_v, axis_u, axis_w, hv, hu, hw),
        )
        for outward, du, dv, ho, hdu, hdv in faces:
            corners = [
                center + outward * ho - du * hdu - dv * hdv,
                center + outward * ho + du * hdu - dv * hdv,
                center + outward * ho + du * hdu + dv * hdv,
                center + outward * ho - du * hdu + dv * hdv,
            ]
            uvs = []
            for corner in corners:
                uvs.append((float(np.dot(corner - center, du)) / tile, float(np.dot(corner - center, dv)) / tile))
            self.add_quad(node, material, corners, uvs, outward)

    def fill_with_holes(self, node, material, origin, tangent, outward, u0, u1, y0, y1, holes, tile=TILE_M) -> None:
        """Fill a facade rectangle, leaving hole rectangles open."""
        active = []
        for hole in holes:
            hu0 = max(u0, hole["u0"])
            hu1 = min(u1, hole["u1"])
            hy0 = max(y0, hole["y0"])
            hy1 = min(y1, hole["y1"])
            if hu1 - hu0 > 0.02 and hy1 - hy0 > 0.02:
                active.append((hu0, hu1, hy0, hy1))
        bands = [y0, y1]
        for hu0, hu1, hy0, hy1 in active:
            bands.extend((hy0, hy1))
        bands = sorted(set(bands))
        for ya, yb in zip(bands, bands[1:]):
            if yb - ya < 0.02:
                continue
            cuts = [u0, u1]
            blocking = []
            for hu0, hu1, hy0, hy1 in active:
                if hy0 < yb - 1e-6 and hy1 > ya + 1e-6:
                    cuts.extend((max(u0, hu0), min(u1, hu1)))
                    blocking.append((hu0, hu1))
            cuts = sorted(set(cuts))
            for xa, xb in zip(cuts, cuts[1:]):
                if xb - xa < 0.02:
                    continue
                mid = (xa + xb) * 0.5
                if any(hu0 - 1e-4 <= mid <= hu1 + 1e-4 for hu0, hu1 in blocking):
                    continue
                self.add_panel(node, material, origin, tangent, outward, xa, xb, ya, yb, tile)


def _pad(blob: bytearray, alignment: int = 4) -> None:
    while len(blob) % alignment:
        blob.append(0)


def _view(blob: bytearray, views: list, data: bytes, target: int | None = None) -> int:
    _pad(blob)
    view = BufferView(buffer=0, byteOffset=len(blob), byteLength=len(data))
    if target is not None:
        view.target = target
    views.append(view)
    blob.extend(data)
    return len(views) - 1


def write_glb(path: Path, city: City, materials: dict, images: dict[str, bytes]) -> dict:
    """Write one Y-up GLB. `materials` maps name -> texture, roughness, double_sided."""
    path.parent.mkdir(parents=True, exist_ok=True)
    blob = bytearray()
    views: list = []
    accessors = []
    gltf_materials = []
    textures = []
    gltf_images = []
    material_index: dict[str, int] = {}
    image_index: dict[str, int] = {}

    def add_image(name: str) -> int:
        if name in image_index:
            return image_index[name]
        png = images[name]
        view = _view(blob, views, png)
        gltf_images.append(Image(name=name, bufferView=view, mimeType="image/png"))
        textures.append(Texture(source=len(gltf_images) - 1, sampler=0))
        image_index[name] = len(textures) - 1
        return image_index[name]

    def add_material(name: str) -> int:
        if name in material_index:
            return material_index[name]
        spec = materials[name]
        tex = add_image(spec["texture"])
        gltf_materials.append(
            Material(
                name=name,
                doubleSided=bool(spec.get("double_sided", False)),
                pbrMetallicRoughness=PbrMetallicRoughness(
                    baseColorTexture=TextureInfo(index=tex),
                    metallicFactor=float(spec.get("metallic", 0.0)),
                    roughnessFactor=float(spec.get("roughness", 0.9)),
                ),
            )
        )
        material_index[name] = len(gltf_materials) - 1
        return material_index[name]

    gltf_meshes = []
    gltf_nodes = []
    stats = []
    for node in city.nodes:
        primitives = []
        used = 0
        for mat_name, surface in node.surfaces.items():
            if surface.triangles == 0:
                continue
            pos = np.asarray(surface.positions, dtype=np.float32)
            nrm = np.asarray(surface.normals, dtype=np.float32)
            uv = np.asarray(surface.uvs, dtype=np.float32)
            idx = np.asarray(surface.indices, dtype=np.uint32)
            if not np.isfinite(pos).all() or not np.isfinite(nrm).all():
                raise RuntimeError(f"non-finite vertex in {node.name} / {mat_name}")
            pos_view = _view(blob, views, pos.tobytes(), 34962)
            nrm_view = _view(blob, views, nrm.tobytes(), 34962)
            uv_view = _view(blob, views, uv.tobytes(), 34962)
            idx_view = _view(blob, views, idx.tobytes(), 34963)
            pos_acc = len(accessors)
            accessors.append(
                Accessor(
                    bufferView=pos_view,
                    componentType=5126,
                    count=len(pos),
                    type="VEC3",
                    min=pos.min(axis=0).tolist(),
                    max=pos.max(axis=0).tolist(),
                )
            )
            accessors.append(Accessor(bufferView=nrm_view, componentType=5126, count=len(nrm), type="VEC3"))
            accessors.append(Accessor(bufferView=uv_view, componentType=5126, count=len(uv), type="VEC2"))
            accessors.append(Accessor(bufferView=idx_view, componentType=5125, count=len(idx), type="SCALAR"))
            primitives.append(
                Primitive(
                    attributes=Attributes(POSITION=pos_acc, NORMAL=pos_acc + 1, TEXCOORD_0=pos_acc + 2),
                    indices=pos_acc + 3,
                    material=add_material(mat_name),
                )
            )
            used += surface.triangles
        if not primitives:
            continue
        gltf_meshes.append(Mesh(name=node.name, primitives=primitives))
        gltf_nodes.append(Node(name=node.name, mesh=len(gltf_meshes) - 1))
        stats.append({"name": node.name, "triangles": used, "primitives": len(primitives)})

    gltf = GLTF2(
        asset=Asset(version="2.0", generator="scammer-rpg-m02"),
        scene=0,
        scenes=[Scene(nodes=list(range(len(gltf_nodes))))],
        nodes=gltf_nodes,
        meshes=gltf_meshes,
        materials=gltf_materials,
        textures=textures,
        images=gltf_images,
        samplers=[Sampler(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)],
        accessors=accessors,
        bufferViews=views,
        buffers=[Buffer(byteLength=len(blob))],
    )
    gltf.set_binary_blob(bytes(blob))
    gltf.save(str(path))
    header = path.read_bytes()[:4]
    if header != b"glTF":
        raise RuntimeError(f"{path} is not a GLB")
    return {"nodes": stats, "bytes": path.stat().st_size, "triangles": sum(item["triangles"] for item in stats)}


def parse_glb_summary(path: Path) -> dict:
    """Read back a GLB without trusting the writer that produced it."""
    data = path.read_bytes()
    if data[:4] != b"glTF":
        raise RuntimeError(f"{path} missing glTF magic")
    length = struct.unpack_from("<I", data, 8)[0]
    gltf = GLTF2().load(str(path))
    blob = gltf.binary_blob() or b""
    triangles = 0
    primitives = 0
    mins = np.array([1e9, 1e9, 1e9])
    maxs = np.array([-1e9, -1e9, -1e9])
    materials = []
    for mesh in gltf.meshes or []:
        for prim in mesh.primitives:
            primitives += 1
            accessor = gltf.accessors[prim.indices]
            triangles += accessor.count // 3
            pos = gltf.accessors[prim.attributes.POSITION]
            mins = np.minimum(mins, np.asarray(pos.min))
            maxs = np.maximum(maxs, np.asarray(pos.max))
            if prim.material is not None:
                materials.append(gltf.materials[prim.material].name)
    images = []
    for image in gltf.images or []:
        view = gltf.bufferViews[image.bufferView]
        png = blob[view.byteOffset : view.byteOffset + view.byteLength]
        images.append({"name": image.name, "mime": image.mimeType, "bytes": len(png), "png": png[:8] == b"\x89PNG\r\n\x1a\n"})
    return {
        "file_bytes": len(data),
        "declared_length": length,
        "length_matches": length == len(data),
        "triangles": triangles,
        "primitives": primitives,
        "materials": sorted(set(materials)),
        "bounds_min": [round(float(v), 4) for v in mins],
        "bounds_max": [round(float(v), 4) for v in maxs],
        "images": images,
        "nodes": len(gltf.nodes or []),
    }
