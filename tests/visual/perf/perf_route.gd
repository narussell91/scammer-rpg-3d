extends SceneTree
## M04-QA matched performance route. Read-only: instantiates the world and
## drives its own Camera3D. Must run windowed and WITHOUT --fixed-fps
## (real frame times). Headless writes NOT_RUN and exits 2.
##
## Modes:
##   route     the M03 street polyline (identical to tests/integration/
##             perf_integrated.gd): 10 points, eye 1.65 m, FOV 65, 4 s per
##             segment, 3 s warmup, then --duration seconds (default 30).
##   standing  camera fixed at the first route point looking at the second
##             (same shape as the M03 browser "standing probe"). It is NOT
##             comparable to a route result and is labelled as such.
##
##   godot --path . -s res://tests/visual/perf/perf_route.gd -- --out=/abs/perf.json [--mode=route] [--duration=30] [--warmup=3] [--label=..] [--commit=..]

const ROUTE: Array[Vector3] = [
	Vector3(0, 1.65, 0), Vector3(8, 1.65, -18), Vector3(16, 1.65, -40), Vector3(8, 1.65, -18),
	Vector3(-6, 1.65, 16), Vector3(-18, 1.65, 42), Vector3(-6, 1.65, 16), Vector3(14, 1.65, 8),
	Vector3(-24, 1.65, -6), Vector3(0, 1.65, 0),
]
const SEGMENT_S := 4.0

var args := {}


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--") and a.contains("="):
			var kv := a.substr(2).split("=", true, 1)
			args[kv[0]] = kv[1]
	_run.call_deferred()


func _run() -> void:
	var mode := str(args.get("mode", "route"))
	var duration := float(args.get("duration", "30"))
	var warmup := float(args.get("warmup", "3"))
	var base := {
		"tool": "tests/visual/perf/perf_route.gd",
		"label": str(args.get("label", "")),
		"commit": str(args.get("commit", "unknown")),
		"mode": mode,
		"route_definition": "M03 polyline (tests/integration/perf_integrated.gd), eye 1.65 m, FOV 65, %.0f s/segment" % SEGMENT_S if mode == "route" else "standing probe at %s looking toward %s; NOT comparable to route results" % [ROUTE[0], ROUTE[1]],
		"engine": Engine.get_version_info().string,
		"display_server": DisplayServer.get_name(),
		"os": "%s %s" % [OS.get_name(), OS.get_version()],
		"cpu": OS.get_processor_name(),
		"cpu_count": OS.get_processor_count(),
		"renderer": RenderingServer.get_current_rendering_method(),
		"adapter": RenderingServer.get_video_adapter_name(),
		"adapter_api": RenderingServer.get_video_adapter_api_version(),
		"physics": str(ProjectSettings.get_setting("physics/3d/physics_engine")),
		"fixed_fps_flag": Engine.max_fps,
		"comparison_rule": "Only compare results whose engine, os, cpu, adapter, renderer, resolution, vsync and mode all match.",
	}
	if DisplayServer.get_name() == "headless":
		base.status = "NOT_RUN"
		base.reason = "headless display server renders nothing; frame times would be meaningless"
		_write(base)
		quit(2)
		return
	DisplayServer.window_set_size(Vector2i(1280, 720))
	var world := (load(str(args.get("world", "res://world/lower_east_side/broome_orchard.tscn"))) as PackedScene).instantiate()
	root.add_child(world)
	var camera := Camera3D.new()
	camera.fov = 65.0
	root.add_child(camera)
	camera.current = true
	await process_frame
	var t := 0.0
	while t < warmup:
		t += await _frame(camera, t, mode)
	var ms: Array[float] = []
	var draws: Array[int] = []
	var prims: Array[int] = []
	var elapsed := 0.0
	var rid := root.get_viewport().get_viewport_rid()
	while elapsed < duration:
		var d := await _frame(camera, warmup + elapsed, mode)
		ms.append(d * 1000.0)
		draws.append(RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME))
		prims.append(RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME))
		elapsed += d
	var med_ms := _pct(ms, 0.5)
	base.merge({
		"status": "MEASURED",
		"resolution": [root.get_viewport().get_visible_rect().size.x, root.get_viewport().get_visible_rect().size.y],
		"window_size": [DisplayServer.window_get_size().x, DisplayServer.window_get_size().y],
		"vsync_mode": DisplayServer.window_get_vsync_mode(),
		"warmup_s": warmup,
		"duration_s": snappedf(elapsed, 0.001),
		"frames": ms.size(),
		"frame_ms_median": snappedf(med_ms, 0.001),
		"frame_ms_p95": snappedf(_pct(ms, 0.95), 0.001),
		"frame_ms_max": snappedf(_pct(ms, 1.0), 0.001),
		"fps_median": snappedf(1000.0 / med_ms, 0.01) if med_ms > 0.0 else 0.0,
		"draw_calls_median": int(_pct(draws, 0.5)),
		"draw_calls_p95": int(_pct(draws, 0.95)),
		"primitives_median": int(_pct(prims, 0.5)),
		"primitives_p95": int(_pct(prims, 0.95)),
		"texture_mem_bytes": int(Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED)),
		"buffer_mem_bytes": int(Performance.get_monitor(Performance.RENDER_BUFFER_MEM_USED)),
		"video_mem_bytes": int(Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)),
		"static_mem_bytes": int(Performance.get_monitor(Performance.MEMORY_STATIC)),
		"node_count": int(Performance.get_monitor(Performance.OBJECT_NODE_COUNT)),
	})
	_write(base)
	print("[perf] %s frames=%d median=%.2fms p95=%.2fms draws=%d prims=%d" % [mode, ms.size(), base.frame_ms_median, base.frame_ms_p95, base.draw_calls_median, base.primitives_median])
	quit(0)


func _frame(camera: Camera3D, t: float, mode: String) -> float:
	if mode == "standing":
		camera.global_position = ROUTE[0]
		camera.look_at(Vector3(ROUTE[1].x, 2.4, ROUTE[1].z), Vector3.UP)
	else:
		var cursor := fposmod(t / SEGMENT_S, float(ROUTE.size()))
		var i := int(cursor)
		var n := (i + 1) % ROUTE.size()
		camera.global_position = ROUTE[i].lerp(ROUTE[n], cursor - float(i))
		camera.look_at(Vector3(ROUTE[n].x, 2.4, ROUTE[n].z), Vector3.UP)
	var start := Time.get_ticks_usec()
	await process_frame
	return maxf((Time.get_ticks_usec() - start) / 1000000.0, 0.0001)


static func _pct(values: Array, q: float) -> float:
	if values.is_empty():
		return 0.0
	var s := values.duplicate()
	s.sort()
	return float(s[clampi(int(floor(q * (s.size() - 1) + 0.5)), 0, s.size() - 1)])


func _write(doc: Dictionary) -> void:
	var path := str(args.get("out", "user://m04_perf.json"))
	DirAccess.make_dir_recursive_absolute(path.get_base_dir())
	var f := FileAccess.open(path, FileAccess.WRITE)
	f.store_string(JSON.stringify(doc, "  ", false))
	f.close()
