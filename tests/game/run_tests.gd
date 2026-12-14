extends SceneTree
## Runtime acceptance tests for M01 game foundation (G02–G17, G19).
## Drives the real main scene through InputMap actions and parsed input
## events, stepping real physics. G01, G18 and G20 are checked by
## tests/game/run_all.sh because they are project/repository-level.
##
## Run:
##   godot --headless --path . --fixed-fps 60 -s res://tests/game/run_tests.gd -- --report=tests/game/evidence/runtime_headless.json
##   xvfb-run -s "-screen 0 1280x720x24" godot --path . --fixed-fps 60 -s res://tests/game/run_tests.gd -- --report=tests/game/evidence/runtime_xvfb.json

const MAIN_SCENE := "res://game/main.tscn"
const ALT_WORLD := "res://tests/game/alt_world_fixture.tscn"
const NO_SPAWN_WORLD := "res://tests/game/no_spawn_world_fixture.tscn"
const EPS := 0.02

var results: Array[Dictionary] = []
var main: Main
var player: Player
var cam: CameraController
var report_path := "user://runtime_results.json"
var entry_log: Array[String] = []
var entrance_log: Array[String] = []


func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--report="):
			report_path = arg.substr(9)
	_run.call_deferred()


func _run() -> void:
	print("[tests] display=%s renderer=%s physics_tps=%d" % [DisplayServer.get_name(), RenderingServer.get_current_rendering_method(), Engine.physics_ticks_per_second])
	# The shipped default is Broome and Orchard. This suite still exercises the
	# flat fixture, whose coordinates G02–G16 were written against.
	await _start_main(load("res://tests/game/test_environment.tscn") as PackedScene)
	await t_g02()
	await t_g03()
	await t_g04()
	await t_g05()
	await t_g06()
	await t_g07()
	await t_g08()
	await t_g09()
	await t_g10()
	await t_g11()
	await t_g12()
	await t_g13()
	await t_g14()
	await t_g15()
	await t_g16()
	await t_g17()
	t_g19()
	_write_report()
	var failed := results.filter(func(r): return r.status == "FAIL").size()
	print("[tests] done: %d results, %d FAIL" % [results.size(), failed])
	quit(1 if failed > 0 else 0)


# ---------------------------------------------------------------- helpers

func _start_main(world_override: PackedScene) -> void:
	if is_instance_valid(main):
		main.queue_free()
		await process_frame
		await physics_frame
	var packed := load(MAIN_SCENE) as PackedScene
	main = packed.instantiate() as Main
	if world_override != null:
		main.world_scene = world_override
	root.add_child(main)
	await _frames(2)
	player = main.player
	cam = player.camera_controller if player else null
	if player:
		main.entry_requested.connect(func(id: String): entry_log.append(id))


func _frames(n: int) -> void:
	for i in n:
		await physics_frame


func _seconds(s: float) -> int:
	return int(round(s * Engine.physics_ticks_per_second))


func _release_all() -> void:
	for a in [&"move_forward", &"move_backward", &"move_left", &"move_right", &"sprint", &"camera_left", &"camera_right"]:
		Input.action_release(a)


## Hold actions for `s` seconds, returning per-frame samples.
func _hold(actions: Array, s: float, sample: Callable = Callable()) -> void:
	for a in actions:
		Input.action_press(a)
	for i in _seconds(s):
		await physics_frame
		if sample.is_valid():
			sample.call()
	for a in actions:
		Input.action_release(a)


func _reset(pos: Vector3, yaw_deg: float = 0.0) -> void:
	_release_all()
	player.place_at(Transform3D(Basis(), pos))
	cam.yaw_deg = yaw_deg
	cam.pitch_deg = cam.initial_pitch_deg
	cam.target_distance_m = cam.default_distance_m
	await _frames(20)


func _flat(v: Vector3) -> Vector3:
	return Vector3(v.x, 0.0, v.z)


