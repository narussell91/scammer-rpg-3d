extends Node3D

## Footprint facades and street props. Both are decorative.
## Authoritative collision stays on the surveyed building and street meshes.
## Poles and tree trunks get an explicit box, not a trimesh of the visual.

const FACADE_PATH := "res://world/buildings/generated/m02/facades.glb"
const PLACEMENT_PATH := "res://world/buildings/generated/m02/PLACEMENT.json"

## Box size in the prop's local frame. The pole/trunk stands on the placement
## point, which is the asset origin (ground). Y is up in that same frame.
const PROXY_SIZE := {
	"streetlight": Vector3(0.22, 5.4, 0.22),
	"traffic_signal": Vector3(0.22, 5.2, 0.22),
	"tree": Vector3(0.28, 2.2, 0.28),
}

var _retained: Array = []


func _ready() -> void:
	_add_facades()
	_add_props()


func _add_facades() -> void:
	var packed := load(FACADE_PATH) as PackedScene
	if packed == null:
		push_error("[M02] facades.glb did not import")
		return
	var facades := packed.instantiate()
	facades.name = "Facades"
	add_child(facades)


func _add_props() -> void:
	if not FileAccess.file_exists(PLACEMENT_PATH):
		push_error("[M02] placement manifest missing")
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(PLACEMENT_PATH))
	if typeof(parsed) != TYPE_DICTIONARY:
		push_error("[M02] placement manifest is not an object")
		return
	var props: Array = parsed.get("props", [])
	var grouped := {}
	for item in props:
		if typeof(item) != TYPE_DICTIONARY:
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
