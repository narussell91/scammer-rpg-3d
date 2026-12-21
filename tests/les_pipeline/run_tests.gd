extends SceneTree
## godot --headless --path . --fixed-fps 60 -s res://tests/les_pipeline/run_tests.gd [-- --report=/abs/out.json]
## Many cases feed bad input on purpose, so ERROR lines in the log are expected.
## The result is the final line and the exit code.

const FIX := "res://tests/les_pipeline/fixtures/"
const BLOCK := FIX + "synthetic_block_01.json"
const OVERRIDES := FIX + "authored_overrides.json"
const TMP := "user://les_pipeline_tests/"

var results: Array[Dictionary] = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	DirAccess.make_dir_recursive_absolute(TMP)
	_test_geo()
	_test_real_survey()
	_test_invalid_manifests()
	_test_asset_files()
	_test_asset_faults()
	await _test_block()
	await _test_replacement()
	await _test_overrides()
	var failed := results.filter(func(r: Dictionary) -> bool: return not r["ok"]).size()
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--report="):
			FileAccess.open(a.trim_prefix("--report="), FileAccess.WRITE).store_string(JSON.stringify({"godot": Engine.get_version_info()["string"], "failed": failed, "results": results}, "  ") + "\n")
	print("[les-tests] done: %d checks, %d FAIL" % [results.size(), failed])
	quit(1 if failed else 0)


func check(ok: bool, label: String, detail: Variant = "") -> void:
	results.append({"ok": ok, "check": label, "detail": str(detail)})
	print("[les-tests] %s %s %s" % ["PASS" if ok else "FAIL", label, detail])


func read(path: String) -> Variant:
	return JSON.parse_string(FileAccess.get_file_as_string(path))


# --- geography -------------------------------------------------------------

func _test_geo() -> void:
	var frame := LesGeoFrame.load_project_frame()
	var worst := 0.0
	var worst_back := 0.0
	for v in read(FIX + "geo_vectors.json")["vectors"]:
		var p := frame.project(v["lonlat"][0], v["lonlat"][1])
		worst = maxf(worst, maxf(absf(p[0] - v["en"][0]), absf(p[1] - v["en"][1])))
		var ll := frame.unproject(p[0], p[1])
		var q := frame.project(ll[0], ll[1])
		worst_back = maxf(worst_back, maxf(absf(p[0] - q[0]), absf(p[1] - q[1])))
	check(worst < 0.001, "EPSG:32118 matches pyproj within 1 mm", "%.6f m" % worst)
	check(worst_back < 0.001, "projection round trip within 1 mm", "%.6f m" % worst_back)
	check(LesGeoFrame.en_to_scene(Vector2(3, 5)) == Vector3(3, 0, -5), "north is -Z, east is +X")
	var ok := true
	for bearing in [0.0, 90.0, 180.0, 270.0, 111.3]:
		var out := Basis(Vector3.UP, LesGeoFrame.bearing_to_yaw(bearing)) * Vector3.BACK
		ok = ok and absf(wrapf(LesGeoFrame.bearing_of(LesGeoFrame.scene_to_en(out)) - bearing, -180, 180)) < 0.01
		ok = ok and absf(wrapf(LesGeoFrame.yaw_to_bearing(LesGeoFrame.bearing_to_yaw(bearing)) - bearing, -180, 180)) < 0.001
	check(ok, "bearing to yaw sends +Z the right way")


## Agreement with the surveyed world this repository already ships.
func _test_real_survey() -> void:
	var frame := LesGeoFrame.load_project_frame()
	var worst := 0.0
	for loc in read("res://world/geography/LOCATION_REGISTER.json")["locations"]:
		var p := LesGeoFrame.en_to_scene(frame.lonlat_to_en(loc["longitude"], loc["latitude"]))
		worst = maxf(worst, p.distance_to(Vector3(loc["local_position"][0], 0, loc["local_position"][2])))
	check(worst < 0.1, "existing business coordinates land on their existing scene positions", "%.3f m" % worst)

	var rings: Array[PackedVector2Array] = []
	var ids: Array[String] = []
	var bad := 0
	for f in read("res://world/geography/normalized/buildings.geojson")["features"]:
		var points: Array = f["geometry"]["coordinates"][0]
		points.pop_back()
		var ring := LesGeoFrame.ring(points)
		if LesFootprint.signed_area(ring) < 0.0:
			ring.reverse()
		if not LesFootprint.is_simple(ring):
			bad += 1
		rings.append(ring)
		ids.append(f["properties"]["building_id"])
	check(bad == 0, "surveyed footprints are accepted as rings", "%d rings, %d refused" % [rings.size(), bad])
	var clashes := 0
	var area := 0.0
	for i in rings.size():
		for j in i:
			var deep := LesFootprint.deep_overlap(rings[i], rings[j], LesManifest.OVERLAP_SLACK_M)
			area += LesFootprint.area_of(Geometry2D.intersect_polygons(rings[i], rings[j]))
			if deep > LesManifest.OVERLAP_AREA_M2:
				clashes += 1
				print("  overlap ", ids[i], " ", ids[j], " ", deep)
	check(clashes == 0, "survey drafting overlap is not reported as an error", "%.2f m2 of raw overlap tolerated" % area)


