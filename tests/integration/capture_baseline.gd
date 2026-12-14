extends SceneTree

## 1280x720 Godot captures of the surveyed block.
## The orange capsule in view 07 is a scale figure created here, not a character.


func _initialize() -> void:
	DisplayServer.window_set_size(Vector2i(1280, 720))
	var output := "res://docs/integration/m03/baseline/screenshots"
	var world := (load("res://world/lower_east_side/broome_orchard.tscn") as PackedScene).instantiate()
	root.add_child(world)
	var camera := Camera3D.new()
	camera.fov = 55.0
	root.add_child(camera)
	camera.current = true
	for _i in 30:
		await process_frame
	var bodies := 0
	var leaked := 0
	var proxies := 0
	var nodes := 0
	var pending: Array[Node] = [world]
	while not pending.is_empty():
		var item: Node = pending.pop_back()
		nodes += 1
		if item is StaticBody3D:
			bodies += 1
			var body := item as StaticBody3D
			var path_s := str(body.get_path())
			var decorative := path_s.contains("Architecture") or path_s.contains("Facades")
			if body.is_in_group(&"m02_collision_proxy"):
				proxies += 1
				if body.collision_layer != 1 or body.collision_mask != 0:
					leaked += 1
			elif decorative:
				leaked += 1
		pending.append_array(item.get_children())
	var facades := world.get_node_or_null("Architecture/Facades")
	var props := world.get_node_or_null("Architecture/Props")
	print("M02_NODES ", nodes, " STATIC_BODIES ", bodies, " DECOR_COLLIDERS ", leaked, " PROXIES ", proxies)
	print("M02_FACADES ", facades != null, " M02_PROPS ", props != null)
	if leaked > 0 or facades == null or props == null:
		quit(1)
		return
	var figure := MeshInstance3D.new()
	var capsule := CapsuleMesh.new()
	capsule.radius = 0.28
	capsule.height = 1.8
	figure.mesh = capsule
	var paint := StandardMaterial3D.new()
	paint.albedo_color = Color(0.85, 0.45, 0.2)
	figure.material_override = paint
	world.add_child(figure)
	figure.visible = false
	var placement: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://world/buildings/generated/m02/PLACEMENT.json"))
	var furniture := Vector3(-8.0, 0.15, 4.0)
	if typeof(placement) == TYPE_DICTIONARY:
		for prop in placement.get("props", []):
			if String(prop.get("asset_id", "")) == "bench" or String(prop.get("asset_id", "")) == "streetlight":
				var at: Array = prop["position_xyz"]
				furniture = Vector3(float(at[0]), float(at[1]), float(at[2]))
				if String(prop.get("asset_id", "")) == "bench":
					break
	var poses: Array = [
		{"id": "01_overhead", "pos": Vector3(0, 220, 0), "look": Vector3(0, 0, 0), "up": Vector3(0, 0, -1), "ortho": 220.0, "fov": 55.0},
		{"id": "02_orchard_north", "pos": Vector3(5.8, 1.65, -18.0), "look": Vector3(-8, 2.5, 22), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "03_orchard_south", "pos": Vector3(-8, 1.65, 28), "look": Vector3(-16, 3, 4), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "04_broome_east", "pos": Vector3(12, 1.65, 6), "look": Vector3(-18, 3, 0), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "05_broome_west", "pos": Vector3(-22, 1.65, -8), "look": Vector3(-4, 3, 2), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "06_corner", "pos": Vector3(-4, 2.2, 8), "look": Vector3(-20, 6, 12), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "07_lukes", "pos": Vector3(-13.3, 1.7, -7.3), "look": Vector3(-16.6, 2.4, 1.0), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "08_orchard_shops", "pos": Vector3(-6.5, 1.7, 14.0), "look": Vector3(-16.0, 2.2, 12.0), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "09_sunday_kallmeyer", "pos": Vector3(-4.0, 1.7, 6.0), "look": Vector3(-14.0, 3.0, 28.0), "up": Vector3.UP, "ortho": 0.0, "fov": 60.0},
		{"id": "11_windows", "pos": Vector3(-12.5, 4.5, -2.0), "look": Vector3(-17.5, 6.5, 2.5), "up": Vector3.UP, "ortho": 0.0, "fov": 40.0},
		{"id": "12_oblique", "pos": Vector3(-2, 16, 18), "look": Vector3(-22, 8, 8), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "13_furniture", "pos": furniture + Vector3(2.4, 1.5, 1.6), "look": furniture + Vector3(0, 0.8, 0), "up": Vector3.UP, "ortho": 0.0, "fov": 45.0},
		{"id": "15_seam", "pos": Vector3(62.0, 1.65, -27.0), "look": Vector3(68.5, 0.15, -33.5), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
		{"id": "16_boundary", "pos": Vector3(96.0, 1.65, 94.0), "look": Vector3(104.0, 0.8, 108.0), "up": Vector3.UP, "ortho": 0.0, "fov": 55.0},
	]
	var written: Array = []
	for pose in poses:
		_apply_free_camera(camera, pose)
		var show_figure: bool = String(pose["id"]) == "07_lukes"
		figure.visible = show_figure
		if show_figure:
			figure.global_position = Vector3(-16.6, 0.9, 1.0)
		for _frame in 4:
			await process_frame
		written.append(_save(output, camera, pose))
	figure.visible = false
	camera.current = false
	var player := (load("res://player/player.tscn") as PackedScene).instantiate() as Player
	world.add_child(player)
	player.place_at(world.get_node("PlayerSpawn").global_transform)
	for _rest in 12:
		await physics_frame
	player.camera_controller.camera.current = true
	var player_camera: Camera3D = player.camera_controller.camera
	for _frame in 4:
		await process_frame
	written.append(_save(output, player_camera, {"id": "10_spawn_player", "fov": player_camera.fov, "ortho": 0.0}))
	player.camera_controller.target_distance_m = 8.0
	player.camera_controller.current_distance_m = 8.0
	player.camera_controller.spring_arm.spring_length = 8.0
	player.camera_controller.pitch_deg = -12.0
	for _frame in 6:
		await process_frame
	written.append(_save(output, player_camera, {"id": "14_wide_player", "fov": player_camera.fov, "ortho": 0.0}))
	var head := ""
	var git_out: Array = []
	if OS.execute("git", ["rev-parse", "--short", "HEAD"], git_out) == 0 and git_out.size() > 0:
		head = String(git_out[0]).strip_edges()
	var record := {
		"renderer": str(ProjectSettings.get_setting("rendering/renderer/rendering_method")),
		"size": [1280, 720],
		"commit": head,
		"note": "I0 baseline before integration asset placement. Same M03-B poses. Owner visual approval is false.",
		"views": written,
	}
	var pose_file := FileAccess.open(output.path_join("poses.json"), FileAccess.WRITE)
	pose_file.store_string(JSON.stringify(record, "  "))
	pose_file.close()
	quit(0)


func _apply_free_camera(camera: Camera3D, pose: Dictionary) -> void:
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
		"projection": "ortho" if camera.projection == Camera3D.PROJECTION_ORTHOGONAL else "perspective",
		"origin": [camera.global_position.x, camera.global_position.y, camera.global_position.z],
		"basis_z": [camera.global_basis.z.x, camera.global_basis.z.y, camera.global_basis.z.z],
	}
