class_name LesManifest
extends RefCounted
## Reads a building manifest and checks everything that does not need the GLB:
## schema, frame, geography, plan geometry, references and neighbour overlap.

const SCHEMA_PATH := "res://systems/les_pipeline/building_manifest.schema.json"
const OVERRIDES_SCHEMA_PATH := "res://systems/les_pipeline/authored_overrides.schema.json"

const FRAME_TOLERANCE_M := 0.001
const LONLAT_TOLERANCE_M := 0.5
const ANCHOR_TOLERANCE_M := 0.05
const BEARING_TOLERANCE_DEG := 1.0
const DIMENSION_TOLERANCE_M := 0.05
const SLOT_ANCHOR_TOLERANCE_M := 0.3
## Survey drafting slack per footprint. Neighbours in the city data cross by up to 0.06 m.
const OVERLAP_SLACK_M := 0.10
const OVERLAP_AREA_M2 := 0.05
const MAX_DISTANCE_M := 5000.0

## Imagery whose terms do not allow this use. Matched against reference sources.
const RESTRICTED_SOURCES := ["google.com/maps", "maps.google.", "maps.app.goo.gl", "goo.gl/maps",
	"maps.googleapis.com", "streetviewpixels", "street view", "streetview"]

var path := ""
var base_dir := ""
var data := {}
var frame: LesGeoFrame
var diagnostics := LesDiagnostics.new()
## False when the document as a whole cannot be used.
var usable := false

var _schema: LesSchema
var _refs := {}


static func load_file(manifest_path: String) -> LesManifest:
	var m := LesManifest.new()
	m.path = manifest_path
	m.base_dir = manifest_path.get_base_dir()
	if not FileAccess.file_exists(manifest_path):
		m.diagnostics.error("LES-MANIFEST-MISSING", "", manifest_path, "manifest file does not exist",
			"check the path; in an exported build add it to the export include filter")
		return m
	var json := JSON.new()
	if json.parse(FileAccess.get_file_as_string(manifest_path)) != OK:
		m.diagnostics.error("LES-MANIFEST-JSON", "", "line %d" % json.get_error_line(), json.get_error_message(), "fix the JSON syntax")
		return m
	m._check(json.data)
	return m


static func from_data(document: Variant, directory: String) -> LesManifest:
	var m := LesManifest.new()
	m.base_dir = directory
	m._check(document)
	return m


func buildings() -> Array:
	return data.get("buildings", []) if usable else []


func building(building_id: String) -> Dictionary:
	for b in buildings():
		if b["building_id"] == building_id:
			return b
	return {}


## Checks one replacement spec in the context of this manifest.
func check_building(spec: Variant) -> LesDiagnostics:
	var keep := diagnostics
	diagnostics = LesDiagnostics.new()
	if _schema_ok(spec, "building", "/replacement"):
		_check_building(spec, "/replacement")
		for other in buildings():
			if other["building_id"] != spec["building_id"]:
				_check_overlap(spec, other)
	var result := diagnostics
	diagnostics = keep
	return result


static func resolve_path(model: String, directory: String) -> String:
	return model if model.begins_with("res://") or model.begins_with("user://") else directory.path_join(model)


func _check(document: Variant) -> void:
	_schema = LesSchema.from_file(SCHEMA_PATH)
	if _schema == null:
		diagnostics.error("LES-SCHEMA-MISSING", "", SCHEMA_PATH, "contract schema could not be read", "add it to the export include filter")
		return
	if document is Dictionary and document.get("schema_version") is String and not RegEx.create_from_string("^0\\.1\\.").search(document["schema_version"]):
		diagnostics.error("LES-SCHEMA-VERSION", "", "/schema_version", "manifest is version %s, this loader reads 0.1.x" % document["schema_version"], "regenerate the manifest or update the loader")
		return
	if not _schema_ok(document, "", ""):
		return
	data = document
	if not _check_frame():
		return
	usable = true
	for i in data["references"].size():
		_check_reference(data["references"][i], "/references/%d" % i)
	var seen := {}
	for i in data["buildings"].size():
		var b: Dictionary = data["buildings"][i]
		var at := "/buildings/%d" % i
		if seen.has(b["building_id"]):
			diagnostics.error("LES-ID-DUPLICATE", b["building_id"], at, "building_id is already used by /buildings/%d" % seen[b["building_id"]], "one entry per building")
		seen[b["building_id"]] = i
		_check_building(b, at)
		for j in i:
			_check_overlap(b, data["buildings"][j])