# --- manifests -------------------------------------------------------------

static func edited(case: Dictionary, doc: Dictionary) -> Dictionary:
	var parts := String(case["at"]).trim_prefix("/").split("/")
	var node: Variant = doc
	for i in parts.size() - 1:
		node = node[int(parts[i])] if node is Array else node[parts[i]]
	var last: Variant = int(parts[-1]) if node is Array else parts[-1]
	if case.get("remove", false):
		node.erase(last)
	else:
		node[last] = case["set"]
	return doc


func _test_invalid_manifests() -> void:
	var clean := LesManifest.load_file(BLOCK)
	check(clean.usable and clean.diagnostics.entries.is_empty(), "synthetic manifest is clean", clean.diagnostics.codes())
	check(LesManifest.load_file(FIX + "slot_02_replacement.json").diagnostics.entries.is_empty(), "replacement manifest is clean")
	for case in read(FIX + "invalid_cases.json")["cases"]:
		var m := LesManifest.from_data(edited(case, read(BLOCK)), FIX)
		var hinted := m.diagnostics.entries.all(func(e: Dictionary) -> bool: return e["hint"] != "")
		check(m.diagnostics.has_code(case["code"]) and hinted, "rejects %s" % case["name"], m.diagnostics.codes())
	var doc: Dictionary = read(BLOCK)
	for key in ["placement", "footprint_en_m", "geo", "storefront_slots", "dimensions", "edges", "frontage_edges", "fire_escapes", "fire_escape_status"]:
		doc["buildings"][1][key] = doc["buildings"][0][key]
	check(LesManifest.from_data(doc, FIX).diagnostics.has_code("LES-OVERLAP"), "rejects two buildings on one lot")
	check(LesManifest.load_file(FIX + "nope.json").diagnostics.has_code("LES-MANIFEST-MISSING"), "reports a missing manifest")
	FileAccess.open(TMP + "bad.json", FileAccess.WRITE).store_string("{\"schema\": ")
	check(LesManifest.load_file(TMP + "bad.json").diagnostics.has_code("LES-MANIFEST-JSON"), "reports broken JSON")
	var strict := LesSchema.new({"type": "object", "oneOf": []})
	check(not strict.validate({}).is_empty(), "schema reader refuses keywords it does not implement")


# --- asset files -----------------------------------------------------------

func _open_code(path: String) -> PackedStringArray:
	var diag := LesDiagnostics.new()
	var node := LesAssetSource.open(path, "syn:x", diag)
	if node != null:
		node.free()
	return diag.codes()


func _test_asset_files() -> void:
	var good := FileAccess.get_file_as_bytes(FIX + "models/syn_slot_01.glb")
	FileAccess.open(TMP + "truncated.glb", FileAccess.WRITE).store_buffer(good.slice(0, good.size() / 2))
	FileAccess.open(TMP + "text.glb", FileAccess.WRITE).store_string("this is not a model, it is a sentence")
	FileAccess.open(TMP + "empty.glb", FileAccess.WRITE).store_string("")
	FileAccess.open(TMP + "good.glb", FileAccess.WRITE).store_buffer(good)
	for bad in ["truncated", "text", "empty"]:
		check(_open_code(TMP + bad + ".glb").has("LES-ASSET-CORRUPT"), "detects %s GLB" % bad)
	check(_open_code(FIX + "models/none.glb").has("LES-ASSET-MISSING"), "detects missing GLB")
	check(_open_code(TMP + "good.glb").is_empty(), "opens a GLB from outside the project")


