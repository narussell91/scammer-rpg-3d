extends Node3D

## Footprint facades and street props. Both are decorative.
## Authoritative collision stays on the surveyed building and street meshes.
## Poles and tree trunks get an explicit box, not a trimesh of the visual.

const FACADE_PATH := "res://world/buildings/generated/m02/facades.glb"
const PLACEMENT_PATH := "res://world/buildings/generated/m02/PLACEMENT.json"
const StorefrontAdapter := preload("res://world/lower_east_side/storefront_adapter.gd")
const AuthoredOverrides := preload("res://world/lower_east_side/authored_overrides.gd")
const BRICK_SHADER := preload("res://world/lower_east_side/facade_surface.gdshader")

## Spatial batches stay inside 20–40 m so a street corner can cull the next block.
const CELL_M := 36.0

## Box size in the prop's local frame. The pole/trunk stands on the placement
## point, which is the asset origin (ground). Y is up in that same frame.
const PROXY_SIZE := {
	"streetlight": Vector3(0.22, 5.4, 0.22),
	"traffic_signal": Vector3(0.22, 5.2, 0.22),
	"tree": Vector3(0.28, 2.2, 0.28),
}

var _retained: Array = []
var suppressed_prop_count := 0


func _ready() -> void:
	_add_facades()
	_add_props()


func _add_facades() -> void:
	var packed := load(FACADE_PATH) as PackedScene
	if packed == null:
		push_error("[M02] facades.glb did not import")
		return
	var source := packed.instantiate()
	source.name = "FacadeSource"
	add_child(source)
	var facades := Node3D.new()
	facades.name = "Facades"
	add_child(facades)
	var overrides: Dictionary = AuthoredOverrides.from_world(get_parent())
	_batch_facades(source, facades, overrides)
	source.free()
	StorefrontAdapter.apply(facades, StorefrontAdapter.DEFAULT_MANIFEST, overrides["storefronts"])


func _batch_facades(source: Node, facades: Node3D, overrides: Dictionary = {}) -> void:
	var buckets := {}
	var meshes: Array[MeshInstance3D] = []
	_collect_meshes(source, meshes)
	var hidden_stores: Dictionary = overrides.get("storefronts", {})
	var uppers: Dictionary = overrides.get("uppers", {})
	for mi in meshes:
		var store_name := _storefront_name(mi)
		if store_name != "":
			if hidden_stores.has(store_name):
				continue
			var kept := mi.duplicate() as MeshInstance3D
			kept.name = store_name
			kept.transform = mi.global_transform
			kept.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
			facades.add_child(kept)
			continue
		if mi.mesh == null:
			continue
		var mesh_to_batch: Mesh = mi.mesh
		var bin_name := _bin_name(mi)
		if uppers.has(bin_name):
			var filtered := filter_upper_mesh(mi.mesh, mi.global_transform, float(uppers[bin_name]))
			if filtered.get_surface_count() == 0:
				continue
			mesh_to_batch = filtered
		var building_tint := _building_tint(mi)
		var center: Vector3 = mi.global_transform * mesh_to_batch.get_aabb().get_center()
		var cx := int(floor(center.x / CELL_M))
		var cz := int(floor(center.z / CELL_M))
		var xf := mi.global_transform
		var basis := xf.basis
		for surface in mesh_to_batch.get_surface_count():
			var mat := mesh_to_batch.surface_get_material(surface)
			if mat == null:
				mat = mi.get_active_material(surface)
			var brick := _material_name(mat).begins_with("brick_")
			if brick:
				mat = _brick_material(mat)
			elif _material_name(mat) == "glass" and mat is BaseMaterial3D:
				(mat as BaseMaterial3D).cull_mode = BaseMaterial3D.CULL_BACK
			var key := "%s|%d|%d" % [_material_name(mat), cx, cz]
			if not buckets.has(key):
				# Plain Arrays, not Packed*Arrays. A Packed array stored in a
				# Dictionary is copied on read, so append would be discarded.
				buckets[key] = {"mat": mat, "verts": [], "norms": [], "uvs": [], "colors": [], "idx": []}
			var bucket: Dictionary = buckets[key]
			var arrays: Array = mesh_to_batch.surface_get_arrays(surface)
			var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
			var norms: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
			var uvs: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
			var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
			var base := (bucket["verts"] as Array).size()
			var out_verts: Array = bucket["verts"]
			var out_norms: Array = bucket["norms"]
			var out_uvs: Array = bucket["uvs"]
			var out_colors: Array = bucket["colors"]
			var out_idx: Array = bucket["idx"]
			var tint := building_tint if brick else Color.WHITE
			for i in verts.size():
				out_verts.append(xf * verts[i])
				var normal := Vector3.UP
				if norms != null and i < norms.size():
					normal = (basis * norms[i]).normalized()
				out_norms.append(normal)
				out_colors.append(tint)
				if uvs != null and i < uvs.size():
					out_uvs.append(uvs[i])
				else:
					out_uvs.append(Vector2.ZERO)
			if indices == null or indices.is_empty():
				for i in verts.size():
					out_idx.append(base + i)
			else:
				for index in indices:
					out_idx.append(base + int(index))
	for key in buckets:
		var bucket: Dictionary = buckets[key]
		var merged: Array = []
		merged.resize(Mesh.ARRAY_MAX)
		merged[Mesh.ARRAY_VERTEX] = PackedVector3Array(bucket["verts"])
		merged[Mesh.ARRAY_NORMAL] = PackedVector3Array(bucket["norms"])
		merged[Mesh.ARRAY_TEX_UV] = PackedVector2Array(bucket["uvs"])
		merged[Mesh.ARRAY_COLOR] = PackedColorArray(bucket["colors"])
		merged[Mesh.ARRAY_INDEX] = PackedInt32Array(bucket["idx"])
		var mesh := ArrayMesh.new()
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, merged)
		mesh.surface_set_material(0, bucket["mat"])
		var view := MeshInstance3D.new()
		view.mesh = mesh
		view.name = "batch_" + String(key).replace("|", "_")
		view.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		facades.add_child(view)