func _key(physical: Key, pressed: bool, echo := false, keycode: Key = KEY_NONE) -> void:
	var ev := InputEventKey.new()
	ev.physical_keycode = physical
	ev.keycode = keycode
	ev.pressed = pressed
	ev.echo = echo
	Input.parse_input_event(ev)


func _mouse_button(index: MouseButton, pressed: bool) -> void:
	var ev := InputEventMouseButton.new()
	ev.button_index = index
	ev.pressed = pressed
	ev.position = Vector2(640, 360)
	Input.parse_input_event(ev)


func _mouse_motion(rel: Vector2) -> void:
	var ev := InputEventMouseMotion.new()
	ev.relative = rel
	ev.screen_relative = rel
	ev.position = Vector2(640, 360)
	Input.parse_input_event(ev)


func _flush() -> void:
	Input.flush_buffered_events()
	await process_frame
	await process_frame


func _record(id: String, ok: bool, method: String, expected: String, actual: String, evidence: Variant = {}, limitations := "", status_override := "") -> void:
	var status := status_override if status_override != "" else ("PASS" if ok else "FAIL")
	results.append({
		"test_id": id, "status": status, "method": method,
		"expected_result": expected, "actual_result": actual,
		"evidence": evidence, "limitations": limitations,
	})
	print("[%s] %s — %s" % [id, status, actual])


func _v(v: Vector3) -> String:
	return "(%.3f, %.3f, %.3f)" % [v.x, v.y, v.z]


## Steer with the camera (camera-relative forward) toward each waypoint.
func _navigate(waypoints: Array, timeout_s := 8.0) -> Dictionary:
	var reached := 0
	var frames := 0
	var max_y := -INF
	Input.action_press(&"move_forward")
	for wp in waypoints:
		var ok := false
		for i in _seconds(timeout_s):
			var to := _flat(wp - player.global_position)
			if to.length() < 0.25:
				ok = true
				break
			cam.yaw_deg = rad_to_deg(atan2(-to.x, -to.z))
			await physics_frame
			frames += 1
			max_y = maxf(max_y, player.global_position.y)
		if not ok:
			break
		reached += 1
	Input.action_release(&"move_forward")
	return {"reached": reached, "of": waypoints.size(), "frames": frames, "final": _v(player.global_position), "max_y": max_y}


# ---------------------------------------------------------------- tests

func t_g02() -> void:
	var has_world_dir := DirAccess.dir_exists_absolute("res://world")
	var ok: bool = main.startup_error.is_empty() and player != null and main.world != null
	_record("G02", ok, "runtime: instantiate res://game/main.tscn",
		"Main starts and spawns the player with no world/ directory present",
		"startup_error='%s', player=%s, world=%s, res://world exists=%s" % [main.startup_error, player != null, main.world.scene_file_path if main.world else "null", has_world_dir],
		{"world_dir_present": has_world_dir})


func t_g03() -> void:
	var spawn := main.world.get_node("PlayerSpawn") as Marker3D
	var start := player.global_position
	var max_dev := 0.0
	var floor_frames := 0
	for i in 180:
		await physics_frame
		max_dev = maxf(max_dev, absf(player.global_position.y - spawn.global_position.y))
		if player.is_on_floor():
			floor_frames += 1
	var h := _flat(player.global_position - spawn.global_position).length()
	var ok: bool = h < 0.01 and max_dev < 0.03 and floor_frames >= 175 and start.distance_to(spawn.global_position) < 0.01
	_record("G03", ok, "runtime: 180 physics frames idle after spawn",
		"Player at PlayerSpawn, on floor, stable height",
		"spawn=%s start=%s horizontal_drift=%.4f max_y_dev=%.4f on_floor_frames=%d/180" % [_v(spawn.global_position), _v(start), h, max_dev, floor_frames])