## Loads slot 1 (or `id`), breaks it with `fault`, returns the codes found.
func _fault(fault: Callable, id := "syn:slot_01", outside := false) -> PackedStringArray:
	var spec := LesManifest.load_file(BLOCK).building(id)
	var path: String = FIX + spec["asset"]["model"]
	if outside:
		DirAccess.copy_absolute(path, TMP + "probe.glb")
		path = TMP + "probe.glb"
	var diag := LesDiagnostics.new()
	var asset := LesAssetSource.open(path, id, diag)
	fault.call(asset, spec)
	LesAssetValidator.validate(asset, spec, path, diag)
	asset.free()
	return diag.codes()


static func _each_mesh(asset: Node, xf: Transform3D) -> void:
	for child in asset.get_children():
		(child as Node3D).transform = xf * (child as Node3D).transform


func _expect_fault(label: String, code: String, fault: Callable, id := "syn:slot_01") -> void:
	var codes := _fault(fault, id)
	check(codes.has(code), "detects %s" % label, codes)


func _test_asset_faults() -> void:
	var nothing := func(_a: Node, _s: Dictionary) -> void: pass
	for id in ["syn:slot_01", "syn:slot_02", "syn:slot_03", "syn:slot_04", "syn:slot_05"]:
		check(_fault(nothing, id).is_empty(), "clean asset %s passes" % id, _fault(nothing, id))
	check(_fault(nothing, "syn:slot_05", true).is_empty(), "same asset passes when read from outside the project", _fault(nothing, "syn:slot_05", true))
	var move := func(xf: Transform3D) -> Callable:
		return func(a: Node, _s: Dictionary) -> void: _each_mesh(a, xf)
	_expect_fault("an export in feet", "LES-SCALE", move.call(Transform3D(Basis.from_scale(Vector3.ONE * 3.2808), Vector3.ZERO)))
	_expect_fault("a Z-up export", "LES-ORIENTATION", move.call(Transform3D(Basis(Vector3.RIGHT, PI / 2), Vector3.ZERO)), "syn:slot_04")
	_expect_fault("a building turned round", "LES-ORIENTATION", move.call(Transform3D(Basis(Vector3.UP, PI), Vector3.ZERO)))
	_expect_fault("an origin at mid-height", "LES-ORIGIN", move.call(Transform3D(Basis.IDENTITY, Vector3(0, -9.75, 0))))
	_expect_fault("an origin at the footprint centre", "LES-ORIGIN", move.call(Transform3D(Basis.IDENTITY, Vector3(0, 0, 9))))
	_expect_fault("a floating building", "LES-ORIGIN", move.call(Transform3D(Basis.IDENTITY, Vector3(0, 0.6, 0))))
	_expect_fault("a building pushed into its neighbour", "LES-PROJECTION", move.call(Transform3D(Basis.IDENTITY, Vector3(0.2, 0, 0))), "syn:slot_02")
	_expect_fault("a building too narrow for its lot", "LES-UNDERFILL", move.call(Transform3D(Basis.from_scale(Vector3(0.85, 1, 1)), Vector3.ZERO)))
	_expect_fault("a missing storey", "LES-HEIGHT", move.call(Transform3D(Basis.from_scale(Vector3(1, 0.84, 1)), Vector3.ZERO)))
	_expect_fault("a fire escape on the wrong side", "LES-FE-EDGE", func(a: Node, s: Dictionary) -> void:
		for e in s["edges"]:
			e["max_projection_m"] = 3.0
		var fe := a.find_child("fire_escape_a") as Node3D
		fe.transform = Transform3D(Basis(Vector3.UP, -PI / 2), Vector3(-4.5, 0, -9)))
	_expect_fault("an unreferenced fire escape", "LES-FE-UNDECLARED", func(_a: Node, s: Dictionary) -> void: s["fire_escapes"] = [])
	_expect_fault("a fire escape that was not exported", "LES-FE-MISSING", func(a: Node, _s: Dictionary) -> void: a.find_child("fire_escape_a").free())
	_expect_fault("a merged storefront", "LES-SLOT-NODE", func(a: Node, _s: Dictionary) -> void: a.find_child("storefront_slot_01").name = "shop")
	_expect_fault("a missing material", "LES-MATERIAL-MISSING", func(_a: Node, s: Dictionary) -> void: s["asset"]["materials"][0]["name"] = "les_marble")
	_expect_fault("a missing texture", "LES-TEXTURE-MISSING", func(_a: Node, s: Dictionary) -> void:
		for m in s["asset"]["materials"]:
			m["textured"] = true)
	_expect_fault("a mismatched file hash", "LES-ASSET-HASH", func(_a: Node, s: Dictionary) -> void: s["asset"]["sha256"] = "0".repeat(64))
	_expect_fault("missing collision", "LES-COLLISION-MISSING", func(_a: Node, s: Dictionary) -> void: s["collision"]["mode"] = "asset_mesh")
	_expect_fault("misplaced collision", "LES-COLLISION-ALIGN", func(a: Node, _s: Dictionary) -> void: (a.find_child("hull") as Node3D).position.x = 2.0, "syn:slot_05")
	_expect_fault("a triangle budget overrun", "LES-TRIANGLES", func(_a: Node, s: Dictionary) -> void: s["asset"]["triangle_budget"] = 100)


