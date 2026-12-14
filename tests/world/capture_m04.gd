extends SceneTree

## Matched 1280x720 captures for the M04 hero review.
## Headless has no framebuffer. Optional user arg: --light=neutral|warm|hazy
## Optional user arg: --out=res://docs/m04/evidence/before


func _initialize() -> void:
	DisplayServer.window_set_size(Vector2i(1280, 720))
	var output := "res://docs/m04/evidence/before"
	var light := ""
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--out="):
			output = arg.trim_prefix("--out=")
		elif arg.begins_with("--light="):
			light = arg.trim_prefix("--light=")
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(output))
	var world := (load("res://world/lower_east_side/broome_orchard.tscn") as PackedScene).instantiate()
	root.add_child(world)
	if light != "":
		_apply_light(world, light)
	var camera := Camera3D.new()
	camera.fov = 50.0
	root.add_child(camera)
	camera.current = true
	for _i in 40:
		await process_frame
	var poses := _poses()
	var written: Array = []
	for pose in poses:
		_apply(camera, pose)
		for _frame in 6:
			await process_frame
		written.append(_save(output, camera, pose))
	var player := (load("res://player/player.tscn") as PackedScene).instantiate()
	world.add_child(player)
	player.place_at(world.get_node("PlayerSpawn").global_transform)
	for _rest in 20:
		await physics_frame
	player.camera_controller.camera.current = true
	for _frame in 6:
		await process_frame
	written.append(_save(output, player.camera_controller.camera, {"id": "10_spawn_player", "fov": player.camera_controller.camera.fov, "ortho": 0.0}))
	# Gameplay camera on the Broome sidewalk, looking toward Luke's frontage.
	var approach: Transform3D = (world.get_node("PlayerSpawn") as Node3D).global_transform
	approach.origin = Vector3(-10.4, 0.15, 3.6)
	player.place_at(approach)
	player.camera_controller.target_distance_m = 6.5
	player.camera_controller.current_distance_m = 6.5
	player.camera_controller.spring_arm.spring_length = 6.5
	player.camera_controller.pitch_deg = -8.0
	for _rest in 16:
		await physics_frame
	for _frame in 6:
		await process_frame
	written.append(_save(output, player.camera_controller.camera, {"id": "hero_player_approach", "fov": player.camera_controller.camera.fov, "ortho": 0.0}))
	var record := {
		"renderer": str(ProjectSettings.get_setting("rendering/renderer/rendering_method")),
		"size": [1280, 720],
		"light": light if light != "" else "scene_default",
		"owner_visual_approval": false,
		"views": written,
	}
	var pose_file := FileAccess.open(output.path_join("poses.json"), FileAccess.WRITE)
	pose_file.store_string(JSON.stringify(record, "  "))
	pose_file.close()
	print("CAPTURE_DONE ", written.size(), " ", output)
	quit(0)


func _poses() -> Array:
	var slots: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://world/buildings/generated/m02/STOREFRONT_SLOTS.json"))
	var poses: Array = [
		{"id": "01_overhead", "pos": Vector3(0, 220, 0), "look": Vector3(0, 0, 0), "up": Vector3(0, 0, -1), "ortho": 220.0, "fov": 50.0},
		{"id": "02_orchard_north", "pos": Vector3(5.8, 1.65, -18.0), "look": Vector3(-8, 2.5, 22), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "03_orchard_south", "pos": Vector3(-8, 1.65, 28), "look": Vector3(-16, 3, 4), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "04_broome_east", "pos": Vector3(12, 1.65, 6), "look": Vector3(-18, 3, 0), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "05_broome_west", "pos": Vector3(-22, 1.65, -8), "look": Vector3(-4, 3, 2), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "06_corner", "pos": Vector3(-4, 2.2, 8), "look": Vector3(-20, 6, 12), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "15_boundary", "pos": Vector3(96.0, 1.65, 94.0), "look": Vector3(104.0, 0.8, 108.0), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "hero_corner", "pos": Vector3(-2.2, 1.7, 6.4), "look": Vector3(-14.5, 4.2, 10.5), "up": Vector3.UP, "ortho": 0.0, "fov": 50.0},
		{"id": "hero_orchard", "pos": Vector3(2.4, 1.62, -6.5), "look": Vector3(-12.0, 3.2, 16.0), "up": Vector3.UP, "ortho": 0.0, "fov": 48.0},
		{"id": "hero_broome", "pos": Vector3(-6.5, 1.62, -2.2), "look": Vector3(-16.5, 2.8, 2.4), "up": Vector3.UP, "ortho": 0.0, "fov": 46.0},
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
		if asset not in ["orchard_broome_sign", "intercom_6", "sedan", "taxi", "street_tree_a", "trash_bag_cluster"]:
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
	return poses


func _apply_light(world: Node, preset: String) -> void:
	var env_node := world.get_node("Environment/WorldEnvironment") as WorldEnvironment
	var sun := world.get_node("Environment/Sun") as DirectionalLight3D
	var env := Environment.new()
	var sky_mat := ProceduralSkyMaterial.new()
	var sky := Sky.new()
	env.background_mode = Environment.BG_SKY
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.fog_enabled = true
	env.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	env.fog_aerial_perspective = 0.35
	if preset == "neutral":
		sky_mat.sky_top_color = Color(0.62, 0.66, 0.70)
		sky_mat.sky_horizon_color = Color(0.74, 0.75, 0.74)
		sky_mat.ground_horizon_color = Color(0.55, 0.54, 0.52)
		sky_mat.ground_bottom_color = Color(0.32, 0.32, 0.31)
		env.ambient_light_color = Color(0.72, 0.74, 0.76)
		env.ambient_light_energy = 0.55
		env.fog_density = 0.008
		env.fog_light_color = Color(0.74, 0.75, 0.74)
		sun.light_color = Color(0.90, 0.90, 0.88)
		sun.light_energy = 0.85
		sun.rotation_degrees = Vector3(-58, 20, 0)
	elif preset == "warm":
		sky_mat.sky_top_color = Color(0.55, 0.64, 0.78)
		sky_mat.sky_horizon_color = Color(0.86, 0.74, 0.58)
		sky_mat.ground_horizon_color = Color(0.62, 0.50, 0.40)
		sky_mat.ground_bottom_color = Color(0.28, 0.24, 0.20)
		env.ambient_light_color = Color(0.78, 0.70, 0.60)
		env.ambient_light_energy = 0.42
		env.fog_density = 0.006
		env.fog_light_color = Color(0.86, 0.74, 0.58)
		sun.light_color = Color(0.93, 0.78, 0.58)
		sun.light_energy = 1.25
		sun.rotation_degrees = Vector3(-28, 48, 0)
	else:
		# muted hazy daylight
		sky_mat.sky_top_color = Color(0.58, 0.66, 0.74)
		sky_mat.sky_horizon_color = Color(0.76, 0.74, 0.68)
		sky_mat.ground_horizon_color = Color(0.58, 0.55, 0.50)
		sky_mat.ground_bottom_color = Color(0.30, 0.29, 0.27)
		sky_mat.sun_angle_max = 22.0
		env.ambient_light_color = Color(0.70, 0.72, 0.74)
		env.ambient_light_energy = 0.48
		env.fog_density = 0.012
		env.fog_light_color = Color(0.73, 0.74, 0.72)
		env.fog_aerial_perspective = 0.55
		sun.light_color = Color(0.894, 0.769, 0.600)
		sun.light_energy = 1.05
		sun.rotation_degrees = Vector3(-36, 42, 0)
	sky.sky_material = sky_mat
	env.sky = sky
	env_node.environment = env
	sun.shadow_enabled = true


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
