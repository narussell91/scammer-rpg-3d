extends Node

## Browser-only check. Idle unless the page passes --m03-probe.
## Desktop play and the headless suites do not pass that argument.


const IDS: Array[String] = ["lukes", "bar_valentina", "sunday_to_sunday", "dudleys", "kallmeyer"]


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
	# Leave a few seconds for the page to exercise keyboard movement first.
	await get_tree().create_timer(6.0).timeout
	var main := get_parent().get_parent() as Main
	if main == null or main.player == null:
		print("[M03-PROBE] player_missing")
		return
	var got: Array[String] = []
	main.entry_requested.connect(func(business_id: String) -> void: got.append(business_id))
	for id in IDS:
		var marker := get_parent().get_node_or_null("Entrances/" + id) as Marker3D
		if marker == null:
			print("[M03-PROBE] missing ", id)
			continue
		_stand(main.player, marker)
		var accepted := false
		for _i in 10:
			await get_tree().physics_frame
			if main.player.interaction.try_interact() and main.last_entry_request == id:
				accepted = true
				break
		print("[M03-PROBE] interact ", id, " accepted ", accepted)
	print("[M03-PROBE] signals ", ",".join(got))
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
	print("[M03-PROBE] fps_median ", fps, " frames ", samples.size(), " p95_ms ", samples[int(samples.size() * 0.95)])


func _stand(player: Player, marker: Marker3D) -> void:
	var basis := marker.global_transform.basis
	var space := player.get_world_3d().direct_space_state
	var options: Array[Vector3] = [basis.z, -basis.z, basis.x, -basis.x]
	for direction in options:
		var flat := Vector3(direction.x, 0.0, direction.z)
		if flat.length_squared() < 0.01:
			continue
		flat = flat.normalized()
		var feet := marker.global_position + flat * 1.2
		var query := PhysicsRayQueryParameters3D.create(feet + Vector3(0, 3, 0), feet + Vector3(0, -4, 0))
		query.collision_mask = 1
		var hit := space.intersect_ray(query)
		if hit.is_empty():
			continue
		var ground: Vector3 = hit.position
		if ground.y < -0.2 or ground.y > 0.6:
			continue
		player.global_position = Vector3(feet.x, ground.y + 0.05, feet.z)
		player.velocity = Vector3.ZERO
		return
	player.global_position = marker.global_position + Vector3(0, 0.2, 1.2)
	player.velocity = Vector3.ZERO
