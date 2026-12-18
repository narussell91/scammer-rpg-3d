extends SceneTree
## M05-QA Q04: validation of authored location placement (QA only, no production edits).
##
##   godot --headless --path . -s res://tests/world/m05/placement_validation.gd -- \
##     --out=/abs/placement.json [--world=res://world/lower_east_side/broome_orchard.tscn] \
##     [--manifest=res://path/to/m05_location_placement.json] [--self-test]
##
## Sources validated:
##   * the M03 business manifest + storefront slots (StorefrontAdapter path; always),
##   * an optional M05 placement manifest (schema m05_location_placement/1, see
##     docs/qa/m05/PLACEMENT_VALIDATION.md); absent => manifest-only checks report NOT_APPLICABLE,
##   * the instantiated world (runtime checks),
##   * the frozen entrance-marker baseline tests/world/m05/baseline/entrance_markers.json.
##
## --self-test additionally runs negative controls: static fixtures under
## tests/world/m05/fixtures/placement/ and in-memory world mutations, each of
## which must be caught by the named check. Nothing is written to res://.
##
## Exit codes: 0 all checks PASS or NOT_APPLICABLE; 1 at least one FAIL
## (or a negative control was not caught); 2 the validator itself could not run.

const BUSINESS_MANIFEST := "res://assets/models/businesses/MANIFEST.json"
const SLOTS := "res://world/buildings/generated/m02/STOREFRONT_SLOTS.json"
const REGISTER := "res://world/geography/LOCATION_REGISTER.json"
const ENTRANCE_BASELINE := "res://tests/world/m05/baseline/entrance_markers.json"
const FIXTURES := "res://tests/world/m05/fixtures/placement/"
const WORLD_LIMIT_M := 500.0
const POS_TOL_M := 0.02
const YAW_TOL_DEG := 1.0
const OVERRIDE_POS_TOL_M := 0.001
const OVERRIDE_YAW_TOL_DEG := 0.01
const PLAYER_RADIUS := 0.32
const PLAYER_HEIGHT := 1.8
const ID_PATTERN := "^[a-z][a-z0-9_]*$"
const VISUAL_PROBE_LAYER := 1 << 19

var args := {}
var checks: Array = []          # {id, name, status, details[]}
var controls: Array = []        # negative controls
var world_path := "res://world/lower_east_side/broome_orchard.tscn"


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--"):
			var kv := a.substr(2).split("=", true, 1)
			args[kv[0]] = kv[1] if kv.size() > 1 else "true"
	_run.call_deferred()


func _run() -> void:
	world_path = str(args.get("world", world_path))
	var manifest_path := str(args.get("manifest", ""))
	var m05: Variant = null
	if manifest_path != "":
		m05 = _read_json(manifest_path)
		if m05 == null:
			_fatal("cannot read M05 manifest %s" % manifest_path)
			return
	var business: Variant = _read_json(BUSINESS_MANIFEST)
	var slots: Variant = _read_json(SLOTS)
	var register: Variant = _read_json(REGISTER)
	var baseline: Variant = _read_json(ENTRANCE_BASELINE)
	if business == null or slots == null or register == null or baseline == null:
		_fatal("missing a required source file (business manifest, slots, register or entrance baseline)")
		return

	# ---- static checks
	_add(_check_unique_static("S1_unique_ids", business, slots, register, m05))
	_add(_check_paths("S2_asset_paths", business, m05))
	_add(_check_finite_static("S3_finite_manifest_transforms", slots, m05))

	# ---- runtime checks on two independent instances of the world
	var w1 := await _load_world()
	if w1 == null:
		_fatal("world %s did not instantiate" % world_path)
		return
	var sig1 := _signature(w1)
	_add(_check_unique_runtime("R1_unique_runtime_nodes", w1, m05))
	_add(_check_finite_runtime("R2_finite_runtime_transforms", w1))
	_add(_check_replacement("R3_procedural_replacement", w1, business, slots, m05))
	_add(_check_overrides("R4_manual_override_persistence", w1, m05))
	_add(await _check_entrances("R5_entrance_markers_preserved", w1, baseline))
	w1.queue_free()
	await process_frame
	var w2 := await _load_world()
	var sig2 := _signature(w2)
	_add(_check_determinism("R6_deterministic_placement", sig1, sig2))

	# ---- negative controls (validator self-test)
	if args.has("self-test"):
		await _self_test(w2, business, slots, register, baseline)
	w2.queue_free()
	await process_frame
	_finish(sig1)


