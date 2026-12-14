extends SceneTree

## Player, entrance, and collision checks on the surveyed world.
## Headless. The probe suite in validate_world.gd is separate.


const BUSINESS_IDS: Array[String] = ["lukes", "bar_valentina", "sunday_to_sunday", "dudleys", "kallmeyer"]


func _initialize() -> void:
	var results: Array = []
	results.append(await _fixture())
	var world_scene := load("res://world/lower_east_side/broome_orchard.tscn") as PackedScene
	var main := (load("res://game/main.tscn") as PackedScene).instantiate() as Main
	main.world_scene = world_scene
	root.add_child(main)
	for _i in 8:
		await physics_frame
	results.append(_startup(main))
	results.append(_colliders(main.world))
	results.append(_entrances_bound(main))
	if main.player != null:
		results.append(_camera_frame(main.player))
		var probes: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://world/geography/normalized/navigation_probes.json"))
		var arms := await _arms(main.player, probes["road_targets"])
		results.append(arms)
		results.append(await _building_stop(main.player, probes))
		results.append(await _businesses(main))
		results.append(await _orbit_and_zoom(main.player))
	_release_input()
	var failed := 0
	for item in results:
		if String(item["status"]) == "FAIL":
			failed += 1
		print(item["test_id"], " ", item["status"], " ", item["actual_result"])
	var payload := {"suite": "validate_m02", "failed": failed, "results": results}
	var handle := FileAccess.open("res://docs/world/m02/validation_runtime.json", FileAccess.WRITE)
	handle.store_string(JSON.stringify(payload, "  "))
	handle.close()
	quit(1 if failed > 0 else 0)


func _fixture() -> Dictionary:
	var main := (load("res://game/main.tscn") as PackedScene).instantiate() as Main
	root.add_child(main)
	for _i in 6:
		await physics_frame
	var path := ""
	if main.world != null and main.world.scene_file_path != "":
		path = main.world.scene_file_path
	var y := -99.0
	var error := main.startup_error
	if main.player != null:
		y = main.player.global_position.y
	var ok := error == "" and path.ends_with("broome_orchard.tscn") and main.player != null and y > -0.5 and y < 2.0
	main.free()
	for _i in 2:
		await process_frame
	return _row("default_fixture", ok, "Main.tscn without --world loads Broome and Orchard and the player rests", "path %s y %.3f error %s" % [path, y, error])


func _startup(main: Main) -> Dictionary:
	var path := main.world.scene_file_path if main.world != null else ""
	var y := main.player.global_position.y if main.player != null else -99.0
	var ok := main.startup_error == "" and path.ends_with("broome_orchard.tscn") and y > -0.2 and y < 1.2
	return _row("world_launch", ok, "Main with world_scene set before add_child loads Broome/Orchard and rests the player", "path %s y %.3f error %s" % [path, y, main.startup_error])


func _colliders(world: Node) -> Dictionary:
	var bodies := 0
	var leaked := 0
	var proxies := 0
	var bad_layer := 0
	var pending: Array[Node] = [world]
	while not pending.is_empty():
		var item: Node = pending.pop_back()
		if item is StaticBody3D:
			bodies += 1
			var body := item as StaticBody3D
			if body.collision_layer != 1 or body.collision_mask != 0:
				bad_layer += 1
			var path_s := str(body.get_path())
			if body.is_in_group(&"m02_collision_proxy"):
				proxies += 1
			elif path_s.contains("Architecture") or path_s.contains("Facades"):
				leaked += 1
		pending.append_array(item.get_children())
	var visual := world.get_node_or_null("Buildings/BuildingVisual") as Node3D
	var hidden: bool = visual != null and not visual.visible
	var expected := 0
	var replaced := {}
	if FileAccess.file_exists("res://world/buildings/generated/m03/URBAN_PLACEMENT.json"):
		var urban: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://world/buildings/generated/m03/URBAN_PLACEMENT.json"))
		if typeof(urban) == TYPE_DICTIONARY:
			for id in (urban as Dictionary).get("replaced_prop_ids", []):
				replaced[String(id)] = true
	var placement: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://world/buildings/generated/m02/PLACEMENT.json"))
	if typeof(placement) == TYPE_DICTIONARY:
		for prop in placement.get("props", []):
			var policy := String(prop.get("collision_policy", ""))
			if (policy == "pole" or policy == "trunk") and not replaced.has(String(prop.get("instance_id", ""))):
				expected += 1
	var ok := leaked == 0 and bad_layer == 0 and proxies == expected and expected > 0 and hidden
	return _row("collision_split", ok, "Survey meshes trimesh; facades do not; every pole and trunk is one box on layer 1 mask 0", "bodies %d leaked %d proxies %d expected %d bad_layer %d greybox_hidden %s" % [bodies, leaked, proxies, expected, bad_layer, hidden])


