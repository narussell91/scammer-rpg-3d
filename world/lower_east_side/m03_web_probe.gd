extends Node

## Browser-only check. Idle unless the page passes --m03-probe.
## Desktop play and the headless suites do not pass that argument.
## The page should also pass --save-path=user://integration_m03/web_coffee.json
## so the coffee-run save stays off the default slot.


const IDS: Array[String] = ["lukes", "bar_valentina", "sunday_to_sunday", "dudleys", "kallmeyer"]
const QUEST := "luke_intro_favor"


func _ready() -> void:
	if not _enabled():
		return
	_run()


func _enabled() -> bool:
	for arg in OS.get_cmdline_user_args():
		if arg == "--m03-probe":
			return true
	return false


func _run() -> void:
	var main := await _wait_main()
	if main == null or main.player == null:
		print("[M03-PROBE] player_missing")
		return
	var origin := main.player.global_position
	print("[M03-PROBE] ready persistent ", OS.is_userfs_persistent(), " storefronts ", _storefront_count())
	var env_node := get_parent().get_node_or_null(^"Environment/WorldEnvironment") as WorldEnvironment
	var fog_on := false
	var sky_mode := -1
	if env_node != null and env_node.environment != null:
		fog_on = env_node.environment.fog_enabled
		sky_mode = env_node.environment.background_mode
	print("[M03-PROBE] fog_enabled ", fog_on, " background_mode ", sky_mode, " textures ", int(Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED)))
	# Window for a real browser key and mouse event before the scripted route.
	await get_tree().create_timer(8.0).timeout
	var moved := main.player.global_position.distance_to(origin)
	print("[M03-PROBE] moved ", snappedf(moved, 0.01))
	await _quest(main)
	await _entrances(main)
	await _fps()


func _wait_main() -> Main:
	for _i in 600:
		var main := get_parent().get_parent() as Main
		if main != null and main.player != null:
			return main
		await get_tree().process_frame
	return null


func _storefront_count() -> int:
	var n := 0
	for node in get_parent().find_children("*", "Node", true, false):
		if str(node.name).begins_with("BusinessAsset_"):
			n += 1
	return n


func _quest(main: Main) -> void:
	var director := main.get_node_or_null(^"Gameplay") as GameplayDirector
	if director == null:
		print("[M03-PROBE] quest director_missing")
		return
	for _i in 300:
		if director.active or director.inactive_reason != "not started":
			break
		await get_tree().physics_frame
	if not director.active:
		print("[M03-PROBE] quest inactive ", director.inactive_reason)
		return
	var st := director.state
	var rewards := [0]
	st.reward_granted.connect(func(_q, _r): rewards[0] += 1)
	print("[M03-PROBE] boot stage ", st.stage(QUEST), " cash ", st.cash, " luke ", st.get_reputation("luke"), " save ", director.save_path)
	if st.stage(QUEST) >= 3:
		await _confirm_reload(main, director, rewards[0])
		return
	var player := main.player
	var cam: CameraController = player.camera_controller
	var luke: Node3D = director.npcs["luke"]
	var obj: Node3D = director.objectives[QUEST]
	var corner := Vector3(-9.12, 0.15, 3.72)
	var to_luke := await _walk_to(player, cam, _stand_point(luke), 0.45, 18.0)
	await _frames(8)
	await _tap(KEY_F)
	await _choose(1)
	await _choose(1)
	var accepted: bool = st.stage(QUEST) == 1
	var to_corner := await _walk_to(player, cam, corner, 0.8, 22.0)
	var to_sunday := await _walk_to(player, cam, _stand_point(obj), 0.45, 28.0)
	await _frames(8)
	await _tap(KEY_F)
	var picked: bool = st.stage(QUEST) == 2 and int(st.inventory.count("coffee_token")) == 1
	var back_corner := await _walk_to(player, cam, corner, 0.8, 28.0)
	var back_luke := await _walk_to(player, cam, _stand_point(luke), 0.45, 22.0)
	await _frames(8)
	await _tap(KEY_F)
	await _choose(1)
	await _choose(1)
	var rewarded: bool = st.stage(QUEST) == 3 and st.cash == 25 and st.get_reputation("luke") == 30 and int(st.inventory.count("coffee_token")) == 0 and int(rewards[0]) == 1
	await _frames(12)
	await _tap(KEY_F)
	var after: bool = director.is_dialogue_open() and director.runner.node_id == "after"
	await _tap(KEY_ENTER)
	await _frames(6)
	var no_second: bool = int(rewards[0]) == 1 and st.cash == 25
	await _tap(KEY_F5)
	await _frames(20)
	var saved: bool = FileAccess.file_exists(director.save_path) and director.feedback_log.has("Game saved")
	if OS.has_feature("web"):
		await get_tree().create_timer(2.0).timeout
	print("[M03-PROBE] quest to_luke ", to_luke, " accepted ", accepted, " to_corner ", to_corner, " to_sunday ", to_sunday, " picked ", picked, " back_corner ", back_corner, " back_luke ", back_luke, " rewarded ", rewarded, " after ", after, " no_second ", no_second, " saved ", saved, " cash ", st.cash, " luke ", st.get_reputation("luke"), " rewards ", rewards[0])