func t_g04() -> void:
	var cases := {
		&"move_forward": Vector3(0, 0, -1), &"move_backward": Vector3(0, 0, 1),
		&"move_left": Vector3(-1, 0, 0), &"move_right": Vector3(1, 0, 0),
	}
	var ev := {}
	var ok: bool = true
	for action in cases:
		await _reset(Vector3(0, 0, 4), 0.0)
		var p0 := player.global_position
		await _hold([action], 0.6)
		var d := _flat(player.global_position - p0)
		var dot: float = d.normalized().dot(cases[action])
		ev[String(action)] = {"displacement": _v(d), "dot_expected": snappedf(dot, 0.0001)}
		ok = ok and dot > 0.99 and d.length() > 1.0
	# Arrow-key fallback through real key events (not action_press).
	var arrows := {"Up": [KEY_UP, Vector3(0, 0, -1)], "Down": [KEY_DOWN, Vector3(0, 0, 1)], "Left": [KEY_LEFT, Vector3(-1, 0, 0)], "Right": [KEY_RIGHT, Vector3(1, 0, 0)]}
	for name in arrows:
		await _reset(Vector3(0, 0, 4), 0.0)
		var p0 := player.global_position
		_key(KEY_NONE, true, false, arrows[name][0])
		await _flush()
		await _frames(_seconds(0.5))
		_key(KEY_NONE, false, false, arrows[name][0])
		await _flush()
		var d := _flat(player.global_position - p0)
		var dot: float = d.normalized().dot(arrows[name][1])
		ev["arrow_" + name] = {"displacement": _v(d), "dot_expected": snappedf(dot, 0.0001)}
		ok = ok and dot > 0.99 and d.length() > 0.8
	_record("G04", ok, "runtime: InputMap actions (Input.action_press) + arrow InputEventKey through Input.parse_input_event; camera yaw 0",
		"Each direction moves >1 m along the expected axis (dot>0.99)", JSON.stringify(ev), ev)


func t_g05() -> void:
	await _reset(Vector3(0, 0, 4), 0.0)
	var walk_max := [0.0]
	await _hold([&"move_forward", &"move_right"], 1.0, func(): walk_max[0] = maxf(walk_max[0], player.get_horizontal_speed()))
	var run_max := [0.0]
	await _reset(Vector3(0, 0, 4), 0.0)
	var p0 := player.global_position
	await _hold([&"move_backward", &"move_left", &"sprint"], 0.8, func(): run_max[0] = maxf(run_max[0], player.get_horizontal_speed()))
	var d := _flat(player.global_position - p0).normalized()
	var expected := Vector3(-1, 0, 1).normalized()
	var ok: bool = walk_max[0] <= player.walk_speed_mps + 1e-3 and walk_max[0] > player.walk_speed_mps - 0.05 \
		and run_max[0] <= player.run_speed_mps + 1e-3 and d.dot(expected) > 0.99
	_record("G05", ok, "runtime: hold two directions, sample speed every physics frame",
		"Diagonal speed never exceeds walk %.2f / run %.2f m/s" % [player.walk_speed_mps, player.run_speed_mps],
		"max diagonal walk=%.4f, max diagonal run=%.4f, run diagonal dir dot=%.4f" % [walk_max[0], run_max[0], d.dot(expected)])


