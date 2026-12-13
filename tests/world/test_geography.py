"""Geometry and coordinate checks that do not need Godot."""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "geography"))

from crs_util import (  # noqa: E402
    blender_to_godot,
    from_godot,
    project_lonlat,
    to_godot,
    unproject,
    yaw_for_forward,
)
from geometry_ops import exposed_wall_segments, extrude_footprint, triangulate_polygon  # noqa: E402
from shapely.geometry import box  # noqa: E402


class CoordinateTests(unittest.TestCase):
    def test_godot_roundtrip(self):
        self.assertEqual(to_godot(10, 20, 3), (10, 3, -20))
        self.assertEqual(from_godot(10, 3, -20), (10, 20, 3))

    def test_blender_export_mapping(self):
        # Blender (east, north, up) -> glTF/Godot (east, up, south).
        self.assertEqual(blender_to_godot(10, 20, 3), (10, 3, -20))

    def test_projection_roundtrip(self):
        longitude, latitude = -73.9902347, 40.7181323
        east, north = project_lonlat(longitude, latitude)
        back_lon, back_lat = unproject(east, north)
        self.assertAlmostEqual(longitude, back_lon, places=7)
        self.assertAlmostEqual(latitude, back_lat, places=7)

    def test_yaw_matches_godot_48(self):
        # Godot 4.8: yaw 0 faces -Z, yaw -pi/2 faces +X.
        self.assertAlmostEqual(yaw_for_forward(0, -1), 0.0, places=6)
        self.assertAlmostEqual(yaw_for_forward(1, 0), -math.pi / 2, places=6)
        self.assertAlmostEqual(yaw_for_forward(-1, 0), math.pi / 2, places=6)


class MeshTests(unittest.TestCase):
    def test_square_and_hole_area(self):
        square = box(0, 0, 10, 10)
        area = sum(_area(tri) for tri in triangulate_polygon(square))
        self.assertAlmostEqual(area, 100.0, places=4)
        hole = box(0, 0, 10, 10).difference(box(2, 2, 4, 4))
        hole_area = sum(_area(tri) for tri in triangulate_polygon(hole))
        self.assertAlmostEqual(hole_area, 96.0, places=3)

    def test_shared_edge_is_not_a_wall(self):
        left = box(0, 0, 10, 10)
        right = box(10, 0, 20, 10)
        lengths = sorted(round(segment.length, 2) for segment in exposed_wall_segments(left, right))
        self.assertEqual(len(lengths), 3)
        self.assertLess(max(lengths), 10.01)

    def test_wall_normal_points_outward(self):
        parts = {part.name: part for part in extrude_footprint(box(0, 0, 10, 10), 0, 5, "unit", (0.5, 0.5, 0.5, 1), (0.3, 0.3, 0.3, 1))}
        roof_normal = _normal(parts["unit_roof"])
        self.assertGreater(roof_normal[2], 0.9)
        wall_normal = _normal(parts["unit_walls"])
        # The square's south edge faces Blender -Y. At least one wall triangle does.
        self.assertTrue(_has_south_face(parts["unit_walls"]))
        self.assertIsNotNone(wall_normal)


def _area(tri) -> float:
    (a, b, c) = tri
    return abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) * 0.5


def _normal(part):
    a, b, c = (part.vertices[index] for index in part.faces[0])
    ux, uy, uz = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    vx, vy, vz = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    length = math.sqrt(nx * nx + ny * ny + nz * nz)
    return (nx / length, ny / length, nz / length)


def _has_south_face(part) -> bool:
    for face in part.faces:
        a, b, c = (part.vertices[index] for index in face)
        ux, uy, uz = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        vx, vy, vz = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        ny = uz * vx - ux * vz
        if ny < -0.5:
            return True
    return False


if __name__ == "__main__":
    unittest.main()
