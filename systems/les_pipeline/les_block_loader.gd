class_name LesBlockLoader
extends Node3D
## Builds one manifest's buildings as independent child nodes.
##
## Precedence for each building:
##   1. enabled authored override (hero asset)
##   2. generated asset from the manifest
##   3. nothing. The slot is reported and marked; no substitute is invented.
## An authored override that fails to load is an error. The same building's
## generated asset then stands in, with status "generated_override_failed".

signal block_loaded(ok: bool)
signal building_changed(building_id: String, status: String)

const LAYER_WORLD := 1

@export_file("*.json") var manifest_path := ""
## Artist-owned file. Empty means no overrides.
@export_file("*.json") var overrides_path := ""
@export var load_on_ready := true
## Runs the full asset checks and refuses assets with errors. Costs load time;
## turn off for shipped blocks that already passed the validator.
@export var validate_assets := true
@export var overrides_enabled := true
## Outlines the footprint of a building that could not be loaded.
@export var mark_missing := true
@export var verbose := false

var manifest: LesManifest
var diagnostics := LesDiagnostics.new()
## building_id -> {status, path, transform, stats}
var report := {}

var _specs := {}
var _overrides: Array = []


func _ready() -> void:
	if load_on_ready and manifest_path != "":
		load_block()


## True when every building is on screen and there are no errors.
func load_block() -> bool:
	unload_block()
	manifest = LesManifest.load_file(manifest_path)
	diagnostics.merge(manifest.diagnostics)
	if manifest.usable:
		_load_overrides()
		_log("frame %s origin E %.3f N %.3f" % [LesGeoFrame.FRAME_ID, manifest.frame.origin_easting, manifest.frame.origin_northing])
		for spec: Dictionary in manifest.buildings():
			var id: String = spec["building_id"]
			if _specs.has(id):
				continue
			_specs[id] = spec
			if manifest.diagnostics.has_errors(id):
				_set_report(id, "rejected", "", {})
				_mark(spec)
			else:
				_place(spec, diagnostics)
	diagnostics.emit_to_log(verbose)
	var ok := manifest.usable and not diagnostics.has_errors()
	block_loaded.emit(ok)
	return ok


func unload_block() -> void:
	for child in get_children():
		if child.has_meta(&"les_building_id"):
			remove_child(child)
			child.queue_free()
	_specs.clear()
	_overrides.clear()
	report.clear()
	diagnostics = LesDiagnostics.new()


func building_node(building_id: String) -> Node3D:
	for child in get_children():
		if child.get_meta(&"les_building_id", "") == building_id:
			return child
	return null


func spec_of(building_id: String) -> Dictionary:
	return _specs.get(building_id, {})


## Swaps one building for a new manifest entry with the same id. Neighbours are
## not touched. On any error the current building stays and the errors return.
func replace_building(spec: Variant) -> LesDiagnostics:
	if manifest == null or not manifest.usable:
		var none := LesDiagnostics.new()
		none.error("LES-REPLACE-UNKNOWN", "", "", "no block is loaded", "call load_block first")
		return none
	var diag := manifest.check_building(spec)
	if not diag.has_errors() and not _specs.has(spec["building_id"]):
		diag.error("LES-REPLACE-UNKNOWN", spec["building_id"], "", "no such building in this block", "add it to the manifest and reload")
	if not diag.has_errors():
		_place(spec, diag, true)
	if not diag.has_errors():
		var id: String = spec["building_id"]
		_specs[id] = spec
		var all: Array = manifest.data["buildings"]
		for i in all.size():
			if all[i]["building_id"] == id:
				all[i] = spec
	diag.emit_to_log(verbose)
	return diag


## Turns authored overrides on or off, rebuilding only buildings that have one.
func set_overrides_enabled(value: bool) -> void:
	overrides_enabled = value
	var touched := {}
	for o in _overrides:
		touched[o["building_id"]] = true
	for id: String in touched:
		if _specs.has(id):
			var diag := LesDiagnostics.new()
			_place(_specs[id], diag)
			diag.emit_to_log(verbose)