func t_g06() -> void:
	var ok: bool = true
	var ev := {}
	for yaw in [0.0, 90.0, 180.0, 270.0]:
		var expected_fwd := Vector3(-sin(deg_to_rad(yaw)), 0, -cos(deg_to_rad(yaw)))
		var expected_right := Vector3(cos(deg_to_rad(yaw)), 0, -sin(deg_to_rad(yaw)))
		await _reset(Vector3(0, 0, 4), yaw)
		var p0 := player.global_position
		await _hold([&"move_forward"], 0.5)
		var df := _flat(player.global_position - p0).normalized()
		await _reset(Vector3(0, 0, 4), yaw)
		p0 = player.global_position
		await _hold([&"move_right"], 0.5)
		var dr := _flat(player.global_position - p0).normalized()
		var cam_fwd_dot := cam.get_planar_forward().dot(expected_fwd)
		ev[str(int(yaw))] = {"forward_dot": snappedf(df.dot(expected_fwd), 1e-4), "right_dot": snappedf(dr.dot(expected_right), 1e-4), "camera_forward_dot": snappedf(cam_fwd_dot, 1e-4)}
		ok = ok and df.dot(expected_fwd) > 0.99 and dr.dot(expected_right) > 0.99 and cam_fwd_dot > 0.999
	_record("G06", ok, "runtime: forward/right held at camera yaw 0/90/180/270",
		"Displacement matches camera planar forward/right (dot>0.99)", JSON.stringify(ev), ev)


func t_g07() -> void:
	# East block west face at x=4 (z in [-8,0]); west block face at x=-6.
	await _reset(Vector3(1, 0, -4), 0.0)
	var max_x := [-INF]
	await _hold([&"move_right", &"sprint"], 3.0, func(): max_x[0] = maxf(max_x[0], player.global_position.x))
	await _reset(Vector3(-4.5, 0.15, -6), 0.0)
	var min_x := [INF]
	await _hold([&"move_left", &"sprint"], 3.0, func(): min_x[0] = minf(min_x[0], player.global_position.x))
	var r := 0.32
	var ok: bool = max_x[0] <= 4.0 - r + EPS and min_x[0] >= -6.0 + r - EPS
	_record("G07", ok, "runtime: sprint into two building walls for 3 s each, track extreme position",
		"Player centre stays >= capsule radius (0.32 m) from wall faces",
		"max x vs east wall (limit %.2f): %.4f; min x vs west wall (limit %.2f): %.4f" % [4.0 - r, max_x[0], -6.0 + r, min_x[0]])


func t_g08() -> void:
	await _reset(Vector3(3.0, 0, -5), 0.0)
	var corner := await _navigate([Vector3(3.55, 0, 0.55), Vector3(8, 0, 0.6), Vector3(8, 0, 2.5)])
	await _reset(Vector3(0.35, 0, -10), 0.0)
	var passage := await _navigate([Vector3(0, 0, -12.5), Vector3(0, 0, -17)])
	await _reset(Vector3(-1, 0, 0), 0.0)
	var steps0 := player.steps_taken
	var curb := await _navigate([Vector3(-4.5, 0.15, 0)], 4.0)
	await _frames(30)
	var on_curb_y := player.global_position.y
	var curb_floor := player.is_on_floor()
	var down := await _navigate([Vector3(-1, 0, 0)], 4.0)
	await _frames(30)
	var back_y := player.global_position.y
	var ok: bool = corner.reached == corner.of and passage.reached == passage.of and curb.reached == 1 and down.reached == 1 \
		and absf(on_curb_y - 0.15) < 0.03 and curb_floor and absf(back_y) < 0.03
	var ev := {"external_corner": corner, "narrow_passage_1m": passage, "curb_up_0.15m": curb, "curb_y": on_curb_y, "curb_on_floor": curb_floor, "step_corrections": player.steps_taken - steps0, "curb_down": down, "back_y": back_y}
	_record("G08", ok, "runtime: camera-steered waypoint navigation (forward held) around external corner at (4,0), through 1.0 m gap, up/down 0.15 m curb",
		"All waypoints reached; player stands at y=0.15 on curb and y=0 after stepping down", JSON.stringify(ev), ev,
		"Waypoint steering is automated, not a human playtest.")


