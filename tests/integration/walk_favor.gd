extends SceneTree

## Walks the Coffee Run on Broome and Orchard. Saves go to an isolated folder.


const Q := "luke_intro_favor"
const SAVE := "user://integration_m03/coffee_run.json"


func _initialize() -> void:
	DisplayServer.window_set_size(Vector2i(1280, 720))
	var out := "res://docs/integration/m03/screenshots"
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(out))
	var report := {}
	var main := (load("res://game/main.tscn") as PackedScene).instantiate() as Main
	var director := main.get_node(^"Gameplay") as GameplayDirector
	director.save_path = SAVE
	director.autoload_save = false
	root.add_child(main)
	for _i in 240:
		await physics_frame
		if director.active or director.inactive_reason != "not started":
			break
	var player := main.player
	report["active"] = director.active
	report["world"] = main.world.scene_file_path if main.world else ""
	if not director.active or player == null:
		report["inactive"] = director.inactive_reason
		_write(report)
		quit(1)
		return
	var cam: CameraController = player.camera_controller
	var st := director.state
	var rewards := [0]
	st.reward_granted.connect(func(_q, _r): rewards[0] += 1)
	var luke: Node3D = director.npcs["luke"]
	var obj: Node3D = director.objectives[Q]
	report["spawn"] = _v(player.global_position)
	# Sidewalk around the corner, then the pickup. Straight through the block
	# hits the footprint.
	var corner := Vector3(-9.12, 0.15, 3.72)
	report["to_luke"] = await _walk_to(player, cam, _stand_point(luke), 0.4, 18.0)
	await _frames(10)
	report["luke_targeted"] = player.interaction.current_target == luke
	await _tap(KEY_F)
	await _choose(1)
	await _choose(1)
	report["accepted"] = st.stage(Q) == 1
	await _shot(out, "quest_accepted")
	report["to_corner"] = await _walk_to(player, cam, corner, 0.8, 22.0)
	report["to_sunday"] = await _walk_to(player, cam, _stand_point(obj), 0.4, 28.0)
	await _frames(10)
	report["pickup_targeted"] = player.interaction.current_target == obj
	await _tap(KEY_F)
	report["picked_up"] = st.stage(Q) == 2 and st.inventory.count("coffee_token") == 1
	await _shot(out, "quest_pickup")
	report["back_corner"] = await _walk_to(player, cam, corner, 0.8, 28.0)
	report["back_luke"] = await _walk_to(player, cam, _stand_point(luke), 0.4, 22.0)
	await _frames(10)
	await _tap(KEY_F)
	await _choose(1)
	await _choose(1)
	report["rewarded"] = st.stage(Q) == 3 and st.cash == 25 and st.get_reputation("luke") == 30 and st.inventory.count("coffee_token") == 0
	report["reward_count"] = rewards[0]
	await _shot(out, "quest_reward")
	await _frames(20)
	await _tap(KEY_F)
	report["after_node"] = director.is_dialogue_open() and director.runner.node_id == "after"
	await _tap(KEY_ENTER)
	await _frames(8)
	report["no_second_reward"] = rewards[0] == 1 and st.cash == 25 and st.get_reputation("luke") == 30
	await _tap(KEY_F5)
	await _frames(8)
	report["saved"] = FileAccess.file_exists(SAVE) and director.feedback_log.has("Game saved")
	main.queue_free()
	await physics_frame
	var main2 := (load("res://game/main.tscn") as PackedScene).instantiate() as Main
	var director2 := main2.get_node(^"Gameplay") as GameplayDirector
	director2.save_path = SAVE
	director2.autoload_save = true
	root.add_child(main2)
	for _i in 240:
		await physics_frame
		if director2.active or director2.inactive_reason != "not started":
			break
	var st2 := director2.state
	var rewards2 := [0]
	st2.reward_granted.connect(func(_q, _r): rewards2[0] += 1)
	report["reloaded_stage"] = st2.stage(Q)
	report["reloaded_cash"] = st2.cash
	report["reloaded_luke"] = st2.get_reputation("luke")
	var player2 := main2.player
	var luke2: Node3D = director2.npcs["luke"]
	report["reload_walk"] = await _walk_to(player2, player2.camera_controller, _stand_point(luke2), 0.4, 20.0)
	await _frames(8)
	await _tap(KEY_F)
	report["reload_after"] = director2.is_dialogue_open() and director2.runner.node_id == "after"
	await _tap(KEY_ENTER)
	await _frames(6)
	report["no_duplicate_after_load"] = rewards2[0] == 0 and st2.cash == 25 and st2.get_reputation("luke") == 30 and st2.stage(Q) == 3
	await _shot(out, "quest_reloaded")
	var failed: Array = []
	for key in report.keys():
		if typeof(report[key]) == TYPE_BOOL and report[key] == false:
			failed.append(key)
	report["failed"] = failed
	report["player_end"] = _v(player2.global_position)
	_write(report)
	print("WALK ", JSON.stringify(report))
	quit(0 if failed.is_empty() else 1)


