extends SceneTree
## godot --headless --fixed-fps 60 -s tests/world/validate_m06.gd -- --new-game --save-path=user://m06_smoke.json

var failures: Array[String] = []


func _initialize() -> void:
	run.call_deferred()


func check(ok: bool, message: String) -> void:
	if not ok:
		failures.append(message)
		push_error(message)


func run() -> void:
	var main := (load("res://game/main.tscn") as PackedScene).instantiate() as Main
	root.add_child(main)
	for i in 15:
		await physics_frame
	if main.world == null or main.player == null:
		quit(1)
		return
	var player := main.player
	var gameplay := main.get_node("Gameplay") as GameplayDirector
	check(gameplay.active and gameplay.npcs.size() == 6, "Staff spawn")
	check(gameplay.objectives.size() == 1, "Coffee Run proxy")
	check(player.is_on_floor(), "Player spawn")
	var markers := main.world.get_node("Entrances")
	check(markers.get_child_count() == 10, "Entrance count")
	# Walk across Broome under ordinary player physics. Include both curbs.
	player.camera_controller.yaw_deg = 0.0
	Input.action_press("move_forward")
	var road := false
	for i in 210:
		await physics_frame
		road = road or player.position.y < -0.10
	Input.action_release("move_forward")
	check(road and player.position.z < -5.0 and absf(player.position.y) < 0.04, "Curb crossing %s" % player.position)
	for marker: Marker3D in markers.get_children():
		var spot := marker.global_transform
		spot.origin += spot.basis.z * 0.12 + Vector3.UP * 0.03
		player.place_at(spot)
		for i in 10:
			await physics_frame
		check(player.is_on_floor(), "No floor at " + marker.name)
		check(player.test_move(player.global_transform, -spot.basis.z * 0.7), "Missing wall at " + marker.name)
		var target := player.interaction.current_target as BusinessEntrance
		check(target != null and target.business_id == str(marker.name), "Target at " + marker.name)
		if target != null:
			check(player.interaction.try_interact() and main.last_entry_request == str(marker.name), "Interaction at " + marker.name)
	print("M06 checks completed, failures ", failures.size())
	main.queue_free()
	await process_frame
	quit(0 if failures.is_empty() else 1)