func t_g09() -> void:
	await _reset(Vector3(0, 0, 4), 0.0)
	var p0 := player.global_position
	var start_travel := cam.total_yaw_travel_deg
	var sectors := {}
	var frames := 0
	Input.action_press(&"camera_left")
	while cam.total_yaw_travel_deg - start_travel < 360.0 and frames < 600:
		await physics_frame
		frames += 1
		var off := _flat(cam.camera.global_position - cam.global_position)
		sectors[int(floor((atan2(off.x, off.z) + PI) / (TAU / 8.0))) % 8] = true
	Input.action_release(&"camera_left")
	var kb_travel := cam.total_yaw_travel_deg - start_travel
	var kb_drift := _flat(player.global_position - p0).length()
	# Mouse drag: RMB held + 10 motion events of -144 px at 0.25 deg/px.
	var yaw_before := cam.yaw_deg
	var t0 := cam.total_yaw_travel_deg
	_mouse_button(MOUSE_BUTTON_RIGHT, true)
	await _flush()
	for i in 10:
		_mouse_motion(Vector2(-144, 0))
		await _flush()
	_mouse_button(MOUSE_BUTTON_RIGHT, false)
	await _flush()
	var mouse_travel := cam.total_yaw_travel_deg - t0
	var drift2 := _flat(player.global_position - p0).length()
	var ok: bool = kb_travel >= 360.0 and sectors.size() == 8 and absf(mouse_travel - 360.0) < 0.01 \
		and absf(wrapf(cam.yaw_deg - yaw_before, -180, 180)) < 0.01 and kb_drift < 0.01 and drift2 < 0.01
	_record("G09", ok, "runtime: hold camera_left (Q) until 360°; then RMB drag via parsed mouse events",
		"Full 360° orbit by keyboard and mouse; camera visits all 8 sectors; player does not move while orbiting",
		"keyboard travel=%.1f° in %d frames, sectors=%d/8, mouse drag travel=%.2f°, player drift=%.4f/%.4f m" % [kb_travel, frames, sectors.size(), mouse_travel, kb_drift, drift2])


func t_g10() -> void:
	await _reset(Vector3(0, 0, 4), 0.0)
	_mouse_button(MOUSE_BUTTON_RIGHT, true)
	await _flush()
	_mouse_motion(Vector2(0, 2000))
	await _flush()
	var low := cam.pitch_deg
	var low_arm := rad_to_deg(cam.spring_arm.rotation.x)
	_mouse_motion(Vector2(37, -4000))
	await _flush()
	var high := cam.pitch_deg
	var high_arm := rad_to_deg(cam.spring_arm.rotation.x)
	_mouse_button(MOUSE_BUTTON_RIGHT, false)
	await _flush()
	await _frames(5)
	var roll := absf(cam.camera.global_basis.x.y)
	var ok: bool = is_equal_approx(low, cam.min_pitch_deg) and is_equal_approx(high, cam.max_pitch_deg) \
		and absf(low_arm - low) < 0.01 and absf(high_arm - high) < 0.01 and roll < 1e-4
	_record("G10", ok, "runtime: extreme vertical mouse drag both ways",
		"Pitch clamps to [%.0f°, %.0f°]; camera has no roll" % [cam.min_pitch_deg, cam.max_pitch_deg],
		"low=%.2f° (arm %.2f°), high=%.2f° (arm %.2f°), camera right-vector y=%.6f" % [low, low_arm, high, high_arm, roll])


func t_g11() -> void:
	await _reset(Vector3(0, 0, 4), 180.0)
	for i in 30:
		_mouse_button(MOUSE_BUTTON_WHEEL_UP, true)
		_mouse_button(MOUSE_BUTTON_WHEEL_UP, false)
	await _flush()
	await _frames(60)
	var tmin := cam.target_distance_m
	var dmin := cam.get_effective_distance()
	for i in 30:
		_mouse_button(MOUSE_BUTTON_WHEEL_DOWN, true)
		_mouse_button(MOUSE_BUTTON_WHEEL_DOWN, false)
	await _flush()
	await _frames(_seconds(2.0))
	var tmax := cam.target_distance_m
	var dmax := cam.get_effective_distance()
	var ok: bool = is_equal_approx(tmin, 1.5) and is_equal_approx(tmax, 8.0) and absf(dmin - 1.5) < 0.1 and absf(dmax - 8.0) < 0.1
	_record("G11", ok, "runtime: 30 wheel-up then 30 wheel-down events in open space",
		"Zoom target clamps to 1.5–8.0 m and the camera reaches it",
		"min target=%.2f effective=%.3f; max target=%.2f effective=%.3f" % [tmin, dmin, tmax, dmax],
		{}, "Effective distance includes spring-arm margin/probe radius effects.")
	cam.target_distance_m = cam.default_distance_m