# --- block -----------------------------------------------------------------

func _loader(overrides := "") -> LesBlockLoader:
	var l := LesBlockLoader.new()
	l.load_on_ready = false
	l.manifest_path = BLOCK
	l.overrides_path = overrides
	root.add_child(l)
	return l


func _snapshot(l: LesBlockLoader) -> Dictionary:
	var out := {}
	for id: String in l.report:
		var n := l.building_node(id)
		out[id] = [l.report[id]["status"], n.transform, LesAssetValidator.measure(n)["triangles"]]
	return out


func _test_block() -> void:
	var l := _loader()
	check(l.load_block(), "synthetic block loads with no errors", l.diagnostics.codes())
	check(l.report.size() == 5 and l.report.values().all(func(r: Dictionary) -> bool: return r["status"] == "generated"), "five generated buildings are placed")
	var first := _snapshot(l)
	l.load_block()
	check(_snapshot(l) == first, "a second load gives identical placement")
	await physics_frame
	await physics_frame
	var space := l.get_world_3d().direct_space_state
	for spec: Dictionary in l.manifest.buildings():
		var xf := LesGeoFrame.placement_transform(spec["placement"])
		var ring := LesGeoFrame.ring(spec["footprint_en_m"])
		var out3 := LesGeoFrame.en_to_scene(LesFootprint.outward(ring, 0))
		check(xf.basis.z.distance_to(out3) < 0.001, "%s front faces its street" % spec["building_id"])
		# Walk into the front, and drop onto the roof.
		var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(xf * Vector3(0, 1, 6), xf * Vector3(0, 1, -3), 1))
		var roof := space.intersect_ray(PhysicsRayQueryParameters3D.create(xf * Vector3(0, 60, -2), xf * Vector3(0, 1, -2), 1))
		var ok := not hit.is_empty() and not roof.is_empty()
		if ok:
			ok = absf((xf.affine_inverse() * (hit["position"] as Vector3)).z) < 0.02 and (hit["normal"] as Vector3).dot(xf.basis.z) > 0.99
			ok = ok and absf(roof["position"].y - spec["dimensions"]["roof_height_m"]) < 0.02
		check(ok, "%s collides at its surveyed face and roof" % spec["building_id"])
	var bodies := l.find_children("*", "StaticBody3D", true, false)
	check(bodies.size() == 5 and bodies.all(func(b: StaticBody3D) -> bool: return b.collision_layer == 1 and b.collision_mask == 0), "one body per building on the world layer", bodies.size())
	l.free()

	# A missing asset is reported and marked, never replaced by another mesh.
	var doc: Dictionary = read(BLOCK)
	for b in doc["buildings"]:
		b["asset"]["model"] = FIX + b["asset"]["model"]
	doc["buildings"][2]["asset"]["model"] = "models/not_delivered.glb"
	FileAccess.open(TMP + "gap.json", FileAccess.WRITE).store_string(JSON.stringify(doc))
	l = _loader()
	l.manifest_path = TMP + "gap.json"
	var loaded := l.load_block()
	var gap := l.building_node("syn:slot_03")
	check(not loaded and l.report["syn:slot_03"]["status"] == "missing" and l.diagnostics.has_code("LES-ASSET-MISSING"), "missing asset fails loudly")
	check(gap.has_node("MissingMarker") and not gap.has_node("Asset") and not gap.has_node("Collision"), "missing asset leaves an outline, not a stand-in building")
	check(l.report["syn:slot_02"]["status"] == "generated", "its neighbours still load")
	l.free()