# ------------------------------------------------------------------ static
func _check_unique_static(cid: String, business: Variant, slots: Variant, register: Variant, m05: Variant) -> Dictionary:
	var r := _result(cid, "Unique location IDs in every source")
	var re := RegEx.create_from_string(ID_PATTERN)
	var sets := {
		"business_manifest.assets[].business_id": _ids(business, "assets", "business_id"),
		"storefront_slots.slots[].business_id": _ids(slots, "slots", "business_id"),
		"location_register.locations[].business_id": _ids(register, "locations", "business_id"),
	}
	if m05 != null:
		sets["m05_manifest.locations[].location_id"] = _ids(m05, "locations", "location_id")
	for source in sets:
		var seen := {}
		for id in sets[source]:
			if id == "":
				_fail(r, "%s: empty id" % source)
			elif re.search(id) == null:
				_fail(r, "%s: id '%s' is not snake_case [a-z][a-z0-9_]*" % [source, id])
			if seen.has(id):
				_fail(r, "%s: duplicate id '%s'" % [source, id])
			seen[id] = true
	# Cross-source: every placed business must be a registered location.
	var registered: Array = sets["location_register.locations[].business_id"]
	for id in sets["business_manifest.assets[].business_id"]:
		if not registered.has(id):
			_fail(r, "business manifest id '%s' is not in LOCATION_REGISTER" % id)
	if m05 != null:
		for row in _rows(m05, "locations"):
			var bid := str(row.get("business_id", ""))
			if bid != "" and not registered.has(bid):
				_fail(r, "M05 location '%s' names business_id '%s' that is not in LOCATION_REGISTER" % [row.get("location_id", "?"), bid])
	r.measured = {"sources": sets.keys(), "counts": sets.values().map(func(a): return a.size())}
	return r


func _check_paths(cid: String, business: Variant, m05: Variant) -> Dictionary:
	var r := _result(cid, "Valid asset resource paths that import and contain geometry")
	var paths := {}
	for row in _rows(business, "assets"):
		paths["business:" + str(row.get("business_id", "?"))] = [str(row.get("path", ""))]
	if m05 != null:
		for row in _rows(m05, "locations"):
			paths["m05:" + str(row.get("location_id", "?"))] = _m05_paths(row)
	var checked := 0
	for key in paths:
		if (paths[key] as Array).is_empty():
			_fail(r, "%s: no asset_path / assets[].path" % key)
		for p in paths[key]:
			checked += 1
			var why := _path_problem(p)
			if why != "":
				_fail(r, "%s: %s" % [key, why])
	r.measured = {"paths_checked": checked}
	return r


func _path_problem(p: String) -> String:
	if not p.begins_with("res://"):
		return "path '%s' is not res://" % p
	if not (p.ends_with(".glb") or p.ends_with(".gltf") or p.ends_with(".tscn") or p.ends_with(".scn")):
		return "path '%s' is not a scene/GLB" % p
	if p.contains("art_source/"):
		return "path '%s' points into art_source/ (editable source, not a runtime asset)" % p
	if not ResourceLoader.exists(p):
		return "path '%s' does not exist or is not imported" % p
	var packed := load(p) as PackedScene
	if packed == null:
		return "path '%s' did not load as a PackedScene" % p
	var inst := packed.instantiate()
	var meshes := inst.find_children("*", "MeshInstance3D", true, false)
	var tris := 0
	for m in meshes:
		var mi := m as MeshInstance3D
		if mi.mesh != null:
			for s in mi.mesh.get_surface_count():
				var arr := mi.mesh.surface_get_arrays(s)
				var idx: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
				tris += (idx.size() if idx.size() > 0 else (arr[Mesh.ARRAY_VERTEX] as PackedVector3Array).size()) / 3
	inst.free()
	if tris == 0:
		return "path '%s' contains no triangles" % p
	return ""


func _check_finite_static(cid: String, slots: Variant, m05: Variant) -> Dictionary:
	var r := _result(cid, "Finite, in-bounds manifest transforms")
	var n := 0
	for slot in _rows(slots, "slots"):
		n += 1
		var why := _transform_problem(slot.get("anchor_xyz", null), slot.get("yaw_y", null), [1, 1, 1], false)
		if why != "":
			_fail(r, "slot %s: %s" % [slot.get("business_id", "?"), why])
	if m05 != null:
		for row in _rows(m05, "locations"):
			n += 1
			var why := _transform_problem(row.get("position", null), row.get("yaw_deg", null), row.get("scale", [1, 1, 1]), true)
			if why != "":
				_fail(r, "m05 %s: %s" % [row.get("location_id", "?"), why])
	r.measured = {"transforms_checked": n}
	return r