func t_g12() -> void:
	# Column occupies x,z in [5.4, 6.6]; camera behind the player (+Z) at yaw 0.
	await _reset(Vector3(6, 0, 3.5), 0.0)
	await _frames(10)
	var obstructed := cam.get_effective_distance()
	var cpos := cam.camera.global_position
	var inside := cpos.x > 5.4 and cpos.x < 6.6 and cpos.z > 5.4 and cpos.z < 6.6 and cpos.y < 4.0
	cam.yaw_deg = 90.0
	var samples: Array[float] = []
	for i in _seconds(1.5):
		await physics_frame
		samples.append(cam.get_effective_distance())
	var first_jump := samples[0] - obstructed
	var monotonic := true
	for i in range(1, samples.size()):
		if samples[i] < samples[i - 1] - 1e-3:
			monotonic = false
	var recovered := samples[-1]
	var frames_to_recover := samples.find(samples.filter(func(s): return s > cam.default_distance_m - 0.1).front()) if samples.any(func(s): return s > cam.default_distance_m - 0.1) else -1
	var ok: bool = obstructed < 2.2 and not inside and recovered > cam.default_distance_m - 0.1 and monotonic and first_jump < 0.5
	_record("G12", ok, "runtime: camera behind a 4 m column, then orbit to clear side",
		"Arm retracts in front of the column, then extends smoothly (not instantly) back to 4.5 m",
		"obstructed distance=%.3f, camera inside column=%s, first-frame growth=%.3f m, monotonic=%s, recovered=%.3f after %d frames" % [obstructed, inside, first_jump, monotonic, recovered, frames_to_recover])


func t_g13() -> void:
	var ev := {}
	var ok: bool = (cam.spring_arm.collision_mask & player.collision_layer) == 0
	for setup in [[-20.0, 4.5], [-65.0, 1.5], [25.0, 1.5], [-20.0, 1.5]]:
		await _reset(Vector3(0, 0, 4), 180.0)
		cam.pitch_deg = setup[0]
		cam.target_distance_m = setup[1]
		await _frames(_seconds(1.0))
		var hit := cam.spring_arm.get_hit_length()
		ev["pitch%d_dist%.1f" % [setup[0], setup[1]]] = {"hit_length": snappedf(hit, 1e-3), "effective": snappedf(cam.get_effective_distance(), 1e-3)}
		# Pitch +25 at 1.5 m is still above the ground, so nothing should hit.
		ok = ok and hit >= setup[1] - 0.01
	_record("G13", ok, "runtime: open space, several pitch/zoom combos; mask check",
		"Spring arm never shortens because of the player's own capsule",
		"arm mask=%d player layer=%d; %s" % [cam.spring_arm.collision_mask, player.collision_layer, JSON.stringify(ev)], ev)
	cam.pitch_deg = cam.initial_pitch_deg
	cam.target_distance_m = cam.default_distance_m