func _confirm_reload(main: Main, director: GameplayDirector, rewards_before: int) -> void:
	var st := director.state
	var player := main.player
	var luke: Node3D = director.npcs["luke"]
	var walked := await _walk_to(player, player.camera_controller, _stand_point(luke), 0.45, 22.0)
	await _frames(8)
	await _tap(KEY_F)
	var after: bool = director.is_dialogue_open() and director.runner.node_id == "after"
	await _tap(KEY_ENTER)
	await _frames(6)
	var clean: bool = rewards_before == 0 and st.cash == 25 and st.get_reputation("luke") == 30 and st.stage(QUEST) == 3
	print("[M03-PROBE] reload walked ", walked, " after ", after, " clean ", clean, " stage ", st.stage(QUEST), " cash ", st.cash, " luke ", st.get_reputation("luke"))


func _entrances(main: Main) -> void:
	var got: Array[String] = []
	main.entry_requested.connect(func(business_id: String) -> void: got.append(business_id))
	for id in IDS:
		var marker := get_parent().get_node_or_null("Entrances/" + id) as Marker3D
		if marker == null:
			print("[M03-PROBE] missing ", id)
			continue
		_stand(main.player, marker)
		var accepted := false
		for _i in 16:
			await get_tree().physics_frame
			if _target_id(main.player) == id:
				break
		if _target_id(main.player) == id:
			accepted = main.player.interaction.try_interact() and main.last_entry_request == id
		if not accepted:
			accepted = await _nudge(main, marker, id)
		print("[M03-PROBE] interact ", id, " accepted ", accepted, " target ", _target_id(main.player))
	print("[M03-PROBE] signals ", ",".join(got))


func _target_id(player: Player) -> String:
	var target := player.interaction.current_target
	if target is BusinessEntrance:
		return (target as BusinessEntrance).business_id
	if target == null:
		return ""
	return str(target.name)


func _nudge(main: Main, marker: Marker3D, id: String) -> bool:
	var basis := marker.global_transform.basis
	var offsets: Array[Vector3] = [basis.z, -basis.z, basis.x, -basis.x, Vector3.ZERO]
	for offset in offsets:
		var flat := Vector3(offset.x, 0.0, offset.z)
		if flat.length_squared() > 0.01:
			flat = flat.normalized() * 0.7
		main.player.global_position = marker.global_position + Vector3(flat.x, 0.05, flat.z)
		main.player.velocity = Vector3.ZERO
		if flat.length_squared() > 0.01:
			main.player.camera_controller.yaw_deg = rad_to_deg(atan2(-flat.x, -flat.z))
		for _i in 8:
			await get_tree().physics_frame
		if _target_id(main.player) == id and main.player.interaction.try_interact() and main.last_entry_request == id:
			return true
	return false


func _fps() -> void:
	var samples: Array[float] = []
	var elapsed := 0.0
	while elapsed < 3.0:
		var started := Time.get_ticks_usec()
		await get_tree().process_frame
		var ms := float(Time.get_ticks_usec() - started) / 1000.0
		samples.append(ms)
		elapsed += ms / 1000.0
	samples.sort()
	var median: float = samples[samples.size() / 2]
	var fps := 1000.0 / median if median > 0.0 else 0.0
	print("[M03-PROBE] fps_median ", snappedf(fps, 0.1), " frames ", samples.size(), " p95_ms ", snappedf(samples[int(samples.size() * 0.95)], 0.001))
	print("[M03-PROBE] done")


func _stand(player: Player, marker: Marker3D) -> void:
	var basis := marker.global_transform.basis
	var space := player.get_world_3d().direct_space_state
	var options: Array[Vector3] = [basis.z, -basis.z, basis.x, -basis.x]
	for direction in options:
		var flat := Vector3(direction.x, 0.0, direction.z)
		if flat.length_squared() < 0.01:
			continue
		flat = flat.normalized()
		var feet := marker.global_position + flat * 2.2
		var query := PhysicsRayQueryParameters3D.create(feet + Vector3(0, 3, 0), feet + Vector3(0, -4, 0))
		query.collision_mask = 1
		var hit: Dictionary = space.intersect_ray(query)
		if hit.is_empty():
			continue
		var ground: Vector3 = hit.position
		if ground.y < -0.2 or ground.y > 0.6:
			continue
		player.global_position = Vector3(feet.x, ground.y + 0.05, feet.z)
		player.velocity = Vector3.ZERO
		player.camera_controller.yaw_deg = rad_to_deg(atan2(-flat.x, -flat.z))
		return
	player.global_position = marker.global_position + Vector3(0, 0.2, 1.2)
	player.velocity = Vector3.ZERO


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
			await _frames(6)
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
		await get_tree().physics_frame
		if player.global_position.distance_to(last) < 0.012:
			stuck += 1
		else:
			stuck = 0
			last = player.global_position
	_release()
	print("[M03-PROBE] short ", player.global_position.snappedf(0.1), " target ", target.snappedf(0.1))
	return false


func _release() -> void:
	for action in [&"move_forward", &"move_backward", &"move_left", &"move_right"]:
		Input.action_release(action)


func _frames(n: int) -> void:
	for _i in n:
		await get_tree().physics_frame


func _key(physical: int, pressed: bool) -> void:
	var ev := InputEventKey.new()
	ev.physical_keycode = physical as Key
	ev.keycode = physical as Key
	ev.pressed = pressed
	Input.parse_input_event(ev)


func _tap(physical: int) -> void:
	_key(physical, true)
	await get_tree().process_frame
	await get_tree().physics_frame
	_key(physical, false)
	await get_tree().process_frame
	await get_tree().physics_frame
	await _frames(2)


func _choose(n: int) -> void:
	await _tap(KEY_1 + n - 1)
	await _frames(3)