func _schema_ok(value: Variant, definition: String, prefix: String) -> bool:
	var problems := _schema.validate(value, definition)
	for p in problems:
		diagnostics.error("LES-SCHEMA", _id_at(value, p["path"]), prefix + p["path"], p["message"], "see building_manifest.schema.json")
	return problems.is_empty()


static func _id_at(document: Variant, pointer: String) -> String:
	if not document is Dictionary:
		return ""
	if document.get("building_id") is String:
		return document["building_id"]
	var parts := pointer.split("/")
	if parts.size() > 2 and parts[1] == "buildings" and document["buildings"] is Array:
		var b: Variant = document["buildings"][int(parts[2])]
		if b is Dictionary and b.get("building_id") is String:
			return b["building_id"]
	return ""


func _check_frame() -> bool:
	frame = LesGeoFrame.load_project_frame()
	if frame == null:
		diagnostics.error("LES-FRAME-ORIGIN", "", LesGeoFrame.ORIGIN_PATH, "world origin is missing or not %s" % LesGeoFrame.CRS, "restore the file, or add it to the export include filter")
		return false
	var f: Dictionary = data["frame"]
	if f["frame_id"] == LesGeoFrame.GAME_GRID_FRAME_ID:
		diagnostics.error("LES-FRAME-MISMATCH", "", "/frame/frame_id", "manifest targets the invented M08 game grid, not the surveyed frame", "surveyed buildings cannot be placed on that grid; use frame_id %s" % LesGeoFrame.FRAME_ID)
		return false
	if f["frame_id"] != LesGeoFrame.FRAME_ID or f["crs_epsg"] != LesGeoFrame.CRS:
		diagnostics.error("LES-FRAME-MISMATCH", "", "/frame", "frame is %s / %s, expected %s / %s" % [f["frame_id"], f["crs_epsg"], LesGeoFrame.FRAME_ID, LesGeoFrame.CRS], "reproject to EPSG:32118 upstream")
		return false
	var de: float = f["origin_easting_m"] - frame.origin_easting
	var dn: float = f["origin_northing_m"] - frame.origin_northing
	if absf(de) > FRAME_TOLERANCE_M or absf(dn) > FRAME_TOLERANCE_M:
		diagnostics.error("LES-FRAME-ORIGIN", "", "/frame", "origin differs from WORLD_ORIGIN.json by %.3f m east, %.3f m north" % [de, dn], "copy the origin from world/geography/WORLD_ORIGIN.json")
		return false
	return true


func _check_reference(r: Dictionary, at: String) -> void:
	if _refs.has(r["ref_id"]):
		diagnostics.error("LES-REF-DUPLICATE", "", at, "ref_id '%s' is used twice" % r["ref_id"], "give each reference its own id")
	_refs[r["ref_id"]] = r
	var text := (String(r["source"]) + " " + String(r.get("note", ""))).to_lower()
	for needle in RESTRICTED_SOURCES:
		if text.contains(needle):
			diagnostics.error("LES-REF-RESTRICTED", "", at + "/source", "reference '%s' points at Google Maps or Street View" % r["ref_id"], "remove it and anything derived from it; use open data or owner photos")
			break
	if r["kind"] == "synthetic" and not data["synthetic"]:
		diagnostics.error("LES-REF-SYNTHETIC", "", at + "/kind", "a real manifest cites a synthetic reference", "cite the real source")


