extends SceneTree

## Headless navigation check. The probe is a test body, not a player character.


func _initialize():
	var report_path := "res://docs/world/runtime_validation.json"
	var args := OS.get_cmdline_user_args()
	if args.size() > 0:
		report_path = args[0]
	var world := (load("res://world/lower_east_side/broome_orchard.tscn") as PackedScene).instantiate()
	root.add_child(world)
	await process_frame
	for _i in 5:
		await physics_frame
	var probes: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://world/geography/normalized/navigation_probes.json"))
	var spawn: Marker3D = world.get_node("PlayerSpawn")
	var results := []
	results.append(_check_scene(world, spawn))
	var origin_hit := _ray(world, Vector3(0, 30, 0), Vector3(0, -5, 0))
	var spawn_hit := _ray(world, spawn.global_position + Vector3(0, 3, 0), spawn.global_position + Vector3(0, -3, 0))
	var origin_y: float = origin_hit.get("position", Vector3(0, -99, 0)).y
	var spawn_y: float = spawn_hit.get("position", Vector3(0, -99, 0)).y
	var rays_ok: bool = not origin_hit.is_empty() and not spawn_hit.is_empty() and origin_y > -0.5 and spawn_y > -0.05 and spawn_y < 0.4
	results.append({
		"test_id": "ground_rays",
		"status": "PASS" if rays_ok else "FAIL",
		"method": "Physics ray down at the intersection origin and at PlayerSpawn",
		"expected_result": "Both rays hit walkable collision near y=0 or the sidewalk.",
		"actual_result": "origin_y %.3f spawn_y %.3f" % [origin_y, spawn_y],
		"evidence": "docs/world/runtime_validation.json",
		"limitations": "Rays do not prove every sidewalk polygon is closed.",
	})
	var body := _make_probe()
	world.add_child(body)
	body.global_position = spawn.global_position
	await physics_frame
	body.drop(2.0)
	var guard := 0
	while body.falling and guard < 400:
		await physics_frame
		guard += 1
	var rested: Vector3 = body.global_position
	var ground_hit = _ray(body, rested + Vector3(0, 2, 0), rested + Vector3(0, -3, 0))
	results.append({
		"test_id": "spawn_rest",
		"status": "PASS" if rested.y > -0.5 and rested.y < 1.2 and not ground_hit.is_empty() else "FAIL",
		"method": "CharacterBody3D capsule, radius 0.3 m, height 1.8 m, origin at the feet, gravity 2 s",
		"expected_result": "Probe rests on walkable ground near the spawn height.",
		"actual_result": "position %s ground_hit %s" % [rested, not ground_hit.is_empty()],
		"evidence": "docs/world/runtime_validation.json",
		"limitations": "Headless physics. Not an interactive playtest.",
	})
	var moved_ok := true
	var move_notes := []
	for target_info in probes["road_targets"]:
		var target := Vector3(target_info["position"][0], target_info["position"][1], target_info["position"][2])
		body.global_position = spawn.global_position
		body.velocity = Vector3.ZERO
		body.go(target, 14.0)
		guard = 0
		while body.active and guard < 1200:
			await physics_frame
			guard += 1
		var travelled: float = Vector2(body.global_position.x, body.global_position.z).distance_to(Vector2(spawn.global_position.x, spawn.global_position.z))
		var remaining: float = Vector2(body.global_position.x, body.global_position.z).distance_to(Vector2(target.x, target.z))
		var on_ground: bool = body.global_position.y > -0.2 and body.global_position.y < 1.5
		var ok: bool = on_ground and (body.arrived or remaining < 2.5)
		if not ok:
			moved_ok = false
		move_notes.append("%s travelled %.1f remaining %.1f y %.2f arrived %s" % [target_info["id"], travelled, remaining, body.global_position.y, body.arrived])
	results.append({
		"test_id": "street_crossing",
		"status": "PASS" if moved_ok else "FAIL",
		"method": "Walk the probe from PlayerSpawn toward a point on each street arm",
		"expected_result": "The probe can leave the sidewalk and travel along each street.",
		"actual_result": " | ".join(move_notes),
		"evidence": "docs/world/runtime_validation.json",
		"limitations": "Fixed 2.4 m/s for up to 14 s. Does not visit every sidewalk.",
	})
	var inside := Vector3(probes["inside_lukes"][0], 1.0, probes["inside_lukes"][2])
	var entrance := Vector3(probes["lukes_entrance"][0], probes["lukes_entrance"][1], probes["lukes_entrance"][2])
	body.global_position = entrance
	body.velocity = Vector3.ZERO
	body.go(inside, 6.0)
	guard = 0
	while body.active and guard < 600:
		await physics_frame
		guard += 1
	var blocked_distance: float = Vector2(body.global_position.x, body.global_position.z).distance_to(Vector2(inside.x, inside.z))
	var chest_from := body.global_position + Vector3(0, 1.0, 0)
	var wall_hit = _ray(body, chest_from, inside)
	var blocked: bool = blocked_distance > 2.0 and not wall_hit.is_empty()
	results.append({
		"test_id": "building_collision",
		"status": "PASS" if blocked else "FAIL",
		"method": "Walk from the Luke's entrance marker toward a point inside that footprint",
		"expected_result": "The probe is stopped by the wall and a chest-height ray hits collision.",
		"actual_result": "remaining %.2f m, ray_hit %s" % [blocked_distance, not wall_hit.is_empty()],
		"evidence": "docs/world/runtime_validation.json",
		"limitations": "One building, the corner footprint that contains Luke's.",
	})
	var payload := {"results": results}
	var text := JSON.stringify(payload, "\t")
	if report_path.begins_with("res://"):
		var file := FileAccess.open(report_path, FileAccess.WRITE)
		file.store_string(text)
	else:
		var file := FileAccess.open(report_path, FileAccess.WRITE)
		file.store_string(text)
	var failed := false
	for item in results:
		if item["status"] != "PASS":
			failed = true
		print(item["test_id"], item["status"], item["actual_result"])
	quit(1 if failed else 0)


func _check_scene(world: Node, spawn: Marker3D) -> Dictionary:
	var direct := false
	for child in world.get_children():
		if child == spawn and child is Marker3D:
			direct = true
	var entrance_count := world.get_node("Entrances").get_child_count()
	return {
		"test_id": "scene_contract",
		"status": "PASS" if world is Node3D and direct and entrance_count > 0 else "FAIL",
		"method": "Instantiate broome_orchard.tscn and inspect the node tree",
		"expected_result": "Root is Node3D, PlayerSpawn is a direct Marker3D, entrances exist.",
		"actual_result": "root %s direct_spawn %s entrances %s" % [world.get_class(), direct, entrance_count],
		"evidence": "world/lower_east_side/broome_orchard.tscn",
		"limitations": "Does not judge visual quality.",
	}


func _make_probe() -> CharacterBody3D:
	var body := CharacterBody3D.new()
	body.set_script(load("res://tests/world/probe.gd"))
	body.collision_layer = 2
	body.collision_mask = 1
	body.floor_snap_length = 0.4
	body.safe_margin = 0.04
	var shape := CollisionShape3D.new()
	var capsule := CapsuleShape3D.new()
	capsule.radius = 0.3
	capsule.height = 1.8
	shape.shape = capsule
	shape.position = Vector3(0, 0.9, 0)
	body.add_child(shape)
	return body


func _ray(body: Node3D, from: Vector3, to: Vector3) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(from, to)
	query.collision_mask = 1
	return body.get_world_3d().direct_space_state.intersect_ray(query)