func _collect_meshes(node: Node, into: Array[MeshInstance3D]) -> void:
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		into.append(node)
	for child in node.get_children():
		_collect_meshes(child, into)


func _storefront_name(node: Node) -> String:
	var current: Node = node
	while current != null and current != self:
		var node_name := String(current.name)
		if node_name.begins_with("storefront_"):
			return node_name
		current = current.get_parent()
	return ""


func _brick_material(source: Material) -> ShaderMaterial:
	var shader_mat := ShaderMaterial.new()
	shader_mat.shader = BRICK_SHADER
	shader_mat.resource_name = _material_name(source)
	if source is BaseMaterial3D:
		shader_mat.set_shader_parameter("albedo", (source as BaseMaterial3D).albedo_texture)
	return shader_mat


func _building_tint(node: Node) -> Color:
	var current := node
	while current != null:
		var node_name := String(current.name)
		if node_name.begins_with("bin_"):
			var h := node_name.hash()
			return Color(
				0.93 + float(absi(h % 13)) * 0.008,
				0.94 + float(absi((h >> 5) % 11)) * 0.007,
				0.92 + float(absi((h >> 9) % 9)) * 0.008
			)
		current = current.get_parent()
	return Color.WHITE


func _material_name(mat: Material) -> String:
	if mat == null:
		return "none"
	if mat.resource_name != "":
		return mat.resource_name
	return "mat_%d" % mat.get_instance_id()


func _add_props() -> void:
	if not FileAccess.file_exists(PLACEMENT_PATH):
		push_error("[M02] placement manifest missing")
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(PLACEMENT_PATH))
	if typeof(parsed) != TYPE_DICTIONARY:
		push_error("[M02] placement manifest is not an object")
		return
	var props: Array = parsed.get("props", [])
	var replaced := _replaced_ids()
	var authored: Dictionary = AuthoredOverrides.from_world(get_parent()).get("props", {})
	for prop_id in authored:
		replaced[String(prop_id)] = true
	var grouped := {}
	for item in props:
		if typeof(item) != TYPE_DICTIONARY:
			continue
		if replaced.has(String(item.get("instance_id", ""))):
			if authored.has(String(item.get("instance_id", ""))):
				suppressed_prop_count += 1
			continue
		var path := String(item.get("path", ""))
		if not grouped.has(path):
			grouped[path] = []
		(grouped[path] as Array).append(item)
	var root := Node3D.new()
	root.name = "Props"
	add_child(root)
	for path in grouped.keys():
		_add_group(root, String(path), grouped[path])


