extends SceneTree
## M04-QA deterministic capture runner. Read-only with respect to production
## files: it instantiates the world (and, for the "ui" kind, game/main.tscn)
## and adds its own Camera3D. Nothing under world/, game/, player/ or systems/
## is modified.
##
## Pose kinds (tests/visual/poses/*.json):
##   art           world only + runner camera; no game UI exists in the tree
##   third_person  world + player.tscn at a frozen transform; player camera
##   ui            game/main.tscn (debug HUD, status panel); isolated save
##
## Usage (a display is required; headless writes NOT_RENDERED and exits 2):
##   godot --path . --fixed-fps 60 -s res://tests/visual/capture.gd -- \
##     --poses=res://tests/visual/poses/m03_poses.json --out=/abs/or/user/dir \
##     [--label=NAME] [--commit=SHA] [--world=res://...tscn] [--only=id,id] \
##     [--kinds=art,third_person,ui] [--repeat=2] [--warmup=40] [--settle=6]
##     [--player-settle=180] [--player-post=90]   (third-person camera convergence)
## Prefer tests/visual/run_capture.sh, which adds timeouts and git metadata.

const TOOL_VERSION := "m04-capture/1"
const RES := Vector2i(1280, 720)

var args := {}
var manifest: Dictionary
var out_dir := ""
var results: Array = []
var errors: PackedStringArray = []
var world: Node3D
var camera: Camera3D
var figure: MeshInstance3D
var t_start := 0
var lighting := {}


func _initialize() -> void:
	t_start = Time.get_ticks_msec()
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--") and a.contains("="):
			var kv := a.substr(2).split("=", true, 1)
			args[kv[0]] = kv[1]
	_run.call_deferred()


func _run() -> void:
	out_dir = str(args.get("out", "user://m04_capture"))
	DirAccess.make_dir_recursive_absolute(out_dir)
	var poses_path := str(args.get("poses", "res://tests/visual/poses/m03_poses.json"))
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(poses_path))
	if not parsed is Dictionary:
		_finish("ERROR", "cannot read pose manifest %s" % poses_path)
		return
	manifest = parsed
	if DisplayServer.get_name() == "headless":
		# A headless run has no framebuffer: never claim a rendered image.
		_finish("NOT_RENDERED", "headless display server: no images captured")
		return
	DisplayServer.window_set_size(RES)
	var only: PackedStringArray = str(args.get("only", "")).split(",", false)
	var kinds: PackedStringArray = str(args.get("kinds", "art,third_person,ui")).split(",", false)
	var repeat := maxi(1, int(args.get("repeat", "1")))
	var warmup := int(args.get("warmup", str(manifest.get("defaults", {}).get("warmup_frames", 40))))
	var settle := int(args.get("settle", str(manifest.get("defaults", {}).get("settle_frames", 6))))
	var world_path := str(args.get("world", manifest.get("world", "res://world/lower_east_side/broome_orchard.tscn")))

	var selected: Array = []
	for p in manifest.poses:
		if (only.is_empty() or p.id in only) and p.kind in kinds:
			selected.append(p)
	var art := selected.filter(func(p): return p.kind != "ui")
	var ui := selected.filter(func(p): return p.kind == "ui")

	if not art.is_empty():
		var t0 := Time.get_ticks_msec()
		world = (load(world_path) as PackedScene).instantiate() as Node3D
		root.add_child(world)
		camera = Camera3D.new()
		camera.name = "M04QaCamera"
		root.add_child(camera)
		camera.current = true
		for i in warmup:
			await process_frame
		var load_ms := Time.get_ticks_msec() - t0
		lighting = _lighting_state()
		for p in art.filter(func(p): return p.kind == "art"):
			await _capture_art(p, settle, repeat, load_ms)
		for p in art.filter(func(p): return p.kind == "third_person"):
			await _capture_player(p, settle, repeat)
		world.queue_free()
		camera.queue_free()
		await process_frame
	for p in ui:
		await _capture_ui(p, world_path, settle, repeat, warmup)
	_finish("RENDERED" if errors.is_empty() else "RENDERED_WITH_ERRORS", "")


func _capture_art(p: Dictionary, settle: int, repeat: int, load_ms: int) -> void:
	var near := float(manifest.get("defaults", {}).get("near", 0.05))
	var far := float(manifest.get("defaults", {}).get("far", 4000.0))
	if p.has("scale_figure"):
		_show_figure(p.scale_figure)
	elif figure:
		figure.visible = false
	camera.current = true
	camera.near = near
	camera.far = far
	if p.projection == "ortho":
		camera.projection = Camera3D.PROJECTION_ORTHOGONAL
		camera.size = float(p.ortho_size)
	else:
		camera.projection = Camera3D.PROJECTION_PERSPECTIVE
		camera.fov = float(p.fov)
	camera.global_position = _v3(p.position)
	camera.look_at(_v3(p.look_at), _v3(p.up))
	await _shoot(p, camera, settle, repeat, {"world_load_ms": load_ms})