func _stand_point(node: Node3D) -> Vector3:
	var fwd := -node.global_basis.z
	fwd.y = 0.0
	if fwd.length() < 0.01:
		fwd = Vector3(0, 0, 1)
	return node.global_position + fwd.normalized() * 0.85


func _walk_to(player: Player, cam: CameraController, target: Vector3, tol: float, timeout_s: float) -> bool:
	cam.yaw_deg = 0.0
	var stuck := 0
	var slide := 0
	var last := player.global_position
	for _i in int(timeout_s * Engine.physics_ticks_per_second):
		var d := target - player.global_position
		d.y = 0.0
		if d.length() < tol:
			_release()
			await _frames(8)
			return true
		var dir := d.normalized()
		if slide > 0:
			dir = Vector3(-dir.z, 0.0, dir.x)
			slide -= 1
		elif stuck > 25:
			slide = 20
			stuck = 0
		var s := clampf(d.length() / 0.6, 0.4, 1.0)
		Input.action_press(&"move_right", maxf(dir.x, 0.0) * s)
		Input.action_press(&"move_left", maxf(-dir.x, 0.0) * s)
		Input.action_press(&"move_backward", maxf(dir.z, 0.0) * s)
		Input.action_press(&"move_forward", maxf(-dir.z, 0.0) * s)
		await physics_frame
		if player.global_position.distance_to(last) < 0.012:
			stuck += 1
		else:
			stuck = 0
			last = player.global_position
	_release()
	print("WALK_SHORT ", player.global_position.snappedf(0.1), " target ", target.snappedf(0.1))
	return false


func _release() -> void:
	for a in [&"move_forward", &"move_backward", &"move_left", &"move_right"]:
		Input.action_release(a)


func _frames(n: int) -> void:
	for _i in n:
		await physics_frame


func _key(physical: int, pressed: bool) -> void:
	var ev := InputEventKey.new()
	ev.physical_keycode = physical as Key
	ev.keycode = physical as Key
	ev.pressed = pressed
	Input.parse_input_event(ev)


func _tap(physical: int) -> void:
	_key(physical, true)
	await process_frame
	await physics_frame
	_key(physical, false)
	await process_frame
	await physics_frame
	await _frames(2)


func _choose(n: int) -> void:
	await _tap(KEY_1 + n - 1)
	await _frames(3)


func _shot(output: String, id: String) -> void:
	for _i in 4:
		await process_frame
	var image := root.get_viewport().get_texture().get_image()
	var err := image.save_png(output.path_join(id + "_godot.png"))
	print("WROTE ", id, " ", image.get_width(), "x", image.get_height(), " err ", err)


func _v(p: Vector3) -> Array:
	return [snappedf(p.x, 0.01), snappedf(p.y, 0.01), snappedf(p.z, 0.01)]


func _write(report: Dictionary) -> void:
	var path := "res://docs/integration/m03/walk_favor.json"
	var handle := FileAccess.open(path, FileAccess.WRITE)
	handle.store_string(JSON.stringify(report, "  "))
	handle.close()
