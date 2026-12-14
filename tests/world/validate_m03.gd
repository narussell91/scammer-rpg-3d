extends SceneTree

## Coverage, boundary collision, facade batches, and the optional manifest.
## Headless. Uses a synthetic storefront fixture, not another agent's assets.


const FIXTURE := "res://tests/world/fixtures/businesses/MANIFEST.json"


func _initialize() -> void:
	var results: Array = []
	var world := (load("res://world/lower_east_side/broome_orchard.tscn") as PackedScene).instantiate()
	root.add_child(world)
	for _i in 4:
		await process_frame
	results.append(_batches(world))
	results.append(_generic_storefronts(world))
	results.append(_ground_collision(world))
	results.append(_ground_rays(world))
	results.append(_adapter(world))
	var failed := 0
	for item in results:
		if String(item["status"]) == "FAIL":
			failed += 1
		print(item["test_id"], " ", item["status"], " ", item["actual_result"])
	var payload := {"suite": "validate_m03", "failed": failed, "results": results}
	var handle := FileAccess.open("res://docs/world/m03/validation_runtime.json", FileAccess.WRITE)
	handle.store_string(JSON.stringify(payload, "  "))
	handle.close()
	quit(1 if failed > 0 else 0)


func _batches(world: Node) -> Dictionary:
	var facades := world.get_node_or_null("Architecture/Facades")
	var batches := 0
	var storefronts := 0
	if facades != null:
		for child in facades.get_children():
			if str(child.name).begins_with("batch_"):
				batches += 1
			if str(child.name).begins_with("storefront_"):
				storefronts += 1
	var ok := batches >= 20 and batches <= 280 and storefronts == 5
	return _row("facade_batches", ok, "Spatial batches replace per-building draws; five storefront intervals stay separate", "batches %d storefronts %d" % [batches, storefronts])


func _generic_storefronts(world: Node) -> Dictionary:
	var visible := 0
	var assets := 0
	var facades := world.get_node_or_null("Architecture/Facades")
	if facades != null:
		for child in facades.get_children():
			var node_name := str(child.name)
			if node_name.begins_with("storefront_") and child.visible:
				visible += 1
			if node_name.begins_with("BusinessAsset_"):
				assets += 1
	var ok := visible == 0 and assets == 5
	return _row("generic_kept", ok, "Production manifest replaces all five generic storefront intervals", "visible_generic %d assets %d" % [visible, assets])


func _ground_collision(world: Node) -> Dictionary:
	var ground := world.get_node_or_null("GroundContinuity")
	var bodies := 0
	var bad := 0
	if ground != null:
		var pending: Array[Node] = [ground]
		while not pending.is_empty():
			var item: Node = pending.pop_back()
			pending.append_array(item.get_children())
			if item is StaticBody3D:
				bodies += 1
				var body := item as StaticBody3D
				if body.collision_layer != 1 or body.collision_mask != 0:
					bad += 1
	var ok := bodies >= 2 and bad == 0
	return _row("boundary_collision", ok, "Fill and boundary wall trimesh on layer 1 mask 0", "bodies %d bad %d" % [bodies, bad])


func _ground_rays(world: Node) -> Dictionary:
	var space: PhysicsDirectSpaceState3D = world.get_world_3d().direct_space_state
	var hits := 0
	var report: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://world/streets/generated/m03/GROUND_REPORT.json"))
	var samples: Array = report.get("ray_samples", [])
	for sample in samples:
		var origin := Vector3(float(sample["east"]), 3.0, -float(sample["north"]))
		var query := PhysicsRayQueryParameters3D.create(origin, origin + Vector3.DOWN * 6.0)
		query.collision_mask = 1
		var hit: Dictionary = space.intersect_ray(query)
		if not hit.is_empty():
			hits += 1
	var ok := hits == samples.size()
	return _row("ground_rays", ok, "Downward rays over the intersection and two former sky holes hit collision", "hits %d/%d" % [hits, samples.size()])


func _adapter(world: Node) -> Dictionary:
	var facades := world.get_node("Architecture/Facades")
	var dropped: Array[Node] = []
	for child in facades.get_children():
		var node_name := str(child.name)
		if node_name.begins_with("BusinessAsset_"):
			dropped.append(child)
		elif node_name.begins_with("storefront_"):
			child.visible = true
	for node in dropped:
		facades.remove_child(node)
		node.free()
	var script: Script = load("res://world/lower_east_side/storefront_adapter.gd")
	script.call("apply", facades, FIXTURE)
	var lukes := facades.find_child("storefront_lukes", true, false) as Node3D
	var dudleys := facades.find_child("storefront_dudleys", true, false) as Node3D
	var valentina := facades.find_child("storefront_bar_valentina", true, false) as Node3D
	var asset := facades.find_child("BusinessAsset_lukes", true, false) as Node3D
	var slots: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://world/buildings/generated/m02/STOREFRONT_SLOTS.json"))
	var anchor := Vector3.ZERO
	for slot in slots.get("slots", []):
		if String(slot.get("business_id", "")) == "lukes":
			var at: Array = slot["anchor_xyz"]
			anchor = Vector3(float(at[0]), float(at[1]), float(at[2]))
	var placed: bool = asset != null and asset.global_position.distance_to(anchor) < 0.05
	var ok := lukes != null and not lukes.visible and dudleys != null and dudleys.visible and valentina != null and valentina.visible and placed
	var where := asset.global_position if asset != null else Vector3.INF
	return _row("storefront_fixture", ok, "Valid fixture replaces only Luke's interval; missing file and bad anchor keep the generic mesh", "lukes_visible %s dudleys_visible %s valentina_visible %s asset %s anchor %s" % [lukes.visible if lukes else "missing", dudleys.visible if dudleys else "missing", valentina.visible if valentina else "missing", where, anchor])


func _row(test_id: String, ok: bool, expected: String, actual: String) -> Dictionary:
	return {"test_id": test_id, "status": "PASS" if ok else "FAIL", "expected_result": expected, "actual_result": actual}
