extends SceneTree
## Counts what the renderer is asked to do for 40 synthetic buildings, under
## different batching choices. Draw calls, primitives and memory do not depend
## on the GPU. Frame time does, so it is only meaningful on real hardware.
##   godot --path . -s res://tests/les_pipeline/benchmark.gd -- --out=/abs/bench.json

const BLOCK := "res://tests/les_pipeline/fixtures/synthetic_block_01.json"
const BLOCKS := 8

var blocks: Array[LesBlockLoader] = []
var world := Node3D.new()
var camera := Camera3D.new()


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if DisplayServer.get_name() == "headless":
		printerr("benchmark needs a display")
		quit(2)
		return
	root.size = Vector2i(1280, 720)
	root.add_child(world)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-48, 35, 0)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 90.0
	world.add_child(sun)
	world.add_child(camera)
	camera.fov = 65
	camera.far = 600
	var out := {"godot": Engine.get_version_info()["string"], "gpu": RenderingServer.get_video_adapter_name(),
		"buildings": BLOCKS * 5, "note": "Synthetic buildings are simpler than real ones will be. Compare rows, do not read them as a budget."}

	out["load_ms"] = {"validated": _time_load(true), "unvalidated": _time_load(false)}
	_build()
	out["independent"] = await _measure()
	for b in blocks:
		for mi: MeshInstance3D in b.find_children("*", "MeshInstance3D", true, false):
			mi.visibility_range_end = 90.0
	out["independent_culled_at_90m"] = await _measure()
	_build()
	for b in blocks:
		_merge(b, false)
	out["merged_per_block_by_material"] = await _measure()
	_build()
	for b in blocks:
		_merge(b, true)
	out["merged_per_block_single_material"] = await _measure()

	# Streaming: can a block leave and come back, and what does it cost?
	_build()
	var before := OS.get_static_memory_usage()
	for b in blocks:
		b.unload_block()
	await process_frame
	await process_frame
	var released := before - OS.get_static_memory_usage()
	var t := Time.get_ticks_usec()
	blocks[0].load_block()
	out["streaming"] = {"released_kb": released / 1024, "reload_one_block_ms": (Time.get_ticks_usec() - t) / 1000.0}
	print(JSON.stringify(out, "  "))
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="):
			FileAccess.open(a.trim_prefix("--out="), FileAccess.WRITE).store_string(JSON.stringify(out, "  ") + "\n")
	quit()


func _time_load(validated: bool) -> float:
	var l := LesBlockLoader.new()
	l.load_on_ready = false
	l.manifest_path = BLOCK
	l.validate_assets = validated
	world.add_child(l)
	l.load_block()
	var t := Time.get_ticks_usec()
	for i in 5:
		l.load_block()
	var ms := (Time.get_ticks_usec() - t) / 5000.0
	l.free()
	return ms


## Two facing rows of four blocks along a street 14 m wide.
func _build() -> void:
	for b in blocks:
		b.free()
	blocks.clear()
	for i in BLOCKS:
		var l := LesBlockLoader.new()
		l.load_on_ready = false
		l.manifest_path = BLOCK
		l.validate_assets = false
		world.add_child(l)
		l.load_block()
		var first := l.building_node("syn:slot_01").transform
		var side := i % 2
		var turn := Transform3D(Basis(Vector3.UP, PI * side), Vector3((i / 2 - 1.5) * 40.0 + (8.0 if side else -8.0), 0, 7.0 if side else -7.0))
		l.transform = turn * Transform3D(first.basis, first.origin).affine_inverse()
		blocks.append(l)


func _merge(block: LesBlockLoader, single: bool) -> void:
	var tools := {}
	var mats := {}
	var source := block.find_children("*", "MeshInstance3D", true, false)
	for mi: MeshInstance3D in source:
		var xf := block.global_transform.affine_inverse() * mi.global_transform
		for s in mi.mesh.get_surface_count():
			var mat := mi.get_active_material(s)
			var key := "one" if single else mat.resource_name
			if not tools.has(key):
				tools[key] = SurfaceTool.new()
				mats[key] = mat
			(tools[key] as SurfaceTool).append_from(mi.mesh, s, xf)
		mi.visible = false
	for key: String in tools:
		var view := MeshInstance3D.new()
		view.mesh = (tools[key] as SurfaceTool).commit()
		view.material_override = mats[key]
		block.add_child(view)


func _measure() -> Dictionary:
	var draws: Array[int] = []
	var prims: Array[int] = []
	for i in 24:
		var x := lerpf(-85.0, 85.0, i / 23.0)
		camera.look_at_from_position(Vector3(x, 1.65, 0), Vector3(x + (20.0 if i % 2 else -20.0), 4.0, 6.0))
		await process_frame
		await RenderingServer.frame_post_draw
		var rid := root.get_viewport_rid()
		draws.append(RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME))
		prims.append(RenderingServer.viewport_get_render_info(rid, RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE, RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME))
	draws.sort()
	prims.sort()
	return {
		"draw_calls_median": draws[12], "draw_calls_max": draws[-1],
		"primitives_median": prims[12], "primitives_max": prims[-1],
		"buffer_mb": snappedf(RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_BUFFER_MEM_USED) / 1048576.0, 0.01),
		"texture_mb": snappedf(RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED) / 1048576.0, 0.01),
	}