func _add_group(root: Node3D, path: String, items: Array) -> void:
	var packed := load(path) as PackedScene
	if packed == null:
		push_error("[M02] missing prop %s" % path)
		return
	_retained.append(packed)
	var sample := packed.instantiate()
	# In the tree, global_transform is the asset's authored node chain.
	# These GLBs are a single identity node; the multiply keeps that honest
	# if an export later adds a conversion node.
	var scratch := Node3D.new()
	scratch.visible = false
	add_child(scratch)
	scratch.add_child(sample)
	var meshes: Array[Dictionary] = []
	_collect(sample, meshes, sample)
	scratch.free()
	if meshes.is_empty():
		push_error("[M02] %s has no mesh" % path)
		return
	var holder := Node3D.new()
	holder.name = String(items[0].get("asset_id", "prop"))
	root.add_child(holder)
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
			# Same yaw the placer stored: rotation about Y points the asset +Z.
			multi.set_instance_transform(i, _transform(items[i]) * mesh_xf)
	for item in items:
		var policy := String(item.get("collision_policy", "none"))
		if policy != "pole" and policy != "trunk":
			continue
		var asset := String(item.get("asset_id", ""))
		if not PROXY_SIZE.has(asset):
			push_error("[M02] no collision box for %s" % asset)
			continue
		var size: Vector3 = PROXY_SIZE[asset]
		var body := StaticBody3D.new()
		body.name = "CollisionProxy"
		# Godot renames later siblings, so the group is the stable identity.
		body.add_to_group(&"m02_collision_proxy")
		body.collision_layer = 1
		body.collision_mask = 0
		body.transform = _transform(item)
		var shape_node := CollisionShape3D.new()
		var box := BoxShape3D.new()
		box.size = size
		shape_node.shape = box
		shape_node.position = Vector3(0.0, size.y * 0.5, 0.0)
		body.add_child(shape_node)
		holder.add_child(body)


func _replaced_ids() -> Dictionary:
	var found := {}
	var path := "res://world/buildings/generated/m03/URBAN_PLACEMENT.json"
	if not FileAccess.file_exists(path):
		return found
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if typeof(parsed) != TYPE_DICTIONARY:
		return found
	for id in (parsed as Dictionary).get("replaced_prop_ids", []):
		found[String(id)] = true
	return found


func _transform(item: Dictionary) -> Transform3D:
	var p: Array = item["position_xyz"]
	var yaw := float(item.get("rotation_y", 0.0))
	return Transform3D(Basis(Vector3.UP, yaw), Vector3(float(p[0]), float(p[1]), float(p[2])))


func _bin_name(node: Node) -> String:
	var current: Node = node
	while current != null and current != self:
		var node_name := String(current.name)
		if node_name.begins_with("bin_"):
			return node_name
		current = current.get_parent()
	return ""


