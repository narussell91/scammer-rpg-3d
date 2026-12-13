extends SceneTree

## Runtime screenshots. The capsule and sphere exist only in this capture.


func _initialize():
	var output_dir := "res://docs/world/screenshots"
	var args := OS.get_cmdline_user_args()
	if args.size() > 0:
		output_dir = args[0]
	DisplayServer.window_set_size(Vector2i(1280, 720))
	var world := (load("res://world/lower_east_side/broome_orchard.tscn") as PackedScene).instantiate()
	root.add_child(world)
	var camera := Camera3D.new()
	root.add_child(camera)
	camera.current = true
	var poses: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://world/geography/normalized/capture_poses.json"))
	var probes: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://world/geography/normalized/navigation_probes.json"))
	var figure := _figure(probes["lukes_entrance"])
	var marker := _marker(probes["spawn"])
	world.add_child(figure)
	world.add_child(marker)
	figure.visible = false
	marker.visible = false
	for _i in 8:
		await process_frame
	var node_count := 0
	var body_count := 0
	var pending: Array = [world]
	while not pending.is_empty():
		var item: Node = pending.pop_back()
		node_count += 1
		if item is StaticBody3D:
			body_count += 1
		pending.append_array(item.get_children())
	print("RUNTIME_NODES ", node_count, " STATIC_BODIES ", body_count)
	for pose in poses["poses"]:
		var position := Vector3(pose["position"][0], pose["position"][1], pose["position"][2])
		var look := Vector3(pose["look_at"][0], pose["look_at"][1], pose["look_at"][2])
		var up := Vector3(pose["up"][0], pose["up"][1], pose["up"][2])
		if pose["projection"] == "orthogonal":
			camera.projection = Camera3D.PROJECTION_ORTHOGONAL
			camera.size = float(pose["ortho_size"])
		else:
			camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			camera.fov = 55.0
		camera.global_position = position
		camera.look_at(look, up)
		figure.visible = pose["id"] == "v08_lukes"
		marker.visible = pose["id"] == "v09_spawn"
		for _frame in 4:
			await process_frame
		var image := root.get_viewport().get_texture().get_image()
		var path := output_dir.path_join(pose["id"] + "_godot.png")
		image.save_png(path)
		print("WROTE ", path, " ", image.get_width(), "x", image.get_height())
	quit(0)


func _figure(entrance: Array) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	var capsule := CapsuleMesh.new()
	capsule.radius = 0.25
	capsule.height = 1.8
	node.mesh = capsule
	node.position = Vector3(entrance[0], entrance[1] + 0.9, entrance[2])
	var material := StandardMaterial3D.new()
	material.albedo_color = Color(0.85, 0.45, 0.2)
	node.material_override = material
	node.name = "ScaleFigureTestOnly"
	return node


func _marker(spawn: Array) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	var sphere := SphereMesh.new()
	sphere.radius = 0.35
	sphere.height = 0.7
	node.mesh = sphere
	node.position = Vector3(spawn[0], spawn[1] + 0.35, spawn[2])
	var material := StandardMaterial3D.new()
	material.albedo_color = Color(0.9, 0.25, 0.2)
	node.material_override = material
	node.name = "SpawnMarkerTestOnly"
	return node
