extends SceneTree

## Headless checks for authored placement, pilot closures, and the lighter fog.
## Gameplay entrances stay on their surveyed markers.


const ENTRANCES := {
	"lukes": Vector3(-16.5926, 0.1524, 1.0288),
	"bar_valentina": Vector3(-13.1466, 0.1524, 16.5812),
	"sunday_to_sunday": Vector3(2.6802, 0.1524, 13.3315),
	"dudleys": Vector3(-9.229, 0.1524, 6.5294),
	"kallmeyer": Vector3(-20.686, 0.1524, 36.889),
}


func _initialize() -> void:
	var results: Array = []
	var world := (load("res://world/lower_east_side/broome_orchard.tscn") as PackedScene).instantiate()
	root.add_child(world)
	for _i in 8:
		await process_frame
	results.append(_placements(world))
	results.append(_storefronts(world))
	results.append(_groups(world))
	results.append(_entrances(world))
	results.append(_fog(world))
	results.append(_closures(world))
	results.append(_upper_filter(world))
	results.append(_collision_scope(world))
	results.append(await _player_rests(world))
	var failed := 0
	for item in results:
		if String(item["status"]) == "FAIL":
			failed += 1
		print(item["test_id"], " ", item["status"], " ", item["actual_result"])
	var payload := {"suite": "validate_m05", "failed": failed, "results": results}
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://docs/world/m05"))
	var handle := FileAccess.open("res://docs/world/m05/validation_runtime.json", FileAccess.WRITE)
	handle.store_string(JSON.stringify(payload, "  "))
	handle.close()
	quit(1 if failed > 0 else 0)


func _placements(world: Node) -> Dictionary:
	var root_node := world.get_node_or_null("AuthoredPlacements")
	var lukes := world.get_node_or_null("AuthoredPlacements/lukes_storefront")
	var planter := world.get_node_or_null("AuthoredPlacements/orchard_planter")
	var tower := world.get_node_or_null("AuthoredPlacements/corner_roof_tower")
	var front := Vector3.ZERO
	var scale := Vector3.ZERO
	var asset := false
	if lukes is Node3D:
		var node := lukes as Node3D
		front = node.global_transform.basis * Vector3(0, 0, 1)
		scale = node.scale
		asset = node.get_node_or_null("Asset") != null
	var facing_ok := front.dot(Vector3(0.3631, 0.0, -0.9317)) > 0.98
	var scale_ok := scale.distance_to(Vector3.ONE) < 0.02
	var tower_scene := false
	if tower != null and tower.get("asset_scene") != null:
		tower_scene = String(tower.asset_scene.resource_path).ends_with("corner_roof_tower.tscn")
	var ok := root_node != null and lukes != null and planter != null and tower != null and asset and facing_ok and scale_ok and tower_scene
	return _row("authored_nodes", ok, "Luke's, the planter, and the roof scene are placed, and Luke's +Z faces the street", "front %s scale %s asset %s tower_scene %s" % [front, scale, asset, tower_scene])


func _storefronts(world: Node) -> Dictionary:
	var facades := world.get_node_or_null("Architecture/Facades")
	var luke_generated := false
	var luke_adapter := false
	var others := 0
	if facades != null:
		luke_generated = facades.find_child("storefront_lukes", true, false) != null
		luke_adapter = facades.find_child("BusinessAsset_lukes", true, false) != null
		for business in ["bar_valentina", "dudleys", "sunday_to_sunday", "kallmeyer"]:
			if facades.find_child("BusinessAsset_" + business, true, false) != null:
				others += 1
	var architecture := world.get_node_or_null("Architecture")
	var props_hidden: int = architecture.suppressed_prop_count if architecture != null else -1
	var dressing := world.get_node_or_null("Dressing")
	var urban_hidden: int = dressing.suppressed_urban_count if dressing != null else -1
	var ok := not luke_generated and not luke_adapter and others == 4 and props_hidden >= 1 and urban_hidden >= 1
	return _row("replacement_scope", ok, "Luke's generated interval is gone, the other four shops stay, and one prop plus one roof instance are suppressed", "luke_generated %s luke_adapter %s others %s props %s urban %s" % [luke_generated, luke_adapter, others, props_hidden, urban_hidden])


