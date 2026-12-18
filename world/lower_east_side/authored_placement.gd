@tool
extends Node3D

## One artist-controlled placement. The node transform is the override:
## position, rotation, and scale survive procedural regeneration because
## generators do not write this scene.

@export var location_id: String = ""
@export var building_id: String = ""
@export_enum("ground", "upper", "props") var asset_group: String = "ground"
@export var asset_scene: PackedScene
## Generated ids to hide. Empty keeps the generated mesh and adds this asset.
## ground: storefront_lukes or lukes
## upper: bin_1005447 hides facade triangles above ground_height_m
## props: a PLACEMENT.json instance_id, or urban_seed:28
@export var replaces: PackedStringArray = PackedStringArray()
@export var enabled: bool = true
@export var ground_height_m: float = 3.7


func _enter_tree() -> void:
	_ensure_asset()


func _ready() -> void:
	_ensure_asset()


func _ensure_asset() -> void:
	if not enabled or asset_scene == null:
		return
	if get_node_or_null(^"Asset") != null:
		return
	var node := asset_scene.instantiate()
	if node == null:
		push_warning("[M05] %s did not instantiate" % name)
		return
	node.name = "Asset"
	add_child(node)
	if Engine.is_editor_hint() and get_tree() != null and get_tree().edited_scene_root != null:
		_own_recursive(node, get_tree().edited_scene_root)


func _own_recursive(node: Node, root: Node) -> void:
	node.owner = root
	for child in node.get_children():
		_own_recursive(child, root)


func replacement_record() -> Dictionary:
	var active := enabled and asset_scene != null
	return {
		"node_name": String(name),
		"location_id": location_id,
		"building_id": building_id,
		"asset_group": asset_group,
		"replaces": _replace_ids(),
		"enabled": active,
		"ground_height_m": ground_height_m,
		"scene_path": asset_scene.resource_path if asset_scene != null else "",
	}


func _replace_ids() -> PackedStringArray:
	var ids := PackedStringArray()
	for item in replaces:
		var text := String(item).strip_edges()
		if text == "":
			continue
		ids.append(text)
		if asset_group == "ground" and not text.begins_with("storefront_"):
			ids.append("storefront_" + text)
	return ids
