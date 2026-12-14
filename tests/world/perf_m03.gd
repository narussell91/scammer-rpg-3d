extends SceneTree

## Street-level camera route. Not headless and not --fixed-fps.
## Warm up, then record at least 30 seconds at 1280x720.


func _initialize() -> void:
	DisplayServer.window_set_size(Vector2i(1280, 720))
	var world := (load("res://world/lower_east_side/broome_orchard.tscn") as PackedScene).instantiate()
	root.add_child(world)
	var camera := Camera3D.new()
	camera.fov = 65.0
	camera.current = true
	root.add_child(camera)
	var route: Array[Vector3] = [
		Vector3(0, 1.65, 0),
		Vector3(8, 1.65, -18),
		Vector3(16, 1.65, -40),
		Vector3(8, 1.65, -18),
		Vector3(-6, 1.65, 16),
		Vector3(-18, 1.65, 42),
		Vector3(-6, 1.65, 16),
		Vector3(14, 1.65, 8),
		Vector3(-24, 1.65, -6),
		Vector3(0, 1.65, 0),
	]
	var warmup := 0.0
	while warmup < 3.0:
		var delta := await _frame(camera, route, warmup)
		warmup += delta
	var samples: Array[float] = []
	var draws: Array[int] = []
	var prims: Array[int] = []
	var elapsed := 0.0
	while elapsed < 30.0:
		var delta := await _frame(camera, route, elapsed)
		samples.append(delta * 1000.0)
		var viewport := root.get_viewport()
		var rid := viewport.get_viewport_rid()
		draws.append(RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME))
		prims.append(RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME))
		elapsed += delta
	samples.sort()
	draws.sort()
	prims.sort()
	var median_ms := samples[samples.size() / 2]
	var p95_ms := samples[int(samples.size() * 0.95)]
	var version := Engine.get_version_info()
	var payload := {
		"resolution": [1280, 720],
		"renderer": str(ProjectSettings.get_setting("rendering/renderer/rendering_method")),
		"physics": str(ProjectSettings.get_setting("physics/3d/physics_engine")),
		"godot": str(version.get("string", "4.8")),
		"cpu": OS.get_processor_name(),
		"gpu": RenderingServer.get_video_adapter_name(),
		"gpu_api": RenderingServer.get_video_adapter_api_version(),
		"os": OS.get_name() + " " + OS.get_version(),
		"route": "street-level polyline around Broome/Orchard, eye height 1.65 m, FOV 65, looped for 30 s after 3 s warmup",
		"frames": samples.size(),
		"duration_s": elapsed,
		"fps_median": 1000.0 / median_ms if median_ms > 0.0 else 0.0,
		"frame_ms_median": median_ms,
		"frame_ms_p95": p95_ms,
		"draw_calls_median": draws[draws.size() / 2],
		"draw_calls_p95": draws[int(draws.size() * 0.95)],
		"primitives_median": prims[prims.size() / 2],
		"primitives_p95": prims[int(prims.size() * 0.95)],
		"texture_mem_bytes": int(Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED)),
		"buffer_mem_bytes": int(Performance.get_monitor(Performance.RENDER_BUFFER_MEM_USED)),
		"static_mem_bytes": int(Performance.get_monitor(Performance.MEMORY_STATIC)),
		"node_count": int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)),
		"budgets": {
			"visible_triangles_target": 200000,
			"visible_draw_calls_target": 200,
			"visible_draw_calls_review_threshold": 350,
			"desktop_fps_target": 60,
			"desktop_p95_frame_ms_target": 25,
		},
		"baseline": "docs/world/m03/baseline_performance.json is the same route before M03 batching, recorded this session at 730 median draws.",
		"vsync_mode": int(DisplayServer.window_get_vsync_mode()),
		"directional_shadow_mode": "2_splits",
		"facade_cell_m": 36,
	}
	var handle := FileAccess.open("res://docs/world/m03/performance.json", FileAccess.WRITE)
	handle.store_string(JSON.stringify(payload, "  "))
	handle.close()
	print("PERF fps ", payload["fps_median"], " p95_ms ", p95_ms, " draws ", payload["draw_calls_median"], " prims ", payload["primitives_median"])
	quit(0)


func _frame(camera: Camera3D, route: Array[Vector3], elapsed: float) -> float:
	var span := route.size()
	var cursor := fposmod(elapsed / 4.0, float(span))
	var index := int(cursor)
	var next := (index + 1) % span
	var weight := cursor - float(index)
	var position := route[index].lerp(route[next], weight)
	var ahead := route[next]
	camera.global_position = position
	camera.look_at(Vector3(ahead.x, 2.4, ahead.z), Vector3.UP)
	var started := Time.get_ticks_usec()
	await process_frame
	return maxf((Time.get_ticks_usec() - started) / 1000000.0, 0.0001)
