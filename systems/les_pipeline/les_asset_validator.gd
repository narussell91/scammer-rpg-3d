class_name LesAssetValidator
extends RefCounted
## Compares a loaded asset with its manifest entry. The asset must be in its own
## frame: origin at the frontage midpoint on the ground, +Z out, +Y up, metres.
## Automated checks only. Whether a building looks right is for a person.

const TOLERANCE_M := 0.05
const GROUND_BELOW_M := 0.5
const FILL_TOLERANCE_M := 0.25
const COLLISION_TOLERANCE_M := 0.25
const MAX_TEXTURE_PX := 512
const COLLISION_TRIANGLES := 500
## Provisional budgets by tier. asset.triangle_budget overrides them.
const TRIANGLE_BUDGET := {1: 3000, 2: 8000, 3: 15000}


## Returns measurements. Findings go to `diag`.
static func validate(asset: Node3D, b: Dictionary, path: String, diag: LesDiagnostics) -> Dictionary:
	var id: String = b["building_id"]
	_check_hash(b, path, diag)
	var stats := measure(asset)
	if stats["triangles"] == 0:
		diag.error("LES-MESH-EMPTY", id, path, "no visible mesh", "export at least one mesh object")
		return stats
	_check_materials(stats, b, path, diag)
	_check_triangles(stats, b, path, diag)
	var ring := LesFootprint.to_local(LesGeoFrame.ring(b["footprint_en_m"]), LesGeoFrame.placement_transform(b["placement"]))
	# A gross size or origin fault would also trip every fine check below.
	if _check_bounds(stats, b, ring, path, diag):
		_check_projection(stats, b, ring, path, diag)
		_check_fire_escapes(stats, b, ring, path, diag)
	_check_slots(stats, b, path, diag)
	_check_collision(asset, b, ring, path, diag)
	return stats


static func measure(asset: Node3D) -> Dictionary:
	var stats := {
		"triangles": 0, "surfaces": 0, "mesh_instances": 0, "aabb": AABB(), "has_box": false,
		"materials": {}, "unassigned_surfaces": 0, "textures": {}, "texture_bytes": 0,
		"points": {}, "nodes": {},
	}
	_walk(asset, Transform3D.IDENTITY, "", stats)
	for texture: Texture2D in stats["textures"]:
		var bytes := texture.get_width() * texture.get_height() * 4
		stats["texture_bytes"] += bytes * 4 / 3
	return stats


static func _walk(node: Node, parent: Transform3D, owner_name: String, stats: Dictionary) -> void:
	var xf := parent
	# The root's own transform is the placement, not part of the asset.
	if node is Node3D and owner_name != "":
		xf = parent * (node as Node3D).transform
	var node_name := String(node.name)
	stats["nodes"][node_name] = true
	# Named parts keep their name for the meshes below them.
	var part := node_name
	if owner_name.begins_with("fire_escape_") or owner_name.begins_with("storefront_"):
		part = owner_name
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null and not node_name.ends_with("-colonly"):
		_add_mesh(node, xf, part, stats)
	for child in node.get_children():
		_walk(child, xf, part, stats)


static func _add_mesh(mi: MeshInstance3D, xf: Transform3D, part: String, stats: Dictionary) -> void:
	stats["mesh_instances"] += 1
	if not stats["points"].has(part):
		stats["points"][part] = {}
	for s in mi.mesh.get_surface_count():
		var arrays := mi.mesh.surface_get_arrays(s)
		var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var index: Variant = arrays[Mesh.ARRAY_INDEX]
		stats["surfaces"] += 1
		stats["triangles"] += (index.size() if index != null and not index.is_empty() else verts.size()) / 3
		for v in verts:
			var p := (xf * v).snapped(Vector3.ONE * 0.001)
			if not stats["has_box"]:
				stats["aabb"] = AABB(p, Vector3.ZERO)
				stats["has_box"] = true
			stats["aabb"] = (stats["aabb"] as AABB).expand(p)
			stats["points"][part][p] = true
		var mat := mi.get_active_material(s)
		if mat == null:
			stats["unassigned_surfaces"] += 1
			continue
		var tex: Texture2D = (mat as BaseMaterial3D).albedo_texture if mat is BaseMaterial3D else null
		stats["materials"][mat.resource_name] = tex != null
		if tex != null:
			stats["textures"][tex] = mat.resource_name


