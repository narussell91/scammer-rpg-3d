class_name LesGeoFrame
extends RefCounted
## Geographic <-> scene transforms for the surveyed Lower East Side frame.
##
## Origin and CRS come from world/geography/WORLD_ORIGIN.json, the same file the
## surveyed M01-M03 world uses. Projection maths is EPSG:32118 (Lambert
## conformal conic, GRS80), checked against pyproj in tests/les_pipeline.
##
## Eastings are ~300 km. They stay in 64-bit floats and are only stored in a
## 32-bit Vector3 after the origin has been subtracted.
## Scene axes: +X east, +Y up, -Z north.

const ORIGIN_PATH := "res://world/geography/WORLD_ORIGIN.json"
const FRAME_ID := "les-epsg32118-broome-orchard"
const CRS := "EPSG:32118"
## The M06-M08 play world uses an invented grid. It is named so that a manifest
## made for it fails with a useful message instead of landing in the wrong place.
const GAME_GRID_FRAME_ID := "les-game-grid-m08"

const _A := 6378137.0
const _F := 1.0 / 298.257222101
const _LAT0 := 40.0 + 10.0 / 60.0
const _LON0 := -74.0
const _SP1 := 41.0 + 2.0 / 60.0
const _SP2 := 40.0 + 40.0 / 60.0
const _FALSE_E := 300000.0

var origin_easting := 0.0
var origin_northing := 0.0

var _e := sqrt(2.0 * _F - _F * _F)
var _n := 0.0
var _af := 0.0
var _rho0 := 0.0


func _init(easting: float, northing: float) -> void:
	origin_easting = easting
	origin_northing = northing
	var m1 := _m(deg_to_rad(_SP1))
	var m2 := _m(deg_to_rad(_SP2))
	var t1 := _t(deg_to_rad(_SP1))
	var t2 := _t(deg_to_rad(_SP2))
	_n = (log(m1) - log(m2)) / (log(t1) - log(t2))
	_af = _A * m1 / (_n * pow(t1, _n))
	_rho0 = _af * pow(_t(deg_to_rad(_LAT0)), _n)


## Null when the origin file is missing or is not in the expected CRS.
static func load_project_frame(path: String = ORIGIN_PATH) -> LesGeoFrame:
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if typeof(parsed) != TYPE_DICTIONARY or parsed.get("crs_epsg", "") != CRS:
		return null
	return LesGeoFrame.new(float(parsed["origin"]["easting_m"]), float(parsed["origin"]["northing_m"]))


func _m(phi: float) -> float:
	return cos(phi) / sqrt(1.0 - pow(_e * sin(phi), 2.0))


func _t(phi: float) -> float:
	var es := _e * sin(phi)
	return tan(PI / 4.0 - phi / 2.0) / pow((1.0 - es) / (1.0 + es), _e / 2.0)


## Returns [easting, northing] in metres.
func project(longitude: float, latitude: float) -> PackedFloat64Array:
	var rho := _af * pow(_t(deg_to_rad(latitude)), _n)
	var theta := _n * deg_to_rad(longitude - _LON0)
	return PackedFloat64Array([_FALSE_E + rho * sin(theta), _rho0 - rho * cos(theta)])


## Returns [longitude, latitude] in degrees.
func unproject(easting: float, northing: float) -> PackedFloat64Array:
	var de := easting - _FALSE_E
	var dn := _rho0 - northing
	var t := pow(sqrt(de * de + dn * dn) / _af, 1.0 / _n)
	var phi := PI / 2.0 - 2.0 * atan(t)
	for i in 8:
		var es := _e * sin(phi)
		phi = PI / 2.0 - 2.0 * atan(t * pow((1.0 - es) / (1.0 + es), _e / 2.0))
	return PackedFloat64Array([_LON0 + rad_to_deg(atan2(de, dn) / _n), rad_to_deg(phi)])


## Longitude/latitude to metres east and north of the frame origin.
func lonlat_to_en(longitude: float, latitude: float) -> Vector2:
	var p := project(longitude, latitude)
	return Vector2(p[0] - origin_easting, p[1] - origin_northing)


func en_to_lonlat(en: Vector2) -> PackedFloat64Array:
	return unproject(origin_easting + en.x, origin_northing + en.y)


static func en_to_scene(en: Vector2, up: float = 0.0) -> Vector3:
	return Vector3(en.x, up, -en.y)


static func scene_to_en(position: Vector3) -> Vector2:
	return Vector2(position.x, -position.z)


## Compass bearing the front faces -> rotation.y that sends local +Z that way.
static func bearing_to_yaw(bearing_deg: float) -> float:
	return wrapf(PI - deg_to_rad(bearing_deg), -PI, PI)


static func yaw_to_bearing(yaw: float) -> float:
	return fposmod(180.0 - rad_to_deg(yaw), 360.0)


static func bearing_of(direction_en: Vector2) -> float:
	return fposmod(rad_to_deg(atan2(direction_en.x, direction_en.y)), 360.0)


static func placement_transform(placement: Dictionary) -> Transform3D:
	var anchor := LesGeoFrame.vec2(placement["anchor_en_m"])
	return Transform3D(
		Basis(Vector3.UP, bearing_to_yaw(float(placement["front_bearing_deg"]))),
		en_to_scene(anchor, float(placement["base_elevation_m"])))


static func vec2(pair: Array) -> Vector2:
	return Vector2(float(pair[0]), float(pair[1]))


static func ring(points: Array) -> PackedVector2Array:
	var out := PackedVector2Array()
	for p in points:
		out.append(vec2(p))
	return out
