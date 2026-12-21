extends SceneTree
## Loads the test block through the real, unmodified game/main.tscn and walks
## the real player into a building.
##   godot --headless --path . --fixed-fps 60 -s res://tests/les_pipeline/walk_in_game.gd -- \
##     --world=res://tests/les_pipeline/scene/les_test_block.tscn --new-game --save-path=user://les_walk.json


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var main := (load("res://game/main.tscn") as PackedScene).instantiate() as Main
	root.add_child(main)
	for i in 20:
		await physics_frame
	var ok := main.player != null and main.world.name == "LesTestBlock"
	if ok:
		var block := main.world.get_node("Buildings") as LesBlockLoader
		var front := block.building_node("syn:slot_01").global_transform
		main.player.place_at(Transform3D(Basis.IDENTITY, front * Vector3(0, 0.1, 6)))
		var into := -front.basis.z
		main.player.camera_controller.yaw_deg = rad_to_deg(atan2(-into.x, -into.z))
		Input.action_press("move_forward")
		for i in 240:
			await physics_frame
		Input.action_release("move_forward")
		var local := front.affine_inverse() * main.player.global_position
		ok = local.z > 0.1 and local.z < 1.0 and absf(local.x) < 0.5 and main.player.is_on_floor()
		print("[les-walk] player stopped %.2f m in front of the facade, x %.2f, on floor %s" % [local.z, local.x, main.player.is_on_floor()])
	print("[les-walk] ", "PASS" if ok else "FAIL")
	main.queue_free()
	await process_frame
	quit(0 if ok else 1)