static func _check_hash(b: Dictionary, path: String, diag: LesDiagnostics) -> void:
	# Exported builds do not carry the source GLB, so there is nothing to hash.
	if b["asset"].has("sha256") and FileAccess.file_exists(path) and FileAccess.get_sha256(path) != b["asset"]["sha256"]:
		diag.error("LES-ASSET-HASH", b["building_id"], path, "file does not match asset.sha256", "the GLB and manifest are from different exports; deliver them together")


static func _check_materials(stats: Dictionary, b: Dictionary, path: String, diag: LesDiagnostics) -> void:
	var id: String = b["building_id"]
	if stats["unassigned_surfaces"] > 0:
		diag.error("LES-MATERIAL-UNASSIGNED", id, path, "%d mesh surfaces have no material" % stats["unassigned_surfaces"], "assign a material to every face in Blender")
	var declared := {}
	for m in b["asset"]["materials"]:
		declared[m["name"]] = true
		if not stats["materials"].has(m["name"]):
			diag.error("LES-MATERIAL-MISSING", id, path, "material '%s' is not in the asset" % m["name"], "found: %s" % ", ".join(stats["materials"].keys()))
		elif m["textured"] and not stats["materials"][m["name"]]:
			diag.error("LES-TEXTURE-MISSING", id, path, "material '%s' should have a texture but none was exported" % m["name"], "pack images in the .blend and export them in the GLB")
	for material_name: String in stats["materials"]:
		if not declared.has(material_name):
			diag.warn("LES-MATERIAL-UNDECLARED", id, path, "material '%s' is not in the manifest" % material_name, "add it to asset.materials")
	for tex: Texture2D in stats["textures"]:
		if maxi(tex.get_width(), tex.get_height()) > MAX_TEXTURE_PX:
			diag.warn("LES-TEXTURE-SIZE", id, path, "'%s' uses a %dx%d texture" % [stats["textures"][tex], tex.get_width(), tex.get_height()], "project target is 128-512 px")


static func _check_triangles(stats: Dictionary, b: Dictionary, path: String, diag: LesDiagnostics) -> void:
	var id: String = b["building_id"]
	var budget := int(b["asset"].get("triangle_budget", TRIANGLE_BUDGET[int(b["tier"])]))
	if stats["triangles"] > budget:
		diag.warn("LES-TRIANGLES", id, path, "%d triangles, budget %d" % [stats["triangles"], budget], "simplify, or set asset.triangle_budget with a reason")
	if stats["triangles"] != int(b["asset"]["triangle_count"]):
		diag.warn("LES-TRIANGLE-COUNT", id, path, "manifest says %d triangles, asset has %d" % [b["asset"]["triangle_count"], stats["triangles"]], "regenerate the manifest with the export")


