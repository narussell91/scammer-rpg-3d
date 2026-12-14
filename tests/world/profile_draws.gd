extends SceneTree

## One-pose draw-call split before architecture batching.
## Not a performance pass. Shadows on, then off, at a street corner and overhead.


func _initialize() -> void:
	DisplayServer.window_set_size(Vector2i(1280, 720))
	var world := (load("res://world/lower_east_side/broome_orchard.tscn") as PackedScene).instantiate()
	root.add_child(world)
	var camera := Camera3D.new()
	camera.fov = 65.0
	camera.current = true
	root.add_child(camera)
	var sun := world.get_node_or_null("Environment/Sun") as DirectionalLight3D
	var poses: Array[Dictionary] = [
		{"id": "street", "pos": Vector3(0, 1.65, 0), "look": Vector3(8, 2.4, -18)},
		{"id": "corner", "pos": Vector3(-4, 2.2, 8), "look": Vector3(-20, 6, 12)},
		{"id": "overhead", "pos": Vector3(0, 220, 0), "look": Vector3(0, 0, 0), "up": Vector3(0, 0, -1)},
	]
	var rows: Array = []
	for pose in poses:
		camera.projection = Camera3D.PROJECTION_PERSPECTIVE
		if pose.has("up"):
			camera.projection = Camera3D.PROJECTION_ORTHOGONAL
			camera.size = 220.0
		camera.global_position = pose["pos"]
		var up: Vector3 = pose.get("up", Vector3.UP)
		camera.look_at(pose["look"], up)
		for shadows in [true, false]:
			if sun != null:
				sun.shadow_enabled = shadows
			for _i in 8:
				await process_frame
			var rid := root.get_viewport().get_viewport_rid()
			rows.append({
				"pose": pose["id"],
				"shadows": shadows,
				"draw_calls": RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME),
				"primitives": RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME),
			})
	var surfaces := _count_surfaces(world)
	var payload := {
		"vsync_mode": int(DisplayServer.window_get_vsync_mode()),
		"rows": rows,
		"surfaces": surfaces,
	}
	var handle := FileAccess.open("res://docs/world/m03/draw_profile_before.json", FileAccess.WRITE)
	handle.store_string(JSON.stringify(payload, "  "))
	handle.close()
	print("PROFILE ", JSON.stringify(payload))
	quit(0)


func _count_surfaces(world: Node) -> Dictionary:
	var visible_surfaces := 0
	var facade_surfaces := 0
	var street_surfaces := 0
	var hidden_surfaces := 0
	var pending: Array[Node] = [world]
	while not pending.is_empty():
		var item: Node = pending.pop_back()
		pending.append_array(item.get_children())
		if item is MeshInstance3D and (item as MeshInstance3D).mesh != null:
			var count := (item as MeshInstance3D).mesh.get_surface_count()
			var shown: bool = item.is_visible_in_tree()
			if shown:
				visible_surfaces += count
			else:
				hidden_surfaces += count
			var path := str(item.get_path())
			if path.contains("Facade") or path.contains("bin_"):
				facade_surfaces += count
			if path.contains("Street"):
				street_surfaces += count
	return {
		"visible_surfaces": visible_surfaces,
		"hidden_surfaces": hidden_surfaces,
		"facade_named_surfaces": facade_surfaces,
		"street_named_surfaces": street_surfaces,
	}