## Keep triangles at or below ground_y. Upper-facade overrides use this so the
## storefront band stays when only the floors above it are replaced.
func filter_upper_mesh(mesh: Mesh, xf: Transform3D, ground_y: float) -> ArrayMesh:
	var inverse := xf.affine_inverse()
	var out := ArrayMesh.new()
	var limit := ground_y + 0.02
	for surface in mesh.get_surface_count():
		var arrays: Array = mesh.surface_get_arrays(surface)
		var verts: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var norms := PackedVector3Array()
		var uvs := PackedVector2Array()
		var indices := PackedInt32Array()
		if arrays[Mesh.ARRAY_NORMAL] != null:
			norms = arrays[Mesh.ARRAY_NORMAL]
		if arrays[Mesh.ARRAY_TEX_UV] != null:
			uvs = arrays[Mesh.ARRAY_TEX_UV]
		if arrays[Mesh.ARRAY_INDEX] != null:
			indices = arrays[Mesh.ARRAY_INDEX]
		if indices.is_empty():
			indices = PackedInt32Array()
			indices.resize(verts.size())
			for i in verts.size():
				indices[i] = i
		var new_verts: Array = []
		var new_norms: Array = []
		var new_uvs: Array = []
		var new_idx: Array = []
		var cursor := 0
		while cursor + 2 < indices.size():
			var ids := [int(indices[cursor]), int(indices[cursor + 1]), int(indices[cursor + 2])]
			cursor += 3
			var local: Array[Vector3] = [verts[ids[0]], verts[ids[1]], verts[ids[2]]]
			var world: Array[Vector3] = [xf * local[0], xf * local[1], xf * local[2]]
			var above: Array[bool] = [world[0].y > limit, world[1].y > limit, world[2].y > limit]
			var count := int(above[0]) + int(above[1]) + int(above[2])
			var uv: Array[Vector2] = []
			var normal: Array[Vector3] = []
			for k in 3:
				if uvs != null and ids[k] < uvs.size():
					uv.append(uvs[ids[k]])
				else:
					uv.append(Vector2.ZERO)
				if norms != null and ids[k] < norms.size():
					normal.append(norms[ids[k]])
				else:
					normal.append(Vector3.UP)
			if count == 3:
				continue
			if count == 0:
				_push_tri(new_verts, new_norms, new_uvs, new_idx, local, normal, uv)
				continue
			var poly_l: Array[Vector3] = []
			var poly_n: Array[Vector3] = []
			var poly_u: Array[Vector2] = []
			for i in 3:
				var j := (i + 1) % 3
				if not above[i]:
					poly_l.append(local[i])
					poly_n.append(normal[i])
					poly_u.append(uv[i])
				if above[i] != above[j]:
					var dy := world[j].y - world[i].y
					var t := 0.0 if absf(dy) < 1e-6 else (limit - world[i].y) / dy
					t = clampf(t, 0.0, 1.0)
					poly_l.append(inverse * world[i].lerp(world[j], t))
					poly_n.append(normal[i].lerp(normal[j], t).normalized())
					poly_u.append(uv[i].lerp(uv[j], t))
			if poly_l.size() < 3:
				continue
			for k in range(1, poly_l.size() - 1):
				_push_tri(
					new_verts, new_norms, new_uvs, new_idx,
					[poly_l[0], poly_l[k], poly_l[k + 1]],
					[poly_n[0], poly_n[k], poly_n[k + 1]],
					[poly_u[0], poly_u[k], poly_u[k + 1]]
				)
		if new_verts.is_empty():
			continue
		var merged: Array = []
		merged.resize(Mesh.ARRAY_MAX)
		merged[Mesh.ARRAY_VERTEX] = PackedVector3Array(new_verts)
		merged[Mesh.ARRAY_NORMAL] = PackedVector3Array(new_norms)
		merged[Mesh.ARRAY_TEX_UV] = PackedVector2Array(new_uvs)
		merged[Mesh.ARRAY_INDEX] = PackedInt32Array(new_idx)
		out.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, merged)
		out.surface_set_material(out.get_surface_count() - 1, mesh.surface_get_material(surface))
	return out


func _push_tri(verts: Array, norms: Array, uvs: Array, indices: Array, points: Array, normals: Array, tex: Array) -> void:
	var base := verts.size()
	for i in 3:
		verts.append(points[i])
		norms.append(normals[i])
		uvs.append(tex[i])
		indices.append(base + i)


func _collect(node: Node, into: Array[Dictionary], asset_root: Node3D) -> void:
	if node is MeshInstance3D and (node as MeshInstance3D).mesh != null:
		var relative: Transform3D = asset_root.global_transform.affine_inverse() * node.global_transform
		into.append({
			"mesh": (node as MeshInstance3D).mesh,
			"xf": relative,
		})
	for child in node.get_children():
		_collect(child, into, asset_root)