func _check_building(b: Dictionary, at: String) -> void:
	var id: String = b["building_id"]
	if id.begins_with("syn:") != bool(data["synthetic"]):
		diagnostics.error("LES-ID-NAMESPACE", id, at + "/building_id", "synthetic=%s does not allow this id" % data["synthetic"], "real buildings use bin:<BIN>, fixtures use syn:<name>")
	if id.begins_with("bin:") and id.ends_with("000000"):
		diagnostics.error("LES-ID-PLACEHOLDER", id, at + "/building_id", "this is a borough placeholder BIN shared by many structures", "resolve the real BIN, or raise it as a contract question")
	for r in b["reference_ids"]:
		_need_ref(r, id, at + "/reference_ids")

	var ring := LesGeoFrame.ring(b["footprint_en_m"])
	var anchor := LesGeoFrame.vec2(b["placement"]["anchor_en_m"])
	if absf(anchor.x + 73.99) < 1.0 and absf(anchor.y - 40.72) < 1.0:
		diagnostics.error("LES-GEO-DEGREES", id, at + "/placement/anchor_en_m", "%s is longitude/latitude, not metres" % anchor, "project to EPSG:32118 and subtract the frame origin")
		return
	if anchor.length() > MAX_DISTANCE_M:
		diagnostics.error("LES-GEO-RANGE", id, at + "/placement/anchor_en_m", "anchor is %.0f m from the origin" % anchor.length(), "subtract the frame origin from the projected easting/northing")
		return
	# Owner decision 2026-12-21: the world stays flat for now. A raised building
	# would float above, or sink into, level streets.
	if not is_zero_approx(b["placement"]["base_elevation_m"]):
		diagnostics.error("LES-ELEVATION", id, at + "/placement/base_elevation_m", "base elevation is %.2f m, but the world is flat" % b["placement"]["base_elevation_m"], "set it to 0; keep the real value in geo.ground_elevation_navd88_ft")
	var lonlat: Array = b["geo"]["anchor_lonlat"]
	var geo_en := frame.lonlat_to_en(float(lonlat[0]), float(lonlat[1]))
	if geo_en.distance_to(anchor) > LONLAT_TOLERANCE_M:
		diagnostics.error("LES-GEO-MISMATCH", id, at + "/geo/anchor_lonlat", "projects to east %.2f north %.2f, but anchor_en_m is east %.2f north %.2f" % [geo_en.x, geo_en.y, anchor.x, anchor.y], "check for swapped lon/lat, a missed projection or a different origin")
	if not _check_ring(b, ring, anchor, id, at):
		return
	_check_edges(b, ring, id, at)
	_check_fire_escapes(b, id, at)
	_check_slots(b, ring, id, at)


func _check_ring(b: Dictionary, ring: PackedVector2Array, anchor: Vector2, id: String, at: String) -> bool:
	if ring[0].distance_to(ring[-1]) < 0.001:
		diagnostics.error("LES-FOOTPRINT-CLOSED", id, at + "/footprint_en_m", "first vertex is repeated at the end", "drop the closing vertex")
		return false
	if not LesFootprint.is_simple(ring):
		diagnostics.error("LES-FOOTPRINT-INVALID", id, at + "/footprint_en_m", "ring crosses itself or is degenerate", "repair the polygon upstream")
		return false
	if LesFootprint.signed_area(ring) < 0.0:
		diagnostics.error("LES-FOOTPRINT-WINDING", id, at + "/footprint_en_m", "ring is clockwise", "reverse it; edge outward directions depend on the order")
		return false
	var front := LesFootprint.frontage(ring, b["frontage_edges"])
	if front.is_empty():
		diagnostics.error("LES-FRONTAGE-EDGES", id, at + "/frontage_edges", "indices are out of range or not one consecutive run", "list neighbouring edges of footprint_en_m")
		return false
	if (front["midpoint"] as Vector2).distance_to(anchor) > ANCHOR_TOLERANCE_M:
		diagnostics.error("LES-ANCHOR", id, at + "/placement/anchor_en_m", "anchor is %.2f m from the frontage midpoint (%.3f, %.3f)" % [front["midpoint"].distance_to(anchor), front["midpoint"].x, front["midpoint"].y], "the asset origin is the midpoint of frontage_edges at ground")
	var bearing := LesGeoFrame.bearing_of(front["outward"])
	var off := absf(wrapf(bearing - float(b["placement"]["front_bearing_deg"]), -180.0, 180.0))
	if off > BEARING_TOLERANCE_DEG:
		diagnostics.error("LES-BEARING", id, at + "/placement/front_bearing_deg", "front_bearing_deg is %.2f, the frontage faces %.2f" % [b["placement"]["front_bearing_deg"], bearing], "use the outward compass bearing of the frontage")
	var size := LesFootprint.bounds(LesFootprint.to_local(ring, LesGeoFrame.placement_transform(b["placement"]))).size
	var dims: Dictionary = b["dimensions"]
	if absf(size.x - dims["width_m"]) > DIMENSION_TOLERANCE_M or absf(size.y - dims["depth_m"]) > DIMENSION_TOLERANCE_M:
		diagnostics.error("LES-DIMENSIONS", id, at + "/dimensions", "declared %.2f x %.2f m, footprint measures %.2f x %.2f m along the frontage axes" % [dims["width_m"], dims["depth_m"], size.x, size.y], "measure width along the frontage and depth behind it")
	return true