func _capture_player(p: Dictionary, settle: int, repeat: int) -> void:
	if figure:
		figure.visible = false
	var player := (load("res://player/player.tscn") as PackedScene).instantiate() as Player
	world.add_child(player)
	var fwd := -_v3(p.player_basis_z)
	player.place_at(Transform3D(Basis.looking_at(fwd, Vector3.UP), _v3(p.player_position)))
	# Player camera smoothing (spring arm / distance easing) needs time to
	# converge; M03 references were shot after 12-20 physics frames.
	var player_settle := int(args.get("player-settle", "180"))
	for i in player_settle:
		await physics_frame
	var cc := player.camera_controller
	if p.has("camera_distance_m"):
		cc.target_distance_m = float(p.camera_distance_m)
		cc.current_distance_m = float(p.camera_distance_m)
		cc.spring_arm.spring_length = float(p.camera_distance_m)
	if p.has("camera_pitch_deg"):
		cc.pitch_deg = float(p.camera_pitch_deg)
	cc.camera.current = true
	# --player-post (default player_settle/2) extra physics frames after the
	# camera switch. Use --player-settle=20 --player-post=0 --settle=6 to
	# reproduce the M03 reference timing (camera still easing).
	for i in int(args.get("player-post", str(player_settle / 2))):
		await physics_frame
	await _shoot(p, cc.camera, settle, repeat, {"player_position": _arr(player.global_position), "player_settle_physics_frames": player_settle, "player_post_physics_frames": int(args.get("player-post", str(player_settle / 2)))})
	player.queue_free()
	camera.current = true
	await process_frame


func _capture_ui(p: Dictionary, world_path: String, settle: int, repeat: int, warmup: int) -> void:
	var save := "user://m04_qa/capture_ui_save.json"
	if FileAccess.file_exists(save):
		DirAccess.remove_absolute(save)
	var main := (load("res://game/main.tscn") as PackedScene).instantiate() as Main
	main.world_scene = load(world_path) as PackedScene
	var director := main.get_node_or_null(^"Gameplay") as GameplayDirector
	if director:
		director.save_path = save
		director.autoload_save = false
	root.add_child(main)
	for i in maxi(warmup, 60):
		await physics_frame
	if main.player:
		main.player.place_at(Transform3D(Basis.looking_at(-_v3(p.player_basis_z), Vector3.UP), _v3(p.player_position)))
	for i in 20:
		await physics_frame
	var extra := {"gameplay_active": director != null and director.active}
	if director and director.status_panel:
		var r := director.status_panel.panel_rect()
		extra["status_panel_rect"] = [r.position.x, r.position.y, r.size.x, r.size.y]
	await _shoot(p, main.player.camera_controller.camera if main.player else null, settle, repeat, extra)
	main.queue_free()
	await process_frame
	if FileAccess.file_exists(save):
		DirAccess.remove_absolute(save)


func _shoot(p: Dictionary, cam: Camera3D, settle: int, repeat: int, extra: Dictionary) -> void:
	var hashes: PackedStringArray = []
	var path := out_dir.path_join("%s.png" % p.id)
	var t0 := Time.get_ticks_msec()
	var img: Image
	for r in repeat:
		for i in settle:
			await process_frame
		await RenderingServer.frame_post_draw
		img = root.get_viewport().get_texture().get_image()
		var rp := path if r == 0 else out_dir.path_join("%s.repeat%d.png" % [p.id, r])
		var err := img.save_png(rp)
		if err != OK:
			errors.append("%s: save_png error %s" % [p.id, error_string(err)])
		hashes.append(FileAccess.get_sha256(rp))
		if r > 0:
			DirAccess.remove_absolute(rp)  # keep only the hash of repeats
	var rec := {
		"id": p.id, "kind": p.kind, "file": path.get_file(),
		"sha256": hashes[0], "width": img.get_width(), "height": img.get_height(),
		"repeat_sha256": hashes.slice(1),
		"repeat_identical": Array(hashes).all(func(h): return h == hashes[0]),
		"capture_ms": Time.get_ticks_msec() - t0,
		"frame": Engine.get_frames_drawn(),
		"reference_images": p.get("reference_images", {}),
	}
	if cam:
		var gt := cam.global_transform
		rec.camera = {
			"origin": _arr(gt.origin), "basis_x": _arr(gt.basis.x), "basis_y": _arr(gt.basis.y), "basis_z": _arr(gt.basis.z),
			"projection": "ortho" if cam.projection == Camera3D.PROJECTION_ORTHOGONAL else "perspective",
			"fov": cam.fov, "ortho_size": cam.size, "near": cam.near, "far": cam.far,
		}
	if img.get_width() != RES.x or img.get_height() != RES.y:
		errors.append("%s: image %dx%d, expected %dx%d" % [p.id, img.get_width(), img.get_height(), RES.x, RES.y])
	rec.merge(extra)
	results.append(rec)
	print("[capture] %s %dx%d sha=%s repeat_identical=%s" % [p.id, img.get_width(), img.get_height(), rec.sha256.substr(0, 12), rec.repeat_identical])