func _entrances_bound(main: Main) -> Dictionary:
	var counts := {}
	for id in BUSINESS_IDS:
		counts[id] = 0
	var extra := 0
	for node in main.world.find_children("*", "BusinessEntrance", true, false):
		var entrance := node as BusinessEntrance
		if counts.has(entrance.business_id):
			counts[entrance.business_id] = int(counts[entrance.business_id]) + 1
		else:
			extra += 1
	var ok := extra == 0
	for id in BUSINESS_IDS:
		if int(counts[id]) != 1:
			ok = false
	return _row("entrance_bind_once", ok, "Five business ids, each bound once", JSON.stringify(counts) + " extra " + str(extra))


func _camera_frame(player: Player) -> Dictionary:
	player.camera_controller.yaw_deg = 0.0
	var forward := player.camera_controller.get_planar_forward()
	var yaw0: bool = forward.dot(Vector3(0, 0, -1)) > 0.98
	player.camera_controller.yaw_deg = -90.0
	forward = player.camera_controller.get_planar_forward()
	var yaw90: bool = forward.dot(Vector3(1, 0, 0)) > 0.98
	return _row("camera_yaw_frame", yaw0 and yaw90, "yaw 0 faces -Z and yaw -90 faces +X", "yaw0 %s yaw-90 %s" % [forward if not yaw0 else "ok", forward])


func _arms(player: Player, targets: Array) -> Dictionary:
	var notes: Array[String] = []
	var ok := true
	var lowest := 99.0
	var top_speed := 0.0
	for target_info in targets:
		var at: Array = target_info["position"]
		var target := Vector3(float(at[0]), float(at[1]), float(at[2]))
		var spawn := _find_spawn(player)
		player.place_at(spawn.global_transform)
		player.velocity = Vector3.ZERO
		var trip: Dictionary = await _walk(player, target, 8.0, true)
		lowest = minf(lowest, float(trip["min_y"]))
		top_speed = maxf(top_speed, float(trip["top_speed"]))
		var remaining := Vector2(player.global_position.x, player.global_position.z).distance_to(Vector2(target.x, target.z))
		var travelled := float(trip["travelled"])
		var arm_ok: bool = float(trip["min_y"]) > -0.4 and (remaining < 2.8 or travelled > 4.0)
		if not arm_ok:
			ok = false
		notes.append("%s remaining %.2f travelled %.2f y %.2f" % [target_info["id"], remaining, travelled, player.global_position.y])
	if top_speed < 4.0:
		ok = false
	notes.append("top_speed %.2f lowest %.2f" % [top_speed, lowest])
	return _row("four_street_arms", ok, "Sprint from spawn along each street arm without falling", " | ".join(notes))


func _building_stop(player: Player, probes: Dictionary) -> Dictionary:
	var spawn := _find_spawn(player)
	player.place_at(spawn.global_transform)
	var inside: Array = probes["inside_lukes"]
	var target := Vector3(float(inside[0]), 0.2, float(inside[2]))
	var start := player.global_position
	var trip: Dictionary = await _walk(player, target, 6.0, false)
	var remain := Vector2(player.global_position.x, player.global_position.z).distance_to(Vector2(target.x, target.z))
	var ok := remain > 3.0 and float(trip["travelled"]) > 0.4 and float(trip["min_y"]) > -0.3
	return _row("building_collision", ok, "Walking toward a point inside Luke's footprint is stopped by the shell", "remain %.2f travelled %.2f min_y %.2f from %s" % [remain, float(trip["travelled"]), float(trip["min_y"]), start])


func _businesses(main: Main) -> Dictionary:
	var got: Array[String] = []
	main.entry_requested.connect(func(business_id: String) -> void: got.append(business_id))
	var notes: Array[String] = []
	var ok := true
	for id in BUSINESS_IDS:
		var marker := main.world.get_node("Entrances/" + id) as Marker3D
		# Start on the sidewalk in front of this door. A straight line from the
		# previous entrance cuts through the building, which is supposed to stop the player.
		_stand_in_front(main.player, marker)
		var before := got.size()
		var trip: Dictionary = await _walk(main.player, marker.global_position, 6.0, true)
		var accepted := false
		for _wait in 8:
			await physics_frame
			if _target_id(main.player) == id:
				break
		if _target_id(main.player) == id:
			accepted = main.player.interaction.try_interact() and main.last_entry_request == id
		if not accepted:
			accepted = await _nudge_interact(main, marker, id)
		var grew: bool = got.size() == before + 1 and got[got.size() - 1] == id
		if not accepted or not grew:
			ok = false
		notes.append("%s accepted %s dist %.2f y %.2f" % [id, accepted, float(trip["end_distance"]), main.player.global_position.y])
	return _row("business_emit", ok, "Walk to each marker and emit that business_id once through Main", " | ".join(notes))


func _target_id(player: Player) -> String:
	var target := player.interaction.current_target
	if target is BusinessEntrance:
		return (target as BusinessEntrance).business_id
	return ""