func _check_edges(b: Dictionary, ring: PackedVector2Array, id: String, at: String) -> void:
	var seen := {}
	for e in b["edges"]:
		seen[int(e["index"])] = e
		if e["condition"] == "party" and e["max_projection_m"] > 0.0:
			diagnostics.error("LES-PARTY-PROJECTION", id, at + "/edges", "party edge %d allows %.2f m of projection into the neighbour" % [e["index"], e["max_projection_m"]], "party walls need max_projection_m 0")
	if seen.size() != ring.size() or b["edges"].size() != ring.size() or not seen.has(ring.size() - 1):
		diagnostics.error("LES-EDGE-COVERAGE", id, at + "/edges", "%d edge entries for a %d-edge footprint" % [seen.size(), ring.size()], "classify every edge exactly once")
	for i in b["frontage_edges"]:
		if seen.has(int(i)) and seen[int(i)]["condition"] != "street":
			diagnostics.error("LES-FRONTAGE-CONDITION", id, at + "/edges", "frontage edge %d is '%s'" % [i, seen[int(i)]["condition"]], "the primary frontage must face a street")


func _check_fire_escapes(b: Dictionary, id: String, at: String) -> void:
	var listed: Array = b["fire_escapes"]
	if (b["fire_escape_status"] == "referenced") == listed.is_empty():
		diagnostics.error("LES-FE-STATUS", id, at + "/fire_escape_status", "status '%s' with %d listed fire escapes" % [b["fire_escape_status"], listed.size()], "list them only when a reference shows them")
	for i in listed.size():
		var fe: Dictionary = listed[i]
		var where := "%s/fire_escapes/%d" % [at, i]
		if edge_condition(b, int(fe["edge_index"])) in ["party", ""]:
			diagnostics.error("LES-FE-PARTY", id, where, "%s is on edge %d, a party wall or an edge that does not exist" % [fe["node"], fe["edge_index"]], "move it to the edge the reference shows")
		for r in fe["reference_ids"]:
			if _need_ref(r, id, where) and not _refs[r]["used_for"].has("fire_escape"):
				diagnostics.error("LES-FE-EVIDENCE", id, where, "reference '%s' is not evidence for a fire escape" % r, "cite one whose used_for includes fire_escape")


func _check_slots(b: Dictionary, ring: PackedVector2Array, id: String, at: String) -> void:
	var seen := {}
	for i in b["storefront_slots"].size():
		var slot: Dictionary = b["storefront_slots"][i]
		var where := "%s/storefront_slots/%d" % [at, i]
		if seen.has(slot["slot_id"]):
			diagnostics.error("LES-SLOT-DUPLICATE", id, where, "slot_id '%s' is used twice" % slot["slot_id"], "slot ids are unique per building")
		seen[slot["slot_id"]] = true
		var e := int(slot["edge_index"])
		if edge_condition(b, e) != "street":
			diagnostics.error("LES-SLOT-EDGE", id, where, "storefront is on edge %d, which is not a street edge" % e, "storefronts go on street edges")
			continue
		var a := ring[e]
		var c := ring[(e + 1) % ring.size()]
		var p := LesGeoFrame.vec2(slot["anchor_en_m"])
		if Geometry2D.get_closest_point_to_segment(p, a, c).distance_to(p) > SLOT_ANCHOR_TOLERANCE_M:
			diagnostics.error("LES-SLOT-ANCHOR", id, where, "slot anchor is not on edge %d" % e, "use the midpoint of the shopfront on that edge")
		elif slot["width_m"] * 0.5 > minf(p.distance_to(a), p.distance_to(c)) + SLOT_ANCHOR_TOLERANCE_M:
			diagnostics.error("LES-SLOT-WIDTH", id, where, "%.2f m shopfront runs past the end of edge %d" % [slot["width_m"], e], "reduce width_m or move the anchor")


func _check_overlap(a: Dictionary, b: Dictionary) -> void:
	var area := LesFootprint.deep_overlap(LesGeoFrame.ring(a["footprint_en_m"]), LesGeoFrame.ring(b["footprint_en_m"]), OVERLAP_SLACK_M)
	if area > OVERLAP_AREA_M2:
		diagnostics.error("LES-OVERLAP", a["building_id"], "/footprint_en_m", "overlaps %s by %.2f m2 beyond survey slack" % [b["building_id"], area], "check the footprints, or whether one building has two ids")


func _need_ref(ref_id: String, id: String, at: String) -> bool:
	if _refs.has(ref_id):
		return true
	diagnostics.error("LES-REF-UNKNOWN", id, at, "reference '%s' is not listed" % ref_id, "add it to /references")
	return false


static func edge_condition(b: Dictionary, index: int) -> String:
	for e in b["edges"]:
		if int(e["index"]) == index:
			return e["condition"]
	return ""
