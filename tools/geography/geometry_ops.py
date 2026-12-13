"""2D polygon cleanup, triangulation, and extrusion in local east/north meters."""

from __future__ import annotations

import math

import mapbox_earcut as earcut
import numpy as np
import shapely
from shapely.geometry import (
    GeometryCollection,
    LineString,
    MultiLineString,
    MultiPolygon,
    Polygon,
)
from shapely.ops import unary_union

from crs_util import blender_to_godot, to_blender


MIN_RING_AREA_M2 = 0.5
PARTY_WALL_TOLERANCE_M = 0.08
MIN_WALL_LENGTH_M = 0.30


def polygonal_parts(geom) -> list[Polygon]:
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        geoms = [geom]
    elif isinstance(geom, MultiPolygon):
        geoms = list(geom.geoms)
    elif isinstance(geom, GeometryCollection):
        geoms = []
        for part in geom.geoms:
            geoms.extend(polygonal_parts(part))
    else:
        return []
    kept = []
    for poly in geoms:
        if poly.is_empty or poly.area < MIN_RING_AREA_M2:
            continue
        if not poly.is_valid:
            poly = shapely.make_valid(poly)
            kept.extend(polygonal_parts(poly))
            continue
        kept.append(shapely.orient_polygons(poly))
    return kept


def clean_polygonal(geom, repairs: list, feature_id: str):
    original_valid = geom is not None and (geom.is_empty or geom.is_valid)
    if geom is None or geom.is_empty:
        repairs.append({"id": feature_id, "action": "dropped_empty"})
        return []
    working = geom
    if not working.is_valid:
        working = shapely.make_valid(working)
        repairs.append({"id": feature_id, "action": "make_valid"})
    parts = polygonal_parts(working)
    if not parts and not original_valid:
        repairs.append({"id": feature_id, "action": "dropped_after_repair"})
    return parts


def _open_ring(coords) -> list[tuple[float, float]]:
    points = [(float(x), float(y)) for x, y in coords]
    if len(points) >= 2 and points[0] == points[-1]:
        points = points[:-1]
    deduped = [points[0]] if points else []
    for point in points[1:]:
        if math.hypot(point[0] - deduped[-1][0], point[1] - deduped[-1][1]) > 1e-6:
            deduped.append(point)
    return deduped


def triangulate_polygon(poly: Polygon) -> list[tuple[tuple[float, float], tuple[float, float], tuple[float, float]]]:
    """Ear-clip the polygon. Returned triangles are CCW in east/north."""
    poly = shapely.orient_polygons(poly)
    rings = [_open_ring(poly.exterior.coords)]
    rings.extend(_open_ring(ring.coords) for ring in poly.interiors)
    rings = [ring for ring in rings if len(ring) >= 3]
    if not rings:
        return []
    flat = []
    ends = []
    for ring in rings:
        flat.extend(ring)
        ends.append(len(flat))
    vertices = np.asarray(flat, dtype=np.float64)
    ring_ends = np.asarray(ends, dtype=np.uint32)
    indices = earcut.triangulate_float64(vertices, ring_ends)
    triangles = []
    for i in range(0, len(indices), 3):
        a = flat[int(indices[i])]
        b = flat[int(indices[i + 1])]
        c = flat[int(indices[i + 2])]
        if _signed_area(a, b, c) < 0.0:
            b, c = c, b
        if abs(_signed_area(a, b, c)) < 1e-8:
            continue
        centroid = ((a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0)
        if not poly.covers(shapely.Point(centroid)):
            continue
        triangles.append((a, b, c))
    return triangles


def _signed_area(a, b, c) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _line_parts(geom) -> list[LineString]:
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, LineString):
        return [geom]
    if isinstance(geom, MultiLineString):
        return [part for part in geom.geoms if part.length > 0]
    if isinstance(geom, GeometryCollection):
        parts = []
        for item in geom.geoms:
            parts.extend(_line_parts(item))
        return parts
    return []


def exposed_wall_segments(poly: Polygon, blockers, tolerance_m: float = PARTY_WALL_TOLERANCE_M) -> list[LineString]:
    """Boundary segments that are not shared with a neighboring footprint.

    Rings keep shapely's orientation (exterior CCW, holes CW) so the solid
    is on the left and the outward horizontal normal is to the right.
    """
    poly = shapely.orient_polygons(poly)
    cover = None
    if blockers is not None and not blockers.is_empty:
        cover = blockers.buffer(tolerance_m)
    segments = []
    rings = [poly.exterior, *list(poly.interiors)]
    for ring in rings:
        coords = list(ring.coords)
        for i in range(len(coords) - 1):
            edge = LineString([coords[i], coords[i + 1]])
            if edge.length < 0.05:
                continue
            parts = [edge] if cover is None else _line_parts(edge.difference(cover))
            for part in parts:
                if part.length >= MIN_WALL_LENGTH_M:
                    segments.append(part)
    return segments


def outward_unit(a: tuple[float, float], b: tuple[float, float]) -> tuple[float, float]:
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    length = math.hypot(dx, dy)
    if length < 1e-9:
        return (0.0, 0.0)
    return (dy / length, -dx / length)


