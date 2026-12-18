extends Node3D

## Selective Broome/Orchard dressing. Reads the placement register.
## Ground and road mounts snap to collision. Wall and roof mounts keep
## the authored height. Decorative meshes share one yaw with their boxes:
## Basis(Vector3.UP, yaw) sends asset +Z to (sin yaw, 0, cos yaw), the
## same helper the facade props use.

const PLACEMENT_PATH := "res://world/buildings/generated/m03/URBAN_PLACEMENT.json"
const CELL_M := 36.0
const AuthoredOverrides := preload("res://world/lower_east_side/authored_overrides.gd")

var _retained: Array = []
var suppressed_urban_count := 0


func _ready() -> void:
	if not FileAccess.file_exists(PLACEMENT_PATH):
		push_warning("[M03] urban placement missing at %s" % PLACEMENT_PATH)
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(PLACEMENT_PATH))
	if typeof(parsed) != TYPE_DICTIONARY:
		push_error("[M03] urban placement is not an object")
		return
	var doc: Dictionary = parsed
	var skip: Dictionary = AuthoredOverrides.from_world(get_parent()).get("props", {})
	_place_instances(doc.get("instances", []), skip)
	_place_decals(doc.get("decals", []))
	_place_markers(doc.get("npc_spawns", []), doc.get("objective_spawn", {}))


func _place_instances(items: Array, skip: Dictionary) -> void:
	var groups := {}
	for item in items:
		if typeof(item) != TYPE_DICTIONARY:
			continue
		var row: Dictionary = (item as Dictionary).duplicate(true)
		var seed_key := "urban_seed:%d" % int(row.get("seed", -1))
		var instance_key := String(row.get("instance_id", ""))
		if skip.has(seed_key) or (instance_key != "" and skip.has(instance_key)):
			suppressed_urban_count += 1
			continue
		var p: Array = row["position_xyz"]
		var x := float(p[0])
		var y := float(p[1])
		var z := float(p[2])
		var mount := String(row.get("mount", "ground"))
		if mount == "ground" or mount == "road":
			var lift := 0.02 if mount == "road" else 0.008
			y = _snap_y(x, y, z) + lift
			row["position_xyz"] = [x, y, z]
		var cx := int(floor(x / CELL_M))
		var cz := int(floor(z / CELL_M))
		var key := "%s|%d|%d" % [String(row.get("path", "")), cx, cz]
		if not groups.has(key):
			groups[key] = []
		(groups[key] as Array).append(row)
	for key in groups:
		_add_group(groups[key])


func _add_group(items: Array) -> void:
	var path := String(items[0].get("path", ""))
	var packed := load(path) as PackedScene
	if packed == null:
		push_error("[M03] missing urban asset %s" % path)
		return
	_retained.append(packed)
	var sample := packed.instantiate()
	var scratch := Node3D.new()
	scratch.visible = false
	add_child(scratch)
	scratch.add_child(sample)
	var meshes: Array[Dictionary] = []
	_collect(sample, meshes, sample)
	scratch.free()
	if meshes.is_empty():
		push_error("[M03] %s has no mesh" % path)
		return
	var holder := Node3D.new()
	holder.name = String(items[0].get("asset_id", "urban"))
	add_child(holder)
	for entry in meshes:
		var multi := MultiMesh.new()
		multi.transform_format = MultiMesh.TRANSFORM_3D
		multi.mesh = entry["mesh"]
		multi.instance_count = items.size()
		var view := MultiMeshInstance3D.new()
		view.multimesh = multi
		view.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		holder.add_child(view)
		var mesh_xf: Transform3D = entry["xf"]
		for i in items.size():
			multi.set_instance_transform(i, _transform(items[i]) * mesh_xf)
	for item in items:
		_add_proxy(holder, item)


func _add_proxy(holder: Node3D, item: Dictionary) -> void:
	var policy := String(item.get("collision_policy", "none"))
	if policy != "pole" and policy != "trunk" and policy != "vehicle":
		return
	var size_m: Array = item.get("size_m", [1, 1, 1])
	var height := float(size_m[1])
	var box_size := Vector3(0.2, height, 0.2)
	var group := &"m03_collision_proxy"
	if policy == "trunk":
		box_size = Vector3(0.28, minf(2.2, height * 0.55), 0.28)
	elif policy == "vehicle":
		box_size = Vector3(float(size_m[0]), height, float(size_m[2]))
		group = &"m03_vehicle_proxy"
	var body := StaticBody3D.new()
	body.name = "CollisionProxy"
	body.add_to_group(group)
	body.collision_layer = 1
	body.collision_mask = 0
	body.transform = _transform(item)
	var shape_node := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = box_size
	shape_node.shape = box
	shape_node.position = Vector3(0.0, box_size.y * 0.5, 0.0)
	body.add_child(shape_node)
	holder.add_child(body)


