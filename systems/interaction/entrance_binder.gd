class_name EntranceBinder
extends RefCounted
## Integration adapter: turns plain world-side Marker3D entrance markers into
## BusinessEntrance interaction nodes, so the world branch never needs game
## scripts. The world agent's marker convention is not final; this adapter
## accepts a marker if it has a `business_id` metadata entry (preferred) or,
## failing that, uses the marker's node name.
##
## Usage (integration branch only):
##   EntranceBinder.bind_markers(world.get_node("Entrances"))


## Creates one BusinessEntrance per Marker3D directly under `markers_root`.
## Returns the created entrances. Markers already bound are skipped.
static func bind_markers(markers_root: Node, use_name_fallback: bool = true) -> Array[BusinessEntrance]:
	var created: Array[BusinessEntrance] = []
	if markers_root == null:
		push_error("[EntranceBinder] markers_root is null; no entrances bound.")
		return created
	for child in markers_root.get_children():
		var marker := child as Marker3D
		if marker == null or marker.has_meta(&"_bound_entrance"):
			continue
		var id := ""
		if marker.has_meta(&"business_id"):
			id = str(marker.get_meta(&"business_id"))
		elif use_name_fallback:
			id = String(marker.name).to_snake_case()
		if id.is_empty():
			push_warning("[EntranceBinder] Marker '%s' has no business_id; skipped." % marker.get_path())
			continue
		var entrance := BusinessEntrance.new()
		entrance.name = "Entrance_%s" % id
		entrance.business_id = id
		if marker.has_meta(&"display_name"):
			entrance.display_name = str(marker.get_meta(&"display_name"))
		marker.add_child(entrance)
		marker.set_meta(&"_bound_entrance", entrance)
		created.append(entrance)
	return created
