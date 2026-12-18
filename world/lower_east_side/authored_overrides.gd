extends RefCounted

## Reads authored placement nodes. Safe to call during another node's _ready:
## the placement nodes already exist, and their exports do not depend on _ready.

const PLACEMENT := preload("res://world/lower_east_side/authored_placement.gd")


static func from_world(world: Node) -> Dictionary:
	if world == null:
		return _empty()
	return from_node(world.get_node_or_null(^"AuthoredPlacements"))


static func from_node(root: Node) -> Dictionary:
	var result := _empty()
	if root == null:
		return result
	var pending: Array[Node] = [root]
	while not pending.is_empty():
		var item: Node = pending.pop_back()
		if item.get_script() == PLACEMENT:
			var record: Dictionary = item.replacement_record()
			(result["records"] as Array).append(record)
			if record["enabled"]:
				_collect(result, record)
		for child in item.get_children():
			if String(child.name) == "Asset":
				continue
			pending.append(child)
	return result


static func _empty() -> Dictionary:
	return {
		"storefronts": {},
		"uppers": {},
		"props": {},
		"records": [],
	}


static func _collect(result: Dictionary, record: Dictionary) -> void:
	var group := String(record["asset_group"])
	for raw in record["replaces"]:
		var key := String(raw)
		if group == "ground":
			result["storefronts"][key] = true
		elif group == "upper" and (key.begins_with("bin_") or key.begins_with("bin:")):
			var bin_name := key
			if key.begins_with("bin:"):
				bin_name = "bin_" + key.trim_prefix("bin:")
			result["uppers"][bin_name] = float(record["ground_height_m"])
		else:
			result["props"][key] = true