func _load_overrides() -> void:
	if overrides_path == "":
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(overrides_path))
	if parsed == null:
		diagnostics.error("LES-OVERRIDE-FILE", "", overrides_path, "override file is missing or not JSON", "fix the path or the syntax; no authored assets were applied")
		return
	var problems := LesSchema.from_file(LesManifest.OVERRIDES_SCHEMA_PATH).validate(parsed)
	for p in problems:
		diagnostics.error("LES-OVERRIDE-SCHEMA", "", p["path"], p["message"], "see authored_overrides.schema.json")
	if not problems.is_empty():
		return
	var seen := {}
	for o: Dictionary in parsed["overrides"]:
		var id: String = o["building_id"]
		var key := "%s|%s|%s" % [id, o["scope"], o.get("slot_id", "")]
		if manifest.building(id).is_empty():
			diagnostics.warn("LES-OVERRIDE-UNUSED", id, overrides_path, "no such building in this block", "remove it, or check the id")
		elif seen.has(key):
			diagnostics.error("LES-OVERRIDE-DUPLICATE", id, overrides_path, "two overrides target the same thing", "keep one")
		else:
			seen[key] = true
			_overrides.append(o)


func _override_for(id: String, scope: String, slot_id: String = "") -> Dictionary:
	if overrides_enabled:
		for o in _overrides:
			if o["enabled"] and o["building_id"] == id and o["scope"] == scope and o.get("slot_id", "") == slot_id:
				return o
	return {}


## Builds the new node completely before the old one is removed.
func _place(spec: Dictionary, diag: LesDiagnostics, keep_old_on_error := false) -> void:
	var id: String = spec["building_id"]
	var local := LesDiagnostics.new()
	var xf := LesGeoFrame.placement_transform(spec["placement"])
	var status := "missing"
	var stats := {}
	var asset: Node3D = null
	var path := ""

	var hero := _override_for(id, "building")
	if not hero.is_empty():
		path = LesManifest.resolve_path(hero["scene"], overrides_path.get_base_dir())
		asset = LesAssetSource.open(path, id, local)
		status = "authored" if asset != null else "missing"
	if asset == null:
		path = LesManifest.resolve_path(spec["asset"]["model"], manifest.base_dir)
		asset = LesAssetSource.open(path, id, local)
		if asset != null and validate_assets:
			var checks := LesDiagnostics.new()
			stats = LesAssetValidator.validate(asset, spec, path, checks)
			local.merge(checks)
			if checks.has_errors():
				asset.free()
				asset = null
				status = "rejected"
		if asset != null:
			status = "generated" if hero.is_empty() else "generated_override_failed"
	diag.merge(local)
	if asset == null and keep_old_on_error:
		return

	var old := building_node(id)
	if old != null:
		remove_child(old)
		old.queue_free()
	_set_report(id, status, path if asset != null else "", stats)
	if asset == null:
		_mark(spec)
		building_changed.emit(id, status)
		return
	var holder := _holder(spec)
	asset.name = "Asset"
	holder.add_child(asset)
	_add_collision(holder, asset, spec)
	if status != "authored":
		_apply_storefronts(holder, asset, spec, diag)
	_log("%s %s: anchor E %.3f N %.3f, bearing %.2f -> position %s yaw %.4f" % [
		id, status, spec["placement"]["anchor_en_m"][0], spec["placement"]["anchor_en_m"][1],
		spec["placement"]["front_bearing_deg"], xf.origin, xf.basis.get_euler().y])
	building_changed.emit(id, status)


func _holder(spec: Dictionary) -> Node3D:
	var holder := Node3D.new()
	holder.name = String(spec["building_id"]).replace(":", "_")
	holder.set_meta(&"les_building_id", spec["building_id"])
	holder.transform = LesGeoFrame.placement_transform(spec["placement"])
	add_child(holder)
	return holder