func t_g14() -> void:
	await _reset(Vector3(0, 0, 4), 0.0)
	var headless := DisplayServer.get_name() == "headless"
	_mouse_button(MOUSE_BUTTON_RIGHT, true)
	await _flush()
	var captured_on_press := Input.mouse_mode == Input.MOUSE_MODE_CAPTURED
	_mouse_button(MOUSE_BUTTON_RIGHT, false)
	await _flush()
	var released_on_up := Input.mouse_mode == Input.MOUSE_MODE_VISIBLE
	_mouse_button(MOUSE_BUTTON_RIGHT, true)
	await _flush()
	var captured_again := Input.mouse_mode == Input.MOUSE_MODE_CAPTURED
	_key(KEY_NONE, true, false, KEY_ESCAPE)
	await _flush()
	_key(KEY_NONE, false, false, KEY_ESCAPE)
	await _flush()
	var released_by_esc := Input.mouse_mode == Input.MOUSE_MODE_VISIBLE
	var still_running := is_instance_valid(main) and main.is_inside_tree()
	_mouse_button(MOUSE_BUTTON_RIGHT, false)
	await _flush()
	var actual := "display=%s captured_on_rmb=%s released_on_rmb_up=%s captured_again=%s released_by_escape=%s game_still_running=%s orbiting_after_esc=%s" % [DisplayServer.get_name(), captured_on_press, released_on_up, captured_again, released_by_esc, still_running, cam.is_orbiting]
	if headless:
		_record("G14", false, "runtime (headless)", "Escape releases captured mouse", actual, {},
			"Headless display server has no pointer; capture cannot occur. See the Xvfb run.", "NOT_RUN")
		return
	var ok: bool = captured_on_press and released_on_up and captured_again and released_by_esc and still_running
	_record("G14", ok, "runtime (X11 display): RMB press/release and Escape key events",
		"RMB captures, release frees, Escape frees without quitting", actual, {},
		"Xvfb X server, not a desktop session; browser pointer-lock untested.")


func t_g15() -> void:
	entry_log.clear()
	await _reset(Vector3(0, 0, 6), 0.0)
	_key(KEY_F, true)
	await _flush()
	_key(KEY_F, false)
	await _flush()
	var far_count := entry_log.size()
	var far_target := player.interaction.current_target
	await _reset(Vector3(2.8, 0, -4), 0.0)
	player.visual_root.rotation.y = -PI / 2.0  # face east, toward the door
	await _frames(60)
	var near_target := player.interaction.current_target
	var near_no_press := entry_log.size()
	var prompt_visible := false
	if near_target:
		for c in near_target.get_children(true):
			if c is Label3D:
				prompt_visible = c.visible
	var ok: bool = far_count == 0 and far_target == null and near_no_press == 0 and near_target != null and near_target is BusinessEntrance and prompt_visible
	_record("G15", ok, "runtime: F pressed far from doors; then 60 frames idle next to door without pressing",
		"No emission without proximity, none from proximity alone; target + prompt shown when near",
		"far: emissions=%d target=%s; near (no press): emissions=%d target=%s prompt_visible=%s" % [far_count, far_target, near_no_press, (near_target as BusinessEntrance).business_id if near_target is BusinessEntrance else "null", prompt_visible])


func t_g16() -> void:
	entry_log.clear()
	var lukes := main.world.get_node("LukesEntrance") as BusinessEntrance
	var direct: Array[String] = []
	var cb := func(id: String): direct.append(id)
	lukes.entry_requested.connect(cb)
	# Real F key press, OS key-repeat echoes, release.
	_key(KEY_F, true)
	await _flush()
	for i in 5:
		_key(KEY_F, true, true)
		await _flush()
	_key(KEY_F, false)
	await _flush()
	var after_press := entry_log.duplicate()
	# Same-frame double call must not double-emit.
	await _frames(30)
	var a := player.interaction.try_interact()
	var b := player.interaction.try_interact()
	var after_double := entry_log.size()
	lukes.entry_requested.disconnect(cb)
	# Binder-created entrance from a plain Marker3D.
	entry_log.clear()
	await _reset(Vector3(-4.3, 0.15, 4), 0.0)
	player.visual_root.rotation.y = PI / 2.0  # face west
	await _frames(30)
	_key(KEY_F, true)
	await _flush()
	_key(KEY_F, false)
	await _flush()
	var binder := entry_log.duplicate()
	var ok: bool = after_press == ["lukes"] and direct.size() >= 1 and direct[0] == "lukes" and a and not b and after_double == 2 and binder == ["test_shop"]
	_record("G16", ok, "runtime: one F press + 5 echo events; two try_interact() in one frame; binder marker",
		"Exactly one entry_requested(\"lukes\") per press; echoes and same-frame repeats ignored; marker-bound entrance emits its own ID",
		"after press+echoes=%s; same-frame calls accepted=[%s,%s] total=%d; binder entrance=%s" % [after_press, a, b, after_double, binder])