func _ids(l: LesBlockLoader, skip: String) -> Array:
	return l.report.keys().filter(func(id: String) -> bool: return id != skip).map(func(id: String) -> int: return l.building_node(id).get_instance_id())


func _test_replacement() -> void:
	var l := _loader()
	l.load_block()
	var spec: Dictionary = read(FIX + "slot_02_replacement.json")["buildings"][0]
	var others := _ids(l, "syn:slot_02")
	var before := l.building_node("syn:slot_02")
	var place := before.transform
	var tris: int = l.report["syn:slot_02"]["stats"]["triangles"]
	var diag := l.replace_building(spec)
	check(not diag.has_errors() and l.report["syn:slot_02"]["stats"]["triangles"] != tris, "one building is replaced", "%d -> %d triangles" % [tris, l.report["syn:slot_02"]["stats"]["triangles"]])
	check(l.building_node("syn:slot_02").transform == place, "the replacement stands on the same spot")
	check(_ids(l, "syn:slot_02") == others, "the other four nodes were not rebuilt")

	var now := l.building_node("syn:slot_02").get_instance_id()
	var broken := spec.duplicate(true)
	broken["asset"]["model"] = "models/not_delivered.glb"
	check(l.replace_building(broken).has_code("LES-ASSET-MISSING") and l.building_node("syn:slot_02").get_instance_id() == now, "a failed replacement keeps the current building")
	var stranger := spec.duplicate(true)
	stranger["building_id"] = "syn:slot_99"
	check(l.replace_building(stranger).has_errors(), "an unknown id cannot be placed over an existing lot")
	check(l.replace_building("nonsense").has_code("LES-SCHEMA"), "a malformed replacement is refused")
	l.free()
	await process_frame


func _test_overrides() -> void:
	var l := _loader(OVERRIDES)
	check(l.load_block(), "block loads with authored overrides", l.diagnostics.codes())
	var hero := l.building_node("syn:slot_04")
	check(l.report["syn:slot_04"]["status"] == "authored" and hero.find_child("Awning", true, false) != null and hero.find_child("storefront_slot_04", true, false) == null, "authored hero wins over the generated asset")
	check(hero.has_node("Collision"), "hero keeps the surveyed footprint collision")
	var five := l.building_node("syn:slot_05")
	var shop := five.get_node_or_null("Storefront_dudleys") as Node3D
	var slot: Dictionary = l.spec_of("syn:slot_05")["storefront_slots"][0]
	check(shop != null and shop.global_position.distance_to(LesGeoFrame.en_to_scene(LesGeoFrame.vec2(slot["anchor_en_m"]))) < 0.001 and not (five.find_child("storefront_dudleys", true, false) as Node3D).visible, "existing hero storefront replaces only the generic shopfront")
	var others := l.report.keys().filter(func(id: String) -> bool: return id not in ["syn:slot_04", "syn:slot_05"]).map(func(id: String) -> int: return l.building_node(id).get_instance_id())
	l.set_overrides_enabled(false)
	check(l.report["syn:slot_04"]["status"] == "generated", "turning overrides off shows the generated building")
	l.set_overrides_enabled(true)
	check(l.report["syn:slot_04"]["status"] == "authored" and others == ["syn:slot_01", "syn:slot_02", "syn:slot_03"].map(func(id: String) -> int: return l.building_node(id).get_instance_id()), "toggling overrides leaves other buildings alone")
	# Regenerated output must not displace the hero.
	var diag := l.replace_building(l.spec_of("syn:slot_04").duplicate(true))
	check(not diag.has_errors() and l.report["syn:slot_04"]["status"] == "authored", "a new generated delivery does not displace the hero")
	l.free()

	var doc: Dictionary = read(OVERRIDES)
	doc["overrides"][0]["scene"] = "authored/lost.tscn"
	FileAccess.open(TMP + "overrides.json", FileAccess.WRITE).store_string(JSON.stringify(doc))
	l = _loader(TMP + "overrides.json")
	var ok := l.load_block()
	check(not ok and l.report["syn:slot_04"]["status"] == "generated_override_failed" and l.diagnostics.has_code("LES-ASSET-MISSING"), "a broken hero is an error, and says the generated asset is standing in")
	l.free()
	await process_frame