func _transform_problem(pos: Variant, yaw: Variant, scale: Variant, yaw_in_degrees: bool) -> String:
	if typeof(pos) != TYPE_ARRAY or (pos as Array).size() != 3:
		return "position is not a 3-array"
	for v in pos:
		if not _num(v):
			return "position has a non-numeric component"
		if not is_finite(float(v)):
			return "position is not finite"
		if absf(float(v)) > WORLD_LIMIT_M:
			return "position %s is outside +/-%d m" % [str(pos), int(WORLD_LIMIT_M)]
	if not _num(yaw) or not is_finite(float(yaw)):
		return "yaw is missing or not finite"
	if absf(float(yaw)) > (720.0 if yaw_in_degrees else TAU * 2.0):
		return "yaw %s is out of range" % str(yaw)
	if typeof(scale) != TYPE_ARRAY or (scale as Array).size() != 3:
		return "scale is not a 3-array"
	for v in scale:
		if not _num(v) or not is_finite(float(v)) or float(v) <= 0.0 or float(v) > 10.0:
			return "scale %s must be finite, > 0 and <= 10" % str(scale)
	return ""


# ------------------------------------------------------------------ runtime
func _load_world() -> Node3D:
	var packed := load(world_path) as PackedScene
	if packed == null:
		return null
	var w := packed.instantiate() as Node3D
	root.add_child(w)
	for i in 4:
		await physics_frame
	return w


func _placed_nodes(w: Node, m05: Variant) -> Dictionary:
	## id -> Node3D for every authored placement present in the world.
	var out := {}
	for n in w.find_children("BusinessAsset_*", "Node3D", true, false):
		out["business:" + String(n.name).trim_prefix("BusinessAsset_")] = n
	for n in w.find_children("Location_*", "Node3D", true, false):
		out["location:" + String(n.name).trim_prefix("Location_")] = n
	for n in w.find_children("*", "Node3D", true, false):
		if n.has_meta(&"m05_location_id"):
			out["meta:" + str(n.get_meta(&"m05_location_id"))] = n
	if m05 != null:
		for row in _rows(m05, "locations"):
			var nn := str(row.get("runtime_node", "Location_" + str(row.get("location_id", ""))))
			var found := w.find_child(nn, true, false)
			if found:
				out["location:" + str(row.get("location_id", ""))] = found
	return out


func _check_unique_runtime(cid: String, w: Node, m05: Variant) -> Dictionary:
	var r := _result(cid, "Unique runtime placement nodes and entrance markers")
	var names := {}
	for n in w.find_children("*", "Node3D", true, false):
		var s := String(n.name)
		if s.begins_with("BusinessAsset_") or s.begins_with("Location_") or s.begins_with("storefront_"):
			names[s] = int(names.get(s, 0)) + 1
	for s in names:
		if names[s] > 1:
			_fail(r, "runtime node '%s' appears %d times" % [s, names[s]])
	var ent := w.get_node_or_null("Entrances")
	var ids := {}
	if ent:
		for m in ent.get_children():
			var id := str(m.get_meta(&"business_id", String(m.name)))
			if ids.has(id):
				_fail(r, "entrance business_id '%s' appears on more than one marker" % id)
			ids[id] = true
	var metas := {}
	for n in w.find_children("*", "Node3D", true, false):
		if n.has_meta(&"m05_location_id"):
			var id := str(n.get_meta(&"m05_location_id"))
			if metas.has(id):
				_fail(r, "m05_location_id '%s' is set on more than one node" % id)
			metas[id] = true
	r.measured = {"placement_nodes": names.size(), "entrance_markers": ids.size()}
	return r


func _check_finite_runtime(cid: String, w: Node) -> Dictionary:
	var r := _result(cid, "Finite, non-degenerate global transforms of placed geometry")
	var n := 0
	for top in w.find_children("*", "Node3D", true, false):
		var s := String(top.name)
		if not (s.begins_with("BusinessAsset_") or s.begins_with("Location_") or top.has_meta(&"m05_location_id")):
			continue
		var nodes: Array = [top]
		nodes.append_array(top.find_children("*", "Node3D", true, false))
		for node in nodes:
			n += 1
			var why := _xf_problem((node as Node3D).global_transform)
			if why != "":
				_fail(r, "%s: %s" % [w.get_path_to(node), why])
	var ent := w.get_node_or_null("Entrances")
	if ent:
		for m in ent.get_children():
			n += 1
			var why := _xf_problem((m as Node3D).global_transform)
			if why != "":
				_fail(r, "%s: %s" % [w.get_path_to(m), why])
	r.measured = {"nodes_checked": n}
	return r


