extends SceneTree
## M08 coordinates account for variable road widths. Run with --fixed-fps 60 and --new-game. Test the route without teleporting.

var failed := false


func _initialize() -> void:
	run.call_deferred()


func check(ok: bool, message: String) -> void:
	if not ok:
		push_error(message)
		failed = true


func run() -> void:
	var main := (load("res://game/main.tscn") as PackedScene).instantiate() as Main
	root.add_child(main)
	for i in 15:
		await physics_frame
	if main.world == null or main.player == null:
		quit(1)
		return
	var markers := main.world.get_node("Entrances")
	var p := main.player
	var expected := {
		"lukes": Vector2(-17.48,6.45), "dudleys": Vector2(-6.45,9.84),
		"bar_valentina": Vector2(-6.45,15.43), "kallmeyer": Vector2(-6.45,21.95),
		"sunday_to_sunday": Vector2(6.45,8.33), "colbo": Vector2(-6.45,198.49),
		"scarrs": Vector2(-6.45,286.71), "leisure_centre": Vector2(60.03,230.45),
		"corner_cafe": Vector2(54.22,327.55), "narrow_bar": Vector2(62.8,327.55)
	}
	for id in expected:
		var m := markers.get_node_or_null(NodePath(id)) as Marker3D
		check(m != null and Vector2(m.position.x,m.position.z).distance_to(expected[id]) < 0.02, id)
	check(main.world.get_node("Collision").find_children("Block*", "CollisionShape3D", false, false).size() == 12, "Block count")
	Input.action_press("sprint")
	for dest: Vector2 in [Vector2(-5.55,4.4), Vector2(-5.55,328.55), Vector2(62.8,328.55), Vector2(62.8,345.5)]:
		Input.action_press("move_forward")
		for i in 4000:
			var delta := dest - Vector2(p.position.x,p.position.z)
			if delta.length() < 0.68:
				break
			p.camera_controller.yaw_deg = rad_to_deg(atan2(-delta.x,-delta.y))
			await physics_frame
		Input.action_release("move_forward")
		for j in 20:
			await physics_frame
		print("Reached ",p.position)
		check(dest.distance_to(Vector2(p.position.x,p.position.z)) < 0.4 and p.is_on_floor(), "Route to %s" % dest)
		if failed:
			break
	Input.action_release("sprint")
	main.queue_free()
	await process_frame
	quit(1 if failed else 0)

