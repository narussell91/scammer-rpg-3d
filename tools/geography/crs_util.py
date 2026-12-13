"""Projected local meters for the Broome / Orchard slice.

Source footprints are published by NYC in NAD83 / New York Long Island
(EPSG:2263, US survey feet) and served by the Socrata API as WGS84
longitude/latitude. The working CRS is the meter version of that same
state-plane projection, EPSG:32118. UTM zone 18N (EPSG:26918) was the
task's candidate and is suitable, but it is a different projection from
the one the city surveyed. EPSG:32118 keeps the source projection and
uses meters.

Godot axes, applied once at mesh emission:
    x = easting - origin_easting
    y = height above the reference ground
    z = -(northing - origin_northing)
"""

from __future__ import annotations

import math

from pyproj import CRS, Transformer

WGS84 = "EPSG:4326"
LOCAL_CRS = "EPSG:32118"
SOURCE_NATIVE_CRS = "EPSG:2263"
REJECTED_UTM = "EPSG:26918"
US_SURVEY_FOOT_M = 1200.0 / 3937.0
INTERNATIONAL_FOOT_M = 0.3048

_TO_LOCAL = Transformer.from_crs(WGS84, LOCAL_CRS, always_xy=True)
_TO_WGS84 = Transformer.from_crs(LOCAL_CRS, WGS84, always_xy=True)
_TO_FEET = Transformer.from_crs(WGS84, SOURCE_NATIVE_CRS, always_xy=True)


def crs_name(epsg: str) -> str:
    return CRS.from_user_input(epsg).name


def project_lonlat(longitude: float, latitude: float) -> tuple[float, float]:
    easting, northing = _TO_LOCAL.transform(longitude, latitude)
    return float(easting), float(northing)


def project_lonlat_arrays(longitude, latitude):
    return _TO_LOCAL.transform(longitude, latitude)


def unproject(easting: float, northing: float) -> tuple[float, float]:
    longitude, latitude = _TO_WGS84.transform(easting, northing)
    return float(longitude), float(latitude)


def project_to_state_feet(longitude: float, latitude: float) -> tuple[float, float]:
    easting, northing = _TO_FEET.transform(longitude, latitude)
    return float(easting), float(northing)


def state_feet_to_meters(easting_ft: float, northing_ft: float) -> tuple[float, float]:
    return easting_ft * US_SURVEY_FOOT_M, northing_ft * US_SURVEY_FOOT_M


def to_godot(east: float, north: float, up: float = 0.0) -> tuple[float, float, float]:
    """Local east/north/up meters to Godot (x east, y up, z south)."""
    return (east, up, -north)


def from_godot(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Inverse of to_godot. Returns east, north, up."""
    return (x, -z, y)


def to_blender(east: float, north: float, up: float = 0.0) -> tuple[float, float, float]:
    """Blender is Z-up with +Y north and +X east. glTF export then maps this
    to Godot once: glTF (x, y, z) = (blender_x, blender_z, -blender_y)."""
    return (east, north, up)


def blender_to_godot(x: float, y: float, z: float) -> tuple[float, float, float]:
    """Model of Blender's glTF Y-up export. Tests compare this with the file."""
    return (x, z, -y)


def yaw_for_forward(dx: float, dz: float) -> float:
    """Godot rotation.y that points a node's -Z axis along (dx, dz).

    Checked against Godot 4.8: yaw 0 faces -Z, yaw -pi/2 faces +X.
    """
    return math.atan2(-dx, -dz)


def godot_basis_floats(yaw: float, origin: tuple[float, float, float]) -> tuple[float, ...]:
    """Twelve floats for a Godot 4 Transform3D.

    Axis order matches Transform3D(Vector3 x, Vector3 y, Vector3 z, origin),
    which Godot 4.8 resolved as X=(cos, 0, -sin), Z=(sin, 0, cos) for yaw.
    """
    c = math.cos(yaw)
    s = math.sin(yaw)
    ox, oy, oz = origin
    return (c, 0.0, -s, 0.0, 1.0, 0.0, s, 0.0, c, ox, oy, oz)