func _show_figure(spec: Dictionary) -> void:
	if figure == null:
		figure = MeshInstance3D.new()
		var cap := CapsuleMesh.new()
		cap.radius = float(spec.radius)
		cap.height = float(spec.height)
		figure.mesh = cap
		var m := StandardMaterial3D.new()
		var c: Array = spec.color
		m.albedo_color = Color(c[0], c[1], c[2])
		figure.material_override = m
		world.add_child(figure)
	figure.global_position = _v3(spec.position)
	figure.visible = true


func _lighting_state() -> Dictionary:
	var out := {"directional_lights": [], "environments": []}
	if not is_instance_valid(world):
		return out
	for n in world.find_children("*", "DirectionalLight3D", true, false):
		var l := n as DirectionalLight3D
		out.directional_lights.append({"path": str(world.get_path_to(l)), "rotation_deg": _arr(l.global_rotation_degrees), "energy": l.light_energy, "color": l.light_color.to_html(), "shadow": l.shadow_enabled, "shadow_mode": l.directional_shadow_mode})
	for n in world.find_children("*", "WorldEnvironment", true, false):
		var env := (n as WorldEnvironment).environment
		if env:
			out.environments.append({"path": str(world.get_path_to(n)), "background_mode": env.background_mode, "ambient_source": env.ambient_light_source, "ambient_energy": env.ambient_light_energy, "tonemap": env.tonemap_mode, "fog": env.fog_enabled, "glow": env.glow_enabled, "ssao": env.ssao_enabled})
	return out


func _finish(status: String, message: String) -> void:
	var doc := {
		"tool": TOOL_VERSION,
		"status": status,
		"message": message,
		"label": str(args.get("label", "")),
		"commit": str(args.get("commit", "unknown")),
		"poses": str(args.get("poses", "")),
		"pose_manifest_source_commit": manifest.get("source_commit", "") if manifest else "",
		"engine": Engine.get_version_info().string,
		"display_server": DisplayServer.get_name(),
		"os": "%s %s" % [OS.get_name(), OS.get_version()],
		"renderer": RenderingServer.get_current_rendering_method(),
		"adapter": RenderingServer.get_video_adapter_name(),
		"adapter_vendor": RenderingServer.get_video_adapter_vendor(),
		"adapter_api": RenderingServer.get_video_adapter_api_version(),
		"resolution_requested": [RES.x, RES.y],
		"window_size": [DisplayServer.window_get_size().x, DisplayServer.window_get_size().y] if DisplayServer.get_name() != "headless" else [],
		"vsync_mode": DisplayServer.window_get_vsync_mode() if DisplayServer.get_name() != "headless" else -1,
		"physics_ticks_per_second": Engine.physics_ticks_per_second,
		"fixed_fps_flag": Engine.max_fps,
		"project_render_settings": {
			"msaa_3d": ProjectSettings.get_setting("rendering/anti_aliasing/quality/msaa_3d", 0),
			"directional_shadow_size": ProjectSettings.get_setting("rendering/lights_and_shadows/directional_shadow/size", 0),
			"stretch_mode": ProjectSettings.get_setting("display/window/stretch/mode", ""),
		},
		"lighting_state": lighting,
		"elapsed_ms": Time.get_ticks_msec() - t_start,
		"errors": errors,
		"images": results,
	}
	var f := FileAccess.open(out_dir.path_join("capture.json"), FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(doc, "  ", false))
		f.close()
	print("[capture] %s: %d images, %d errors -> %s" % [status, results.size(), errors.size(), out_dir])
	quit(2 if status == "NOT_RENDERED" else (1 if status == "ERROR" or not errors.is_empty() else 0))


static func _v3(a: Array) -> Vector3:
	return Vector3(float(a[0]), float(a[1]), float(a[2]))


static func _arr(v: Vector3) -> Array:
	return [snappedf(v.x, 0.0001), snappedf(v.y, 0.0001), snappedf(v.z, 0.0001)]