func _xf_problem(t: Transform3D) -> String:
	for v in [t.origin, t.basis.x, t.basis.y, t.basis.z]:
		if not (is_finite(v.x) and is_finite(v.y) and is_finite(v.z)):
			return "transform is not finite"
	if absf(t.origin.x) > WORLD_LIMIT_M or absf(t.origin.y) > WORLD_LIMIT_M or absf(t.origin.z) > WORLD_LIMIT_M:
		return "origin %s outside +/-%d m" % [str(t.origin), int(WORLD_LIMIT_M)]
	var det := t.basis.determinant()
	if det <= 1e-6:
		return "basis determinant %.6f (mirrored or degenerate)" % det
	return ""


func _check_replacement(cid: String, w: Node, business: Variant, slots: Variant, m05: Variant) -> Dictionary:
	var r := _result(cid, "Authored geometry replaces the procedural interval: exactly one visible representation, no hole")
	var slot_by_id := {}
	for s in _rows(slots, "slots"):
		slot_by_id[str(s.get("business_id", ""))] = s
	var placed := _placed_nodes(w, m05)
	var detail := {}
	for id in slot_by_id:
		var interval := w.find_child("storefront_" + id, true, false) as Node3D
		var replacement: Node3D = null
		for key in ["business:" + id, "location:" + id, "meta:" + id]:
			if placed.has(key):
				replacement = placed[key]
		var rec := {"interval_visible": interval != null and interval.is_visible_in_tree(), "replacement": replacement != null}
		if replacement == null:
			if interval == null or not interval.is_visible_in_tree():
				_fail(r, "%s: no replacement and the procedural interval is hidden or missing (hole)" % id)
		else:
			var aabb := _global_aabb(replacement)
			rec.replacement_visible = replacement.is_visible_in_tree()
			rec.replacement_aabb = [_arr(aabb.position), _arr(aabb.size)]
			if not replacement.is_visible_in_tree():
				_fail(r, "%s: replacement node is hidden" % id)
			if aabb.size.length() < 0.01:
				_fail(r, "%s: replacement has no visible geometry" % id)
			if interval != null and interval.is_visible_in_tree():
				_fail(r, "%s: procedural interval still visible behind the authored replacement (duplicate facade)" % id)
			# The replacement must sit on its surveyed interval.
			var s: Dictionary = slot_by_id[id]
			var a: Array = s.get("anchor_xyz", [0, 0, 0])
			var anchor := Vector3(float(a[0]), float(a[1]), float(a[2]))
			var along := Basis(Vector3.UP, float(s.get("yaw_y", 0.0))).x
			var c := aabb.get_center()
			var off := Vector2(c.x - anchor.x, c.z - anchor.z)
			var off_along := absf(off.dot(Vector2(along.x, along.z)))
			var off_across := absf(off.dot(Vector2(-along.z, along.x)))
			rec.center_offset_along_m = snappedf(off_along, 0.001)
			rec.center_offset_across_m = snappedf(off_across, 0.001)
			if off_along > float(s.get("width_m", 0.0)) / 2.0 or off_across > 2.0:
				_fail(r, "%s: replacement centre is %.2f m along / %.2f m across from its slot anchor (outside the interval)" % [id, off_along, off_across])
			if aabb.position.y > anchor.y + 0.25:
				_fail(r, "%s: replacement floats %.2f m above the slot ground" % [id, aabb.position.y - anchor.y])
		detail[id] = rec
	# Any extra M05 `replaces` targets must be hidden once the location is placed.
	if m05 != null:
		for row in _rows(m05, "locations"):
			var lid := str(row.get("location_id", ""))
			if not placed.has("location:" + lid):
				_fail(r, "m05 %s: no runtime node (expected %s)" % [lid, row.get("runtime_node", "Location_" + lid)])
				continue
			for target in row.get("replaces", []):
				var t := w.find_child(str(target), true, false) as Node3D
				if t != null and t.is_visible_in_tree():
					_fail(r, "m05 %s: procedural node '%s' it replaces is still visible" % [lid, target])
	r.measured = detail
	return r


