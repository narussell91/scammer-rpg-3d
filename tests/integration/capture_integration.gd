extends SceneTree

## Windowed captures of the integrated block. Headless has no framebuffer.


func _initialize() -> void:
	DisplayServer.window_set_size(Vector2i(1280, 720))
	var output := "res://docs/integration/m03/screenshots"
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(output))
	var world := (load("res://world/lower_east_side/broome_orchard.tscn") as PackedScene).instantiate()
	root.add_child(world)
	var camera := Camera3D.new()
	camera.fov = 50.0
	root.add_child(camera)
	camera.current = true
	for _i in 40:
		await process_frame
	var slots: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://world/buildings/generated/m02/STOREFRONT_SLOTS.json"))
	var poses: Array = [
		{"id": "01_overhead", "pos": Vector3(0, 220, 0), "look": Vector3(0, 0, 0), "up": Vector3(0, 0, -1), "ortho": 220.0, "fov": 50.0},
		{"id": "02_orchard_north", "pos": Vector3(5.8, 1.65, -18.0), "look": Vector3(-8, 2.5, 22), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "03_orchard_south", "pos": Vector3(-8, 1.65, 28), "look": Vector3(-16, 3, 4), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "04_broome_east", "pos": Vector3(12, 1.65, 6), "look": Vector3(-18, 3, 0), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "05_broome_west", "pos": Vector3(-22, 1.65, -8), "look": Vector3(-4, 3, 2), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "06_corner", "pos": Vector3(-4, 2.2, 8), "look": Vector3(-20, 6, 12), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "15_boundary", "pos": Vector3(96.0, 1.65, 94.0), "look": Vector3(104.0, 0.8, 108.0), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
	]
	for slot in slots.get("slots", []):
		var id := String(slot["business_id"])
		var anchor: Array = slot["anchor_xyz"]
		var yaw := float(slot["yaw_y"])
		var origin := Vector3(float(anchor[0]), float(anchor[1]), float(anchor[2]))
		var forward := Vector3(sin(yaw), 0.0, cos(yaw))
		var side := Vector3(cos(yaw), 0.0, -sin(yaw))
		var look := origin + Vector3(0, 1.8, 0)
		poses.append({
			"id": "shop_%s_front" % id,
			"pos": origin + forward * 8.0 + Vector3(0, 1.6, 0),
			"look": look,
			"up": Vector3.UP,
			"ortho": 0.0,
			"fov": 42.0,
		})
		poses.append({
			"id": "shop_%s_oblique" % id,
			"pos": origin + forward * 7.0 + side * 4.5 + Vector3(0, 1.7, 0),
			"look": look,
			"up": Vector3.UP,
			"ortho": 0.0,
			"fov": 42.0,
		})
	var urban: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://world/buildings/generated/m03/URBAN_PLACEMENT.json"))
	for row in urban.get("instances", []):
		var asset := String(row["asset_id"])
		if asset not in ["orchard_broome_sign", "intercom_6", "sedan", "street_tree_a", "trash_bag_cluster"]:
			continue
		var at: Array = row["position_xyz"]
		var p := Vector3(float(at[0]), float(at[1]), float(at[2]))
		var yaw := float(row["rotation_y"])
		var forward := Vector3(sin(yaw), 0.0, cos(yaw))
		var look_y := 2.8 if asset == "orchard_broome_sign" else (1.2 if asset != "intercom_6" else 1.35)
		var dist := 6.5 if asset == "orchard_broome_sign" else (2.4 if asset == "intercom_6" else 4.5)
		poses.append({
			"id": "prop_%s" % asset,
			"pos": p + forward * dist + Vector3(0, 1.55, 0),
			"look": p + Vector3(0, look_y, 0),
			"up": Vector3.UP,
			"ortho": 0.0,
			"fov": 40.0,
		})
	for row in urban.get("decals", []):
		if String(row.get("mount", "")) != "wall":
			continue
		var at: Array = row["position_xyz"]
		var n: Array = row["normal_xyz"]
		var p := Vector3(float(at[0]), float(at[1]), float(at[2]))
		var normal := Vector3(float(n[0]), 0.0, float(n[2])).normalized()
		poses.append({
			"id": "decal_%s" % String(row["asset_id"]),
			"pos": p + normal * 2.2 + Vector3(0, 0.2, 0),
			"look": p,
			"up": Vector3.UP,
			"ortho": 0.0,
			"fov": 35.0,
		})
		break
	var written: Array = []
	for pose in poses:
		_apply(camera, pose)
		for _frame in 6:
			await process_frame
		written.append(_save(output, camera, pose))
	var player := (load("res://player/player.tscn") as PackedScene).instantiate() as Player
	world.add_child(player)
	player.place_at(world.get_node("PlayerSpawn").global_transform)
	for _rest in 20:
		await physics_frame
	player.camera_controller.camera.current = true
	for _frame in 6:
		await process_frame
	written.append(_save(output, player.camera_controller.camera, {"id": "10_spawn_player", "fov": player.camera_controller.camera.fov, "ortho": 0.0}))
	var record := {"renderer": str(ProjectSettings.get_setting("rendering/renderer/rendering_method")), "size": [1280, 720], "owner_visual_approval": false, "views": written}
	var pose_file := FileAccess.open(output.path_join("poses.json"), FileAccess.WRITE)
	pose_file.store_string(JSON.stringify(record, "  "))
	pose_file.close()
	print("CAPTURE_DONE ", written.size())
	quit(0)


func _apply(camera: Camera3D, pose: Dictionary) -> void:
	camera.current = true
	if float(pose["ortho"]) > 0.0:
		camera.projection = Camera3D.PROJECTION_ORTHOGONAL
		camera.size = float(pose["ortho"])
	else:
		camera.projection = Camera3D.PROJECTION_PERSPECTIVE
		camera.fov = float(pose["fov"])
	camera.global_position = pose["pos"]
	camera.look_at(pose["look"], pose["up"])


func _save(output: String, camera: Camera3D, pose: Dictionary) -> Dictionary:
	var image := root.get_viewport().get_texture().get_image()
	var path := output.path_join(String(pose["id"]) + "_godot.png")
	var err := image.save_png(path)
	print("WROTE ", path, " ", image.get_width(), "x", image.get_height(), " err ", err)
	return {
		"id": pose["id"],
		"path": path,
		"width": image.get_width(),
		"height": image.get_height(),
		"fov": camera.fov,
		"origin": [camera.global_position.x, camera.global_position.y, camera.global_position.z],
	}