static func _check_bounds(stats: Dictionary, b: Dictionary, ring: PackedVector2Array, path: String, diag: LesDiagnostics) -> bool:
	var id: String = b["building_id"]
	var box: AABB = stats["aabb"]
	var plan := LesFootprint.bounds(ring)
	var roof: float = b["dimensions"]["roof_height_m"]
	var want := Vector3(plan.size.x, roof, plan.size.y)
	var text := "asset is %.2f x %.2f x %.2f m (w,h,d), manifest expects about %.2f x %.2f x %.2f" % [box.size.x, box.size.y, box.size.z, want.x, want.y, want.z]
	var ratio := box.size / want
	for guess in [[3.2808, "feet"], [0.3048, "metres treated as feet"], [100.0, "centimetres"], [0.01, "a 0.01 scale"], [39.37, "inches"]]:
		if absf(ratio.x / guess[0] - 1.0) < 0.12 and absf(ratio.y / guess[0] - 1.0) < 0.12:
			diag.error("LES-SCALE", id, path, text, "looks like %s; export in metres with transforms applied" % guess[1])
			return false
	if absf(box.size.z / want.y - 1.0) < 0.1 and absf(box.size.y / want.z - 1.0) < 0.1 and absf(want.y / want.z - 1.0) > 0.2:
		diag.error("LES-ORIENTATION", id, path, text, "height and depth are swapped; enable +Y Up in the glTF export")
		return false
	var expected_mid := plan.get_center()
	var mid := box.get_center()
	if absf(box.position.y + box.size.y * 0.5) < 0.1 * roof:
		diag.error("LES-ORIGIN", id, path, "lowest point is y %.2f" % box.position.y, "origin is at mid-height; put it at the frontage midpoint on the ground")
		return false
	if box.position.y > TOLERANCE_M or box.position.y < -GROUND_BELOW_M:
		diag.error("LES-ORIGIN", id, path, "lowest point is y %.2f, expected 0" % box.position.y, "origin must be at ground level")
		return false
	if absf(mid.z + expected_mid.y) < 2.0 and absf(expected_mid.y) > 2.0:
		diag.error("LES-ORIENTATION", id, path, "the building body lies in front of its frontage", "it is turned 180 degrees; the front must face local +Z (Blender -Y)")
		return false
	if absf(mid.x - expected_mid.x) > 1.5 or absf(mid.z - expected_mid.y) > 2.5:
		diag.error("LES-ORIGIN", id, path, "asset centre is (%.2f, %.2f) in plan, footprint centre is (%.2f, %.2f)" % [mid.x, mid.z, expected_mid.x, expected_mid.y], "origin must be the frontage midpoint at ground, front along +Z")
		return false
	var ok := true
	var gaps := {
		"left": box.position.x - plan.position.x,
		"right": plan.end.x - box.end.x,
		"back": box.position.z - plan.position.y,
		"front": plan.end.y - box.end.z,
	}
	for side: String in gaps:
		if gaps[side] > FILL_TOLERANCE_M:
			diag.error("LES-UNDERFILL", id, path, "stops %.2f m short of the footprint on the %s" % [gaps[side], side], "build to the surveyed footprint")
			ok = false
	var top := box.end.y
	var limit: float = roof + b["dimensions"]["rooftop_allowance_m"]
	if top < roof - FILL_TOLERANCE_M or top > limit + TOLERANCE_M:
		diag.error("LES-HEIGHT", id, path, "top is %.2f m, allowed %.2f to %.2f" % [top, roof, limit], "match roof_height_m, or raise rooftop_allowance_m for a real bulkhead or tank")
		ok = false
	return ok


## Nothing may stick out past an edge further than that edge allows.
static func _check_projection(stats: Dictionary, b: Dictionary, ring: PackedVector2Array, path: String, diag: LesDiagnostics) -> void:
	var allowed := {}
	for e in b["edges"]:
		allowed[int(e["index"])] = float(e["max_projection_m"])
	var worst := {}
	var seen := {}
	for part: String in stats["points"]:
		for p: Vector3 in stats["points"][part]:
			var q := Vector2(p.x, p.z)
			if seen.has(q):
				continue
			seen[q] = true
			if Geometry2D.is_point_in_polygon(q, ring):
				continue
			var hit := nearest_edge(q, ring)
			var limit := 0.0
			for i: int in hit["edges"]:
				limit = maxf(limit, allowed.get(i, 0.0))
			var over: float = hit["distance"] - limit
			var i: int = hit["edges"][0]
			if over > TOLERANCE_M and over > worst.get(i, {"over": 0.0})["over"]:
				worst[i] = {"over": over, "distance": hit["distance"], "limit": limit, "part": part}
	for i: int in worst:
		var w: Dictionary = worst[i]
		diag.error("LES-PROJECTION", b["building_id"], path, "'%s' extends %.2f m past edge %d (%s), limit %.2f m" % [w["part"], w["distance"], i, LesManifest.edge_condition(b, i), w["limit"]], "it would cut into the neighbour or street; move it or correct max_projection_m")


## Edges tied for nearest are all returned: a point off a corner belongs to both.
static func nearest_edge(q: Vector2, ring: PackedVector2Array) -> Dictionary:
	var best := INF
	var edges: Array[int] = []
	for i in ring.size():
		var d := q.distance_to(Geometry2D.get_closest_point_to_segment(q, ring[i], ring[(i + 1) % ring.size()]))
		if d < best - 0.002:
			best = d
			edges = [i]
		elif d < best + 0.002:
			edges.append(i)
	return {"distance": best, "edges": edges}