func _check_overrides(cid: String, w: Node, m05: Variant) -> Dictionary:
	var r := _result(cid, "Manual overrides are applied exactly at runtime")
	if m05 == null:
		r.status = "NOT_APPLICABLE"
		r.details.append("no M05 placement manifest given (--manifest=); the M03 slot path has no override concept")
		return r
	var placed := _placed_nodes(w, m05)
	var n := 0
	for row in _rows(m05, "locations"):
		if str(row.get("placement_source", "")) != "manual" and not bool(row.get("manual_override", false)):
			continue
		n += 1
		var lid := str(row.get("location_id", ""))
		var node := placed.get("location:" + lid) as Node3D
		if node == null:
			_fail(r, "%s: manual override has no runtime node" % lid)
			continue
		var p: Array = row.get("position", [0, 0, 0])
		var want := Vector3(float(p[0]), float(p[1]), float(p[2]))
		var got := node.global_position
		var yaw_got := rad_to_deg(node.global_transform.basis.get_euler().y)
		var dyaw := absf(wrapf(yaw_got - float(row.get("yaw_deg", 0.0)), -180.0, 180.0))
		if got.distance_to(want) > OVERRIDE_POS_TOL_M:
			_fail(r, "%s: runtime position %s != manual %s (%.4f m)" % [lid, str(got), str(want), got.distance_to(want)])
		if dyaw > OVERRIDE_YAW_TOL_DEG:
			_fail(r, "%s: runtime yaw %.3f deg != manual %.3f deg" % [lid, yaw_got, float(row.get("yaw_deg", 0.0))])
	if n == 0:
		r.status = "NOT_APPLICABLE"
		r.details.append("manifest has no rows with placement_source=manual or manual_override=true")
	r.measured = {"manual_rows": n}
	return r


func _check_entrances(cid: String, w: Node, baseline: Variant) -> Dictionary:
	var r := _result(cid, "Gameplay entrance markers preserved, bindable and not obstructed by placed geometry")
	var ent := w.get_node_or_null("Entrances")
	if ent == null:
		_fail(r, "world has no Entrances node")
		return r
	var probes := _visual_probe_bodies(w)
	for i in 2:
		await physics_frame
	var now := {}
	for m in ent.get_children():
		if m is Marker3D:
			now[str(m.get_meta(&"business_id", String(m.name)))] = m
	var measured := {}
	for row in _rows(baseline, "markers"):
		var id := str(row.business_id)
		var rec := {}
		if not now.has(id):
			_fail(r, "%s: entrance marker missing (present in the M04 baseline)" % id)
			continue
		var m := now[id] as Marker3D
		var want := Vector3(float(row.position[0]), float(row.position[1]), float(row.position[2]))
		var d := m.global_position.distance_to(want)
		var yaw_now := rad_to_deg(m.global_transform.basis.get_euler().y)
		var dang := absf(wrapf(yaw_now - float(row.marker_yaw_deg), -180.0, 180.0))
		rec.moved_m = snappedf(d, 0.0001)
		rec.yaw_delta_deg = snappedf(dang, 0.001)
		if d > POS_TOL_M:
			_fail(r, "%s: marker moved %.3f m from the baseline" % [id, d])
		if dang > YAW_TOL_DEG:
			_fail(r, "%s: marker yaw changed %.2f deg from the baseline" % [id, dang])
		if str(m.get_meta(&"business_id", "")) != id:
			_fail(r, "%s: business_id metadata missing or changed" % id)
		# Player capsule standing on the marker must not overlap world collision.
		var space := (w as Node3D).get_world_3d().direct_space_state
		var q := PhysicsShapeQueryParameters3D.new()
		var cap := CapsuleShape3D.new()
		cap.radius = PLAYER_RADIUS
		cap.height = PLAYER_HEIGHT
		q.shape = cap
		q.collision_mask = 1
		q.transform = Transform3D(Basis(), m.global_position + Vector3(0, PLAYER_HEIGHT / 2.0 + 0.05, 0))
		var hits := space.intersect_shape(q, 8)
		rec.capsule_overlaps = hits.size()
		if not hits.is_empty():
			var who: Array = hits.map(func(h): return str(w.get_path_to(h.collider)) if h.collider else "?")
			_fail(r, "%s: a player capsule on the marker overlaps collision %s" % [id, str(who)])
		# Ground under the marker.
		var down := PhysicsRayQueryParameters3D.create(m.global_position + Vector3(0, 1.0, 0), m.global_position + Vector3(0, -1.0, 0), 1)
		var g := space.intersect_ray(down)
		rec.ground_y = snappedf(float(g.position.y), 0.001) if g else null
		if g.is_empty() or absf(float(g.position.y) - m.global_position.y) > 0.1:
			_fail(r, "%s: no walkable ground within 0.1 m under the marker" % id)
		# A player capsule on the marker must not intersect the *visual* surfaces of
		# placed geometry (decorative meshes have no collision by design, so the
		# collision query above cannot see them).
		var vq := PhysicsShapeQueryParameters3D.new()
		vq.shape = cap
		vq.collision_mask = VISUAL_PROBE_LAYER
		vq.transform = q.transform
		var vhits := space.intersect_shape(vq, 8)
		rec.capsule_overlaps_placed_visual = vhits.size()
		if not vhits.is_empty():
			var names: Array = vhits.map(func(h): return str(h.collider.get_meta(&"source", "?")) if h.collider else "?")
			_fail(r, "%s: a player capsule on the marker intersects placed visual geometry %s" % [id, str(names)])
		measured[id] = rec
	# Binding: the gameplay adapter must still produce one BusinessEntrance per marker.
	var copy := ent.duplicate() as Node3D
	w.add_child(copy)
	var bound := EntranceBinder.bind_markers(copy)
	var bound_ids: Array = bound.map(func(e): return e.business_id)
	for row in _rows(baseline, "markers"):
		if not bound_ids.has(str(row.business_id)):
			_fail(r, "%s: EntranceBinder did not bind a BusinessEntrance" % row.business_id)
	copy.free()
	for b in probes:
		b.free()
	r.measured = {"markers": measured, "bound": bound_ids, "visual_probe_bodies": probes.size()}
	return r