func _groups(world: Node) -> Dictionary:
	var groups := {}
	for child in world.get_node("AuthoredPlacements").get_children():
		groups[String(child.asset_group)] = true
	var ok := groups.has("ground") and groups.has("upper") and groups.has("props")
	return _row("asset_groups", ok, "Ground, upper, and props each have an authored placement", str(groups.keys()))


func _entrances(world: Node) -> Dictionary:
	var worst := 0.0
	var missing := ""
	for business in ENTRANCES:
		var marker := world.get_node_or_null("Entrances/" + business) as Node3D
		if marker == null:
			missing = business
			worst = 99.0
			continue
		worst = maxf(worst, marker.global_position.distance_to(ENTRANCES[business]))
	var ok := missing == "" and worst < 0.01
	return _row("entrances", ok, "The five gameplay entrance markers stay on their surveyed points", "worst_m %.4f missing %s" % [worst, missing])


func _fog(world: Node) -> Dictionary:
	var env_node := world.get_node("Environment/WorldEnvironment") as WorldEnvironment
	var density := env_node.environment.fog_density
	var aerial := env_node.environment.fog_aerial_perspective
	var enabled := env_node.environment.fog_enabled
	var ok := enabled and density > 0.0015 and density < 0.0032 and aerial > 0.1 and aerial < 0.3
	return _row("fog", ok, "Daylight fog stays on and lighter than the 0.0045 lock", "density %.4f aerial %.2f" % [density, aerial])


func _closures(world: Node) -> Dictionary:
	var root_node := world.get_node_or_null("PilotClosures")
	var walls := 0
	var apron := false
	if root_node != null:
		for child in root_node.get_children():
			if String(child.name).begins_with("Closure_"):
				walls += 1
			if String(child.name) == "SidewalkApron":
				apron = true
	var ok := walls >= 1 and apron
	return _row("closures", ok, "Pilot crack walls and the Orchard sidewalk apron exist and are visual only", "walls %s apron %s" % [walls, apron])


func _upper_filter(world: Node) -> Dictionary:
	var architecture := world.get_node("Architecture")
	var mesh := ArrayMesh.new()
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = PackedVector3Array([
		Vector3(0, 0, 0), Vector3(1, 0, 0), Vector3(0, 1, 0),
		Vector3(0, 5, 0), Vector3(1, 5, 0), Vector3(0, 6, 0),
	])
	arrays[Mesh.ARRAY_INDEX] = PackedInt32Array([0, 1, 2, 3, 4, 5])
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	var filtered: ArrayMesh = architecture.filter_upper_mesh(mesh, Transform3D.IDENTITY, 3.7)
	var kept := 0
	var high := 0
	if filtered.get_surface_count() > 0:
		var verts: PackedVector3Array = filtered.surface_get_arrays(0)[Mesh.ARRAY_VERTEX]
		var indices: PackedInt32Array = filtered.surface_get_arrays(0)[Mesh.ARRAY_INDEX]
		kept = indices.size() / 3
		for index in indices:
			if verts[index].y > 3.72:
				high += 1
	var ok := kept >= 1 and high == 0
	return _row("upper_filter", ok, "An upper override keeps the ground triangle and drops the triangle above the band", "kept %s verts_above %s" % [kept, high])


func _collision_scope(world: Node) -> Dictionary:
	var leaked := 0
	var pending: Array[Node] = [world]
	while not pending.is_empty():
		var item: Node = pending.pop_back()
		var path := str(item.get_path())
		if item is StaticBody3D and (path.contains("AuthoredPlacements") or path.contains("PilotClosures") or path.contains("Facades")):
			leaked += 1
		pending.append_array(item.get_children())
	var ok := leaked == 0
	return _row("collision_scope", ok, "Authored visuals, closures, and facade batches do not add collision bodies", "leaked %s" % leaked)


func _player_rests(world: Node) -> Dictionary:
	var player := (load("res://player/player.tscn") as PackedScene).instantiate()
	world.add_child(player)
	player.place_at(world.get_node("PlayerSpawn").global_transform)
	for _i in 30:
		await physics_frame
	var y: float = (player as Node3D).global_position.y
	var ok: bool = y > 0.05 and y < 0.6
	return _row("player_rest", ok, "The player still rests on the sidewalk at the surveyed spawn", "y %.3f" % y)


func _row(test_id: String, ok: bool, expected: String, actual: String) -> Dictionary:
	return {"test_id": test_id, "status": "PASS" if ok else "FAIL", "expected_result": expected, "actual_result": actual}