func _add_collision(holder: Node3D, asset: Node3D, spec: Dictionary) -> void:
	var ring := LesFootprint.to_local(LesGeoFrame.ring(spec["footprint_en_m"]), holder.transform)
	var faces := PackedVector3Array()
	# An authored scene has no contract collision, so the footprint covers it.
	if report[spec["building_id"]]["status"] == "authored":
		faces = LesFootprint.extrusion_faces(ring, float(spec["dimensions"]["roof_height_m"]))
	else:
		faces = LesAssetValidator.collision_faces(asset, spec, ring)
	_strip_collision(asset)
	if faces.is_empty():
		return
	var shape := ConcavePolygonShape3D.new()
	shape.set_faces(faces)
	var node := CollisionShape3D.new()
	node.shape = shape
	var body := StaticBody3D.new()
	body.name = "Collision"
	body.collision_layer = LAYER_WORLD
	body.collision_mask = 0
	body.add_child(node)
	holder.add_child(body)


## One body per building on the project's layer, whatever the asset brought.
static func _strip_collision(node: Node) -> void:
	for child in node.get_children():
		if child is CollisionObject3D or String(child.name).ends_with("-colonly"):
			node.remove_child(child)
			child.free()
		else:
			_strip_collision(child)


func _apply_storefronts(holder: Node3D, asset: Node3D, spec: Dictionary, diag: LesDiagnostics) -> void:
	var id: String = spec["building_id"]
	var ring := LesGeoFrame.ring(spec["footprint_en_m"])
	for slot: Dictionary in spec["storefront_slots"]:
		var o := _override_for(id, "storefront", slot["slot_id"])
		if o.is_empty():
			continue
		var path := LesManifest.resolve_path(o["scene"], overrides_path.get_base_dir())
		var front := LesAssetSource.open(path, id, diag)
		if front == null:
			continue
		var width := (LesAssetValidator.measure(front)["aabb"] as AABB).size.x
		if absf(width - slot["width_m"]) > 0.25:
			diag.warn("LES-SLOT-FIT", id, path, "storefront is %.2f m wide, slot '%s' is %.2f m" % [width, slot["slot_id"], slot["width_m"]], "it is not stretched to fit; correct the slot or the asset")
		var anchor := LesGeoFrame.en_to_scene(LesGeoFrame.vec2(slot["anchor_en_m"]), holder.position.y)
		var yaw := LesGeoFrame.bearing_to_yaw(LesGeoFrame.bearing_of(LesFootprint.outward(ring, int(slot["edge_index"]))))
		front.name = "Storefront_" + slot["slot_id"]
		_strip_collision(front)
		front.transform = holder.transform.affine_inverse() * Transform3D(Basis(Vector3.UP, yaw), anchor)
		holder.add_child(front)
		# Hide the generic front only once its replacement is in place.
		var generic := asset.find_child("storefront_" + slot["slot_id"], true, false) as Node3D
		if generic != null:
			generic.visible = false
		report[id]["storefronts"][slot["slot_id"]] = path


func _set_report(id: String, status: String, path: String, stats: Dictionary) -> void:
	report[id] = {"status": status, "path": path, "stats": stats, "storefronts": {}}


## Flat outline on the ground. It cannot be mistaken for a building.
func _mark(spec: Dictionary) -> void:
	if not mark_missing:
		return
	var holder := _holder(spec)
	var lines := ImmediateMesh.new()
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.albedo_color = Color(1, 0, 0.8)
	lines.surface_begin(Mesh.PRIMITIVE_LINE_STRIP, mat)
	var ring := LesFootprint.to_local(LesGeoFrame.ring(spec["footprint_en_m"]), holder.transform)
	for i in ring.size() + 1:
		var p := ring[i % ring.size()]
		lines.surface_add_vertex(Vector3(p.x, 0.2, p.y))
	lines.surface_end()
	var view := MeshInstance3D.new()
	view.name = "MissingMarker"
	view.mesh = lines
	holder.add_child(view)
	var label := Label3D.new()
	label.text = "%s\n%s" % [spec["building_id"], report[spec["building_id"]]["status"]]
	label.modulate = Color(1, 0, 0.8)
	label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	label.pixel_size = 0.02
	label.position = Vector3(0, 2.5, 0)
	holder.add_child(label)


func _log(message: String) -> void:
	if verbose:
		print("[LES] " + message)