class MeshPart:
    def __init__(self, name: str, material: str, color: tuple[float, float, float, float]):
        self.name = name
        self.material = material
        self.color = color
        self.vertices: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, int, int]] = []
        self.uvs: list[tuple[float, float]] = []

    def add_triangle(self, a, b, c, uva, uvb, uvc):
        base = len(self.vertices)
        self.vertices.extend((a, b, c))
        self.uvs.extend((uva, uvb, uvc))
        self.faces.append((base, base + 1, base + 2))

    def godot_triangles(self) -> list[tuple[float, float, float]]:
        coords = []
        for i, j, k in self.faces:
            coords.append(blender_to_godot(*self.vertices[i]))
            coords.append(blender_to_godot(*self.vertices[j]))
            coords.append(blender_to_godot(*self.vertices[k]))
        return coords


def _add_flat_triangles(part: MeshPart, triangles_enh, y_of, uv_of):
    """triangles_enh are CCW in east/north. y_of(point) -> up meters."""
    for a, b, c in triangles_enh:
        pa = to_blender(a[0], a[1], y_of(a))
        pb = to_blender(b[0], b[1], y_of(b))
        pc = to_blender(c[0], c[1], y_of(c))
        # Blender +Z is up. CCW in east/north is CCW seen from above, so the
        # normal points up. Floor triangles pass reversed winding.
        part.add_triangle(pa, pb, pc, uv_of(a), uv_of(b), uv_of(c))


def extrude_footprint(
    poly: Polygon,
    base_y: float,
    top_y: float,
    name: str,
    wall_color: tuple[float, float, float, float],
    roof_color: tuple[float, float, float, float],
    blockers=None,
    storefront_edges: list[LineString] | None = None,
    storefront_material: str = "lukes_storefront_placeholder",
    storefront_color: tuple[float, float, float, float] = (0.72, 0.62, 0.52, 1.0),
) -> list[MeshPart]:
    poly = shapely.orient_polygons(poly)
    walls = MeshPart(f"{name}_walls", "building_wall", wall_color)
    roofs = MeshPart(f"{name}_roof", "building_roof", roof_color)
    floors = MeshPart(f"{name}_floor", "building_floor", (wall_color[0] * 0.8, wall_color[1] * 0.8, wall_color[2] * 0.8, 1.0))
    storefront = MeshPart(f"{name}_storefront", storefront_material, storefront_color)
    height = top_y - base_y
    if height <= 0.05:
        return []

    for tri in triangulate_polygon(poly):
        _add_flat_triangles(roofs, [tri], lambda _p: top_y, lambda p: (p[0], p[1]))
        # Reverse winding so the floor normal points down.
        _add_flat_triangles(
            floors,
            [(tri[0], tri[2], tri[1])],
            lambda _p: base_y - 0.02,
            lambda p: (p[0], p[1]),
        )

    for segment in exposed_wall_segments(poly, blockers):
        coords = list(segment.coords)
        for i in range(len(coords) - 1):
            a = (float(coords[i][0]), float(coords[i][1]))
            b = (float(coords[i + 1][0]), float(coords[i + 1][1]))
            length = math.hypot(b[0] - a[0], b[1] - a[1])
            if length < 1e-4:
                continue
            target = walls
            piece = LineString([a, b])
            if storefront_edges:
                for edge in storefront_edges:
                    if piece.distance(edge) < 0.15 and _parallel(piece, edge):
                        target = storefront
                        break
            a0 = to_blender(a[0], a[1], base_y)
            b0 = to_blender(b[0], b[1], base_y)
            a1 = to_blender(a[0], a[1], top_y)
            b1 = to_blender(b[0], b[1], top_y)
            target.add_triangle(a0, b0, b1, (0.0, 0.0), (length, 0.0), (length, height))
            target.add_triangle(a0, b1, a1, (0.0, 0.0), (length, height), (0.0, height))

    return [part for part in (walls, storefront, roofs, floors) if part.faces]


def _parallel(a: LineString, b: LineString) -> bool:
    ac = list(a.coords)
    bc = list(b.coords)
    ax, ay = ac[-1][0] - ac[0][0], ac[-1][1] - ac[0][1]
    bx, by = bc[-1][0] - bc[0][0], bc[-1][1] - bc[0][1]
    la = math.hypot(ax, ay)
    lb = math.hypot(bx, by)
    if la < 1e-6 or lb < 1e-6:
        return False
    return abs((ax * bx + ay * by) / (la * lb)) > 0.9


def surface_mesh(
    poly: Polygon,
    name: str,
    material: str,
    color: tuple[float, float, float, float],
    elevation_m: float,
) -> MeshPart | None:
    part = MeshPart(name, material, color)
    tris = triangulate_polygon(shapely.orient_polygons(poly))
    if not tris:
        return None
    _add_flat_triangles(part, tris, lambda _p: elevation_m, lambda p: (p[0], p[1]))
    return part


def ramp_mesh(
    ring_poly: Polygon,
    inner: Polygon,
    outer: Polygon,
    name: str,
    color: tuple[float, float, float, float],
    inner_y: float,
    outer_y: float,
) -> MeshPart | None:
    part = MeshPart(name, "curb_ramp", color)
    tris = triangulate_polygon(shapely.orient_polygons(ring_poly))
    if not tris:
        return None
    inner_boundary = inner.boundary
    outer_boundary = outer.boundary

    def elevation(point):
        sample = shapely.Point(point)
        d_inner = sample.distance(inner_boundary)
        d_outer = sample.distance(outer_boundary)
        if d_inner <= d_outer:
            return inner_y
        return outer_y

    _add_flat_triangles(part, tris, elevation, lambda p: (p[0], p[1]))
    return part


def polygon_union(polygons: list[Polygon]):
    if not polygons:
        return Polygon()
    return unary_union(polygons)


def iter_polygons(geom) -> list[Polygon]:
    return polygonal_parts(geom)