func _signature(w: Node) -> Dictionary:
	## Canonical, order-independent snapshot of everything placement controls.
	var sig := {}
	for n in w.find_children("*", "Node3D", true, false):
		var s := String(n.name)
		var parent := String(n.get_parent().name)
		if s.begins_with("BusinessAsset_") or s.begins_with("Location_") or s.begins_with("storefront_") or parent == "Entrances" or n.has_meta(&"m05_location_id"):
			var t := (n as Node3D).global_transform
			var vals: Array = []
			for v in [t.origin, t.basis.x, t.basis.y, t.basis.z]:
				vals.append_array([snappedf(v.x, 1e-4), snappedf(v.y, 1e-4), snappedf(v.z, 1e-4)])
			var ab := _global_aabb(n)
			sig[str(w.get_path_to(n))] = {"xf": vals, "visible": (n as Node3D).is_visible_in_tree(),
				"aabb": [_arr(ab.position.snappedf(1e-3)), _arr(ab.size.snappedf(1e-3))]}
	return sig


func _check_determinism(cid: String, a: Dictionary, b: Dictionary) -> Dictionary:
	var r := _result(cid, "Deterministic placement across independent world instances")
	var keys := {}
	for k in a: keys[k] = true
	for k in b: keys[k] = true
	for k in keys:
		if not a.has(k) or not b.has(k):
			_fail(r, "%s present in only one instance" % k)
		elif JSON.stringify(a[k]) != JSON.stringify(b[k]):
			_fail(r, "%s differs between instances" % k)
	r.measured = {"nodes": keys.size(), "sha256": _sig_hash(a)}
	return r