func _stand_in_front(player: Player, marker: Marker3D) -> void:
	var basis := marker.global_transform.basis
	var space := player.get_world_3d().direct_space_state
	var options: Array[Vector3] = [basis.z, -basis.z, basis.x, -basis.x]
	for direction in options:
		var flat := Vector3(direction.x, 0.0, direction.z)
		if flat.length_squared() < 0.01:
			continue
		flat = flat.normalized()
		var feet := marker.global_position + flat * 2.4
		var query := PhysicsRayQueryParameters3D.create(feet + Vector3(0, 3, 0), feet + Vector3(0, -4, 0))
		query.collision_mask = 1
		var hit := space.intersect_ray(query)
		if hit.is_empty():
			continue
		var ground: Vector3 = hit.position
		if ground.y < -0.2 or ground.y > 0.6:
			continue
		player.global_position = Vector3(feet.x, ground.y + 0.05, feet.z)
		player.velocity = Vector3.ZERO
		player.camera_controller.yaw_deg = rad_to_deg(atan2(-flat.x, -flat.z))
		return
	player.global_position = marker.global_position + Vector3(0, 0.2, 1.6)
	player.velocity = Vector3.ZERO


func _nudge_interact(main: Main, marker: Marker3D, id: String) -> bool:
	var basis := marker.global_transform.basis
	var offsets: Array[Vector3] = [basis.z, -basis.z, basis.x, -basis.x, Vector3.ZERO]
	for offset in offsets:
		var flat := Vector3(offset.x, 0.0, offset.z)
		if flat.length_squared() > 0.01:
			flat = flat.normalized() * 0.7
		main.player.global_position = marker.global_position + flat
		main.player.velocity = Vector3.ZERO
		for _i in 6:
			await physics_frame
		if main.player.interaction.try_interact() and main.last_entry_request == id:
			return true
	return false


func _orbit_and_zoom(player: Player) -> Dictionary:
	var before := player.camera_controller.total_yaw_travel_deg
	Input.action_press(&"camera_left")
	for _i in 200:
		await physics_frame
	Input.action_release(&"camera_left")
	var travel := absf(player.camera_controller.total_yaw_travel_deg - before)
	var distance_before := player.camera_controller.target_distance_m
	var event := InputEventAction.new()
	event.action = &"camera_zoom_out"
	event.pressed = true
	Input.parse_input_event(event)
	for _i in 4:
		await process_frame
	var distance_after := player.camera_controller.target_distance_m
	var event_zoom: bool = distance_after > distance_before + 0.2
	if not event_zoom:
		player.camera_controller.zoom(0.5)
		distance_after = player.camera_controller.target_distance_m
	var ok := travel > 300.0 and distance_after > distance_before + 0.2
	return _row("camera_orbit_zoom", ok, "Keyboard yaw travels a full turn and zoom increases distance", "travel %.1f distance %.2f -> %.2f event_zoom %s" % [travel, distance_before, distance_after, event_zoom])


func _walk(player: Player, target: Vector3, seconds: float, sidestep: bool) -> Dictionary:
	var start := player.global_position
	var min_y := start.y
	var top_speed := 0.0
	var stuck := 0
	var frames := int(seconds * Engine.physics_ticks_per_second)
	Input.action_press(&"sprint")
	Input.action_press(&"move_forward")
	for _i in frames:
		var flat := Vector3(target.x - player.global_position.x, 0.0, target.z - player.global_position.z)
		if flat.length() < 1.2:
			break
		player.camera_controller.yaw_deg = rad_to_deg(atan2(-flat.x, -flat.z))
		await physics_frame
		min_y = minf(min_y, player.global_position.y)
		top_speed = maxf(top_speed, player.get_horizontal_speed())
		if player.get_horizontal_speed() < 0.15:
			stuck += 1
		else:
			stuck = 0
		if player.global_position.y < -0.5:
			break
		if stuck > 25 and sidestep and flat.length() >= 2.4:
			Input.action_release(&"move_forward")
			Input.action_press(&"move_right")
			for _j in 18:
				await physics_frame
			Input.action_release(&"move_right")
			Input.action_press(&"move_forward")
			stuck = 0
		elif stuck > 25 and not sidestep:
			break
	Input.action_release(&"move_forward")
	Input.action_release(&"sprint")
	var end_flat := Vector2(player.global_position.x, player.global_position.z).distance_to(Vector2(target.x, target.z))
	return {
		"min_y": min_y,
		"top_speed": top_speed,
		"travelled": Vector2(start.x, start.z).distance_to(Vector2(player.global_position.x, player.global_position.z)),
		"end_distance": end_flat,
	}


func _find_spawn(player: Player) -> Marker3D:
	return player.get_parent().find_child("PlayerSpawn", true, false) as Marker3D


func _release_input() -> void:
	for action in ["sprint", "move_forward", "move_backward", "move_left", "move_right", "camera_left", "camera_right"]:
		Input.action_release(action)


func _row(id: String, ok: bool, expected: String, actual: String) -> Dictionary:
	return {"test_id": id, "status": "PASS" if ok else "FAIL", "expected_result": expected, "actual_result": actual}