func _place_decals(items: Array) -> void:
	if items.is_empty():
		return
	var root := Node3D.new()
	root.name = "Decals"
	add_child(root)
	for item in items:
		if typeof(item) != TYPE_DICTIONARY:
			continue
		var row: Dictionary = item
		var tex := load(String(row.get("path", ""))) as Texture2D
		if tex == null:
			push_error("[M03] missing decal %s" % row.get("path", ""))
			continue
		var size: Array = row.get("size_m", [0.4, 0.4])
		var quad := QuadMesh.new()
		quad.size = Vector2(float(size[0]), float(size[1]))
		var mat := StandardMaterial3D.new()
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
		mat.alpha_scissor_threshold = 0.5
		mat.cull_mode = BaseMaterial3D.CULL_DISABLED
		mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
		mat.albedo_texture = tex
		mat.roughness = 1.0
		mat.specular_mode = BaseMaterial3D.SPECULAR_DISABLED
		mat.render_priority = 1
		quad.material = mat
		var view := MeshInstance3D.new()
		view.name = String(row.get("asset_id", "decal"))
		view.mesh = quad
		view.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var p: Array = row["position_xyz"]
		var x := float(p[0])
		var y := float(p[1])
		var z := float(p[2])
		var n: Array = row.get("normal_xyz", [0, 1, 0])
		var normal := Vector3(float(n[0]), float(n[1]), float(n[2]))
		if String(row.get("mount", "ground")) == "wall" and Vector2(normal.x, normal.z).length() > 0.01:
			var out := Vector3(normal.x, 0.0, normal.z).normalized()
			# QuadMesh faces local +Z. looking_at points the node's -Z at a
			# target, so aiming at -out leaves +Z (the printed face) outward.
			view.position = Vector3(x, y, z) + out * 0.012
			view.basis = Basis.looking_at(-out, Vector3.UP)
		else:
			view.position = Vector3(x, _snap_y(x, y, z) + 0.012, z)
			view.basis = Basis(Vector3.RIGHT, PI * 0.5)
		root.add_child(view)


func _place_markers(npcs: Array, objective: Variant) -> void:
	var world := get_parent()
	if world == null:
		return
	# The folder is already in the scene. Adding it here would run while the
	# world is still entering the tree, and Godot rejects that add_child.
	var folder := world.get_node_or_null(^"NpcSpawns") as Node3D
	if folder == null:
		push_error("[M03] NpcSpawns is missing from the world")
		return
	for row in npcs:
		if typeof(row) == TYPE_DICTIONARY:
			_add_marker(folder, row)
	if typeof(objective) == TYPE_DICTIONARY and (objective as Dictionary).has("id"):
		_add_marker(folder, objective)


func _add_marker(folder: Node3D, row: Dictionary) -> void:
	var p: Array = row["position_xyz"]
	var f: Array = row.get("facing_xyz", [0, 0, 1])
	var pos := Vector3(float(p[0]), float(p[1]), float(p[2]))
	var facing := Vector3(float(f[0]), 0.0, float(f[2]))
	if facing.length() < 0.01:
		facing = Vector3(0, 0, 1)
	facing = facing.normalized()
	var hit_y := _snap_y(pos.x, pos.y, pos.z)
	if absf(hit_y - pos.y) < 0.05:
		pos.y = hit_y
	var marker := Marker3D.new()
	marker.name = String(row["id"])
	marker.position = pos
	# Godot looking_at aims -Z at the target. Facing is the sidewalk
	# outward vector, so the marker's -Z points into the street.
	marker.basis = Basis.looking_at(facing, Vector3.UP)
	folder.add_child(marker)


func _snap_y(x: float, y: float, z: float) -> float:
	var world_3d := get_world_3d()
	if world_3d == null:
		return y
	var from := Vector3(x, y + 1.5, z)
	var to := Vector3(x, y - 1.5, z)
	var query := PhysicsRayQueryParameters3D.create(from, to, 1)
	var hit := world_3d.direct_space_state.intersect_ray(query)
	if hit.is_empty():
		return y
	var normal: Vector3 = hit.normal
	if normal.angle_to(Vector3.UP) > deg_to_rad(25.0):
		return y
	var hit_y := float(hit.position.y)
	if absf(hit_y - y) > 0.45:
		return y
	return hit_y


func _transform(item: Dictionary) -> Transform3D:
	var p: Array = item["position_xyz"]
	var yaw := float(item.get("rotation_y", 0.0))
	return Transform3D(Basis(Vector3.UP, yaw), Vector3(float(p[0]), float(p[1]), float(p[2])))


func _collect(node: Node, into: Array[Dictionary], asset_root: Node3D) -> void:
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var relative: Transform3D = asset_root.global_transform.affine_inverse() * node.global_transform
		into.append({
			"mesh": (node as MeshInstance3D).mesh,
			"xf": relative,
		})
	for child in node.get_children():
		_collect(child, into, asset_root)