# ------------------------------------------------------------------ self-test
func _self_test(w: Node3D, business: Variant, slots: Variant, register: Variant, baseline: Variant) -> void:
	# Static fixtures: each file names the check it must trip.
	var dir := DirAccess.open(FIXTURES)
	var files: Array = []
	if dir:
		for f in dir.get_files():
			if f.ends_with(".json"):
				files.append(f)
	files.sort()
	for f in files:
		var fx: Variant = _read_json(FIXTURES + f)
		var expect: String = str(fx.get("expect_fail", "")) if fx is Dictionary else ""
		var results := [
			_check_unique_static("S1_unique_ids", business, slots, register, fx),
			_check_paths("S2_asset_paths", business, fx),
			_check_finite_static("S3_finite_manifest_transforms", slots, fx),
		]
		var failed: Array = results.filter(func(x): return x.status == "FAIL").map(func(x): return x.id)
		var ok := (expect == "" and failed.is_empty()) or (expect != "" and failed == [expect])
		controls.append({"control": "fixture:" + f, "expect_fail": expect if expect != "" else "none", "failed": failed, "caught": ok})
	# Runtime mutations on an in-memory world (never saved).
	var muts := [
		["show_procedural_interval", "R3_procedural_replacement"],
		["hide_interval_and_replacement", "R3_procedural_replacement"],
		["move_entrance_marker", "R5_entrance_markers_preserved"],
		["block_entrance", "R5_entrance_markers_preserved"],
		["asset_over_entrance", "R5_entrance_markers_preserved"],
		["nan_transform", "R2_finite_runtime_transforms"],
		["mirror_transform", "R2_finite_runtime_transforms"],
		["duplicate_placement", "R1_unique_runtime_nodes"],
	]
	for mt in muts:
		var world := await _load_world()
		var applied := _mutate(world, mt[0])
		var res: Dictionary
		match mt[1]:
			"R1_unique_runtime_nodes": res = _check_unique_runtime(mt[1], world, null)
			"R2_finite_runtime_transforms": res = _check_finite_runtime(mt[1], world)
			"R3_procedural_replacement": res = _check_replacement(mt[1], world, business, slots, null)
			"R5_entrance_markers_preserved":
				for i in 2:
					await physics_frame
				res = await _check_entrances(mt[1], world, baseline)
		controls.append({"control": "mutation:" + mt[0], "expect_fail": mt[1], "applied": applied,
			"failed": [mt[1]] if res.status == "FAIL" else [], "caught": applied and res.status == "FAIL",
			"first_detail": res.details[0] if not res.details.is_empty() else ""})
		world.queue_free()
		await process_frame
	# Determinism control: a perturbed signature must be detected.
	var sig := _signature(w)
	var bad := sig.duplicate(true)
	var k: String = bad.keys()[0]
	bad[k].xf[0] = float(bad[k].xf[0]) + 0.01
	var det := _check_determinism("R6_deterministic_placement", sig, bad)
	controls.append({"control": "mutation:perturb_signature", "expect_fail": "R6_deterministic_placement",
		"failed": ["R6_deterministic_placement"] if det.status == "FAIL" else [], "caught": det.status == "FAIL"})
	# Override control: a manual row whose runtime node disagrees must fail; one that agrees must pass.
	var lukes := w.find_child("BusinessAsset_lukes", true, false) as Node3D
	if lukes:
		lukes.set_meta(&"m05_location_id", "lukes")
		var p := lukes.global_position
		var yaw := rad_to_deg(lukes.global_transform.basis.get_euler().y)
		var good := {"locations": [{"location_id": "lukes", "runtime_node": "BusinessAsset_lukes", "placement_source": "manual", "position": [p.x, p.y, p.z], "yaw_deg": yaw}]}
		var off := {"locations": [{"location_id": "lukes", "runtime_node": "BusinessAsset_lukes", "placement_source": "manual", "position": [p.x + 0.25, p.y, p.z], "yaw_deg": yaw + 3.0}]}
		var g := _check_overrides("R4_manual_override_persistence", w, good)
		var o := _check_overrides("R4_manual_override_persistence", w, off)
		controls.append({"control": "override:matching_manual_row", "expect_fail": "none", "failed": [] if g.status == "PASS" else ["R4_manual_override_persistence"], "caught": g.status == "PASS"})
		controls.append({"control": "override:moved_manual_row", "expect_fail": "R4_manual_override_persistence", "failed": ["R4_manual_override_persistence"] if o.status == "FAIL" else [], "caught": o.status == "FAIL"})
		lukes.remove_meta(&"m05_location_id")


func _mutate(w: Node, what: String) -> bool:
	var lukes := w.find_child("BusinessAsset_lukes", true, false) as Node3D
	var interval := w.find_child("storefront_lukes", true, false) as Node3D
	var marker := w.get_node_or_null("Entrances/lukes") as Node3D
	match what:
		"show_procedural_interval":
			if interval: interval.visible = true
			return interval != null and lukes != null
		"hide_interval_and_replacement":
			if lukes: lukes.get_parent().remove_child(lukes); lukes.free()
			return interval != null and not interval.visible
		"move_entrance_marker":
			if marker: marker.global_position += Vector3(0.5, 0, 0)
			return marker != null
		"block_entrance":
			if marker:
				var body := StaticBody3D.new()
				var cs := CollisionShape3D.new()
				var box := BoxShape3D.new()
				box.size = Vector3(1, 2, 1)
				cs.shape = box
				body.add_child(cs)
				body.collision_layer = 1
				w.add_child(body)
				body.global_position = marker.global_position + Vector3(0, 1, 0)
			return marker != null
		"asset_over_entrance":
			# Slide the authored facade so its plane passes through the door marker.
			if lukes and marker:
				lukes.global_position = Vector3(marker.global_position.x, lukes.global_position.y, marker.global_position.z)
			return lukes != null and marker != null
		"nan_transform":
			if lukes: lukes.position = Vector3(NAN, 0, 0)
			return lukes != null
		"mirror_transform":
			if lukes: lukes.scale = Vector3(-1, 1, 1)
			return lukes != null
		"duplicate_placement":
			if lukes:
				# A second copy under a different parent keeps the same node name.
				var d := lukes.duplicate()
				w.add_child(d)
				d.name = "BusinessAsset_lukes"
			return lukes != null
	return false


# ------------------------------------------------------------------ helpers
func _m05_paths(row: Dictionary) -> Array:
	var out: Array = []
	if row.has("asset_path"):
		out.append(str(row.asset_path))
	for a in row.get("assets", []):
		if a is Dictionary and a.has("path"):
			out.append(str(a.path))
	return out