func t_g17() -> void:
	var player_script_before := FileAccess.get_md5("res://player/player.gd")
	await _start_main(load(ALT_WORLD))
	var spawn := main.world.get_node("PlayerSpawn") as Marker3D
	await _frames(60)
	var pos_ok := player != null and _flat(player.global_position - spawn.global_position).length() < 0.01 and absf(player.global_position.y - 1.0) < 0.03 and player.is_on_floor()
	var yaw := rad_to_deg(player.visual_root.rotation.y)
	var sf := -spawn.global_basis.z
	var expected_yaw := rad_to_deg(atan2(-sf.x, -sf.z))
	var alt_cam_yaw := cam.yaw_deg
	var alt_entrances := main.world.find_children("*", "BusinessEntrance", true, false).size()
	var alt_actual := "player=%s on_floor=%s marker_yaw=%.1f visual_yaw=%.1f camera_yaw=%.1f entrances bound=%d" % [_v(player.global_position) if player else "null", player.is_on_floor() if player else false, expected_yaw, yaw, cam.yaw_deg if cam else 0.0, alt_entrances]
	await _start_main(load(NO_SPAWN_WORLD))
	var diag := main.startup_error
	var no_player := main.player == null
	var ok: bool = pos_ok and absf(wrapf(yaw - expected_yaw, -180, 180)) < 0.5 and absf(wrapf(alt_cam_yaw - expected_yaw, -180, 180)) < 0.5 and absf(expected_yaw) > 45.0 and alt_entrances == 1 and no_player and diag.contains("PlayerSpawn") \
		and FileAccess.get_md5("res://player/player.gd") == player_script_before
	_record("G17", ok, "runtime: Main with world_scene replaced by alt fixture (raised floor, rotated spawn) and by a world lacking PlayerSpawn",
		"Player spawns on the substitute world's marker with its heading; missing spawn gives explicit diagnostic and no player",
		"alt: %s; no-spawn: player_spawned=%s diagnostic='%s'" % [alt_actual, not no_player, diag], {},
		"Real Broome/Orchard world not available on this branch.")


func t_g19() -> void:
	var setting := str(ProjectSettings.get_setting("rendering/renderer/rendering_method"))
	var active := RenderingServer.get_current_rendering_method()
	var ok: bool = setting == "gl_compatibility" and (active == "gl_compatibility" or DisplayServer.get_name() == "headless")
	_record("G19", ok, "runtime: ProjectSettings + RenderingServer.get_current_rendering_method()",
		"Compatibility renderer configured (and active when a display exists)",
		"setting=%s active=%s display=%s" % [setting, active, DisplayServer.get_name()])


func _write_report() -> void:
	var path := report_path if report_path.begins_with("user://") or report_path.begins_with("/") else ProjectSettings.globalize_path("res://").path_join(report_path)
	var f := FileAccess.open(path, FileAccess.WRITE)
	if f == null:
		push_error("[tests] cannot write report to %s" % path)
		return
	f.store_string(JSON.stringify({
		"engine": Engine.get_version_info().string,
		"display": DisplayServer.get_name(),
		"renderer": RenderingServer.get_current_rendering_method(),
		"physics_ticks_per_second": Engine.physics_ticks_per_second,
		"results": results,
	}, "  "))
	print("[tests] report: %s" % path)