static func _check_fire_escapes(stats: Dictionary, b: Dictionary, ring: PackedVector2Array, path: String, diag: LesDiagnostics) -> void:
	var id: String = b["building_id"]
	var declared := {}
	for fe in b["fire_escapes"]:
		declared[fe["node"]] = int(fe["edge_index"])
		if not stats["points"].has(fe["node"]):
			diag.error("LES-FE-MISSING", id, path, "'%s' is in the manifest but not in the asset" % fe["node"], "keep each fire escape as its own named object")
	for part: String in stats["points"]:
		if not part.begins_with("fire_escape_"):
			continue
		if not declared.has(part):
			diag.error("LES-FE-UNDECLARED", id, path, "asset has '%s' but the manifest does not reference it" % part, "remove it, or add it with the reference that shows it")
			continue
		var centre := Vector2.ZERO
		var points: Dictionary = stats["points"][part]
		for p: Vector3 in points:
			centre += Vector2(p.x, p.z)
		var edges: Array = nearest_edge(centre / points.size(), ring)["edges"]
		if not edges.has(declared[part]):
			diag.error("LES-FE-EDGE", id, path, "'%s' is on edge %d, the manifest puts it on edge %d" % [part, edges[0], declared[part]], "place it where the reference shows it")


static func _check_slots(stats: Dictionary, b: Dictionary, path: String, diag: LesDiagnostics) -> void:
	for slot in b["storefront_slots"]:
		if not stats["nodes"].has("storefront_" + slot["slot_id"]):
			diag.error("LES-SLOT-NODE", b["building_id"], path, "no node named storefront_%s" % slot["slot_id"], "keep each shopfront as its own object so an authored one can replace it")


static func _check_collision(asset: Node3D, b: Dictionary, ring: PackedVector2Array, path: String, diag: LesDiagnostics) -> void:
	var faces := collision_faces(asset, b, ring)
	var id: String = b["building_id"]
	if faces.is_empty():
		diag.error("LES-COLLISION-MISSING", id, path, "collision mode asset_mesh, but no -colonly node", "name the collision object <name>-colonly, or use footprint_extrusion")
		return
	if faces.size() / 3 > COLLISION_TRIANGLES:
		diag.warn("LES-COLLISION-COMPLEX", id, path, "%d collision triangles" % (faces.size() / 3), "use a simple hull")
	var box := AABB(faces[0], Vector3.ZERO)
	for p in faces:
		box = box.expand(p)
	var plan := LesFootprint.bounds(ring)
	var off := maxf(maxf(absf(box.position.x - plan.position.x), absf(box.end.x - plan.end.x)),
		maxf(absf(box.position.z - plan.position.y), absf(box.end.z - plan.end.y)))
	off = maxf(off, maxf(absf(box.position.y), absf(box.end.y - float(b["dimensions"]["roof_height_m"]))))
	if off > COLLISION_TOLERANCE_M:
		diag.error("LES-COLLISION-ALIGN", id, path, "collision bounds are up to %.2f m off the footprint or roof" % off, "rebuild it from the footprint")


## Collision triangles in the asset frame, for either mode.
static func collision_faces(asset: Node3D, b: Dictionary, ring: PackedVector2Array) -> PackedVector3Array:
	if b["collision"]["mode"] == "footprint_extrusion":
		return LesFootprint.extrusion_faces(ring, float(b["dimensions"]["roof_height_m"]))
	var out := PackedVector3Array()
	_collect_collision(asset, Transform3D.IDENTITY, true, out)
	return out


## Imported GLBs turn -colonly meshes into StaticBody3D. GLTFDocument leaves the mesh.
static func _collect_collision(node: Node, parent: Transform3D, is_root: bool, out: PackedVector3Array) -> void:
	var xf := parent
	if node is Node3D and not is_root:
		xf = parent * (node as Node3D).transform
	var faces := PackedVector3Array()
	if node is CollisionShape3D and (node as CollisionShape3D).shape is ConcavePolygonShape3D:
		faces = ((node as CollisionShape3D).shape as ConcavePolygonShape3D).get_faces()
	elif node is MeshInstance3D and String(node.name).ends_with("-colonly"):
		faces = (node as MeshInstance3D).mesh.get_faces()
	for p in faces:
		out.append(xf * p)
	for child in node.get_children():
		_collect_collision(child, xf, false, out)