func _visual_probe_bodies(w: Node) -> Array:
	## Test-only trimesh bodies (layer 20, never saved) mirroring the visible
	## meshes of every placed location, so queries can test visual overlap.
	var out: Array = []
	for n in w.find_children("*", "Node3D", true, false):
		var s := String(n.name)
		if not (s.begins_with("BusinessAsset_") or s.begins_with("Location_") or n.has_meta(&"m05_location_id")):
			continue
		for m in n.find_children("*", "MeshInstance3D", true, false):
			var mi := m as MeshInstance3D
			if mi.mesh == null or not mi.is_visible_in_tree():
				continue
			var body := StaticBody3D.new()
			body.collision_layer = VISUAL_PROBE_LAYER
			body.collision_mask = 0
			body.set_meta(&"source", "%s/%s" % [s, mi.name])
			var cs := CollisionShape3D.new()
			cs.shape = mi.mesh.create_trimesh_shape()
			body.add_child(cs)
			w.add_child(body)
			body.global_transform = mi.global_transform
			out.append(body)
	return out


func _global_aabb(n: Node) -> AABB:
	var have := false
	var box := AABB()
	var list: Array = [n]
	list.append_array(n.find_children("*", "VisualInstance3D", true, false))
	for v in list:
		if v is VisualInstance3D and (v as VisualInstance3D).is_visible_in_tree():
			var vi := v as VisualInstance3D
			var a := vi.get_aabb()
			if a.size == Vector3.ZERO:
				continue
			var g := vi.global_transform * a
			box = g if not have else box.merge(g)
			have = true
	return box


func _ids(doc: Variant, key: String, field: String) -> Array:
	return _rows(doc, key).map(func(r): return str(r.get(field, "")))


func _rows(doc: Variant, key: String) -> Array:
	if doc is Dictionary and (doc as Dictionary).get(key) is Array:
		return (doc[key] as Array).filter(func(r): return r is Dictionary)
	return []


func _num(v: Variant) -> bool:
	return typeof(v) == TYPE_FLOAT or typeof(v) == TYPE_INT


func _read_json(path: String) -> Variant:
	if not FileAccess.file_exists(path):
		return null
	var j := JSON.new()
	if j.parse(FileAccess.get_file_as_string(path)) != OK:
		return null
	return j.data


func _result(cid: String, name: String) -> Dictionary:
	return {"id": cid, "name": name, "status": "PASS", "details": [], "measured": {}}


func _fail(r: Dictionary, msg: String) -> void:
	r.status = "FAIL"
	if (r.details as Array).size() < 50:
		r.details.append(msg)


func _add(r: Dictionary) -> void:
	checks.append(r)
	print("[placement] %s %s%s" % [r.id, r.status, ("  " + str(r.details[0])) if not r.details.is_empty() else ""])


func _sig_hash(sig: Dictionary) -> String:
	var keys := sig.keys()
	keys.sort()
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	for k in keys:
		ctx.update((str(k) + JSON.stringify(sig[k])).to_utf8_buffer())
	return ctx.finish().hex_encode()


func _arr(v: Vector3) -> Array:
	return [v.x, v.y, v.z]


func _fatal(msg: String) -> void:
	printerr("[placement] ERROR ", msg)
	_write({"status": "ERROR", "message": msg})
	quit(2)


func _finish(sig: Dictionary) -> void:
	var failed := checks.filter(func(c): return c.status == "FAIL").map(func(c): return c.id)
	var missed := controls.filter(func(c): return not c.caught).map(func(c): return c.control)
	var status := "PASS" if failed.is_empty() and missed.is_empty() else "FAIL"
	_write({
		"tool": "tests/world/m05/placement_validation.gd", "status": status,
		"engine": Engine.get_version_info().string, "world": world_path,
		"m05_manifest": str(args.get("manifest", "")) if args.has("manifest") else null,
		"signature_sha256": _sig_hash(sig),
		"failed_checks": failed, "checks": checks,
		"self_test": {"ran": args.has("self-test"), "controls": controls, "not_caught": missed},
	})
	print("[placement] %s: %d checks, failed %s; self-test controls %d, not caught %s" % [status, checks.size(), str(failed), controls.size(), str(missed)])
	quit(0 if status == "PASS" else 1)


func _write(doc: Dictionary) -> void:
	var out := str(args.get("out", "user://m05_placement.json"))
	DirAccess.make_dir_recursive_absolute(out.get_base_dir())
	var f := FileAccess.open(out, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(doc, "  ") + "\n")
