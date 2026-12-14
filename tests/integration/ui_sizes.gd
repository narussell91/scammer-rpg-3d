extends SceneTree

## Windowed check that the status and dialogue panels fit 1280x720 and 640x360
## on the real Broome and Orchard scene.


func _initialize() -> void:
	var main := (load("res://game/main.tscn") as PackedScene).instantiate() as Main
	var director := main.get_node(^"Gameplay") as GameplayDirector
	director.save_path = "user://integration_m03/ui.json"
	director.autoload_save = false
	root.add_child(main)
	for _i in 240:
		await physics_frame
		if director.active or director.inactive_reason != "not started":
			break
	var report := {"active": director.active, "world": main.world.scene_file_path if main.world else ""}
	if not director.active:
		_write(report)
		quit(1)
		return
	var player := main.player
	var luke: Node3D = director.npcs["luke"]
	var fwd := -luke.global_basis.z
	fwd.y = 0.0
	player.place_at(Transform3D(Basis.looking_at(-fwd.normalized(), Vector3.UP), luke.global_position + fwd.normalized() * 0.85))
	await _frames(15)
	_key(KEY_F, true)
	await process_frame
	await physics_frame
	_key(KEY_F, false)
	await _frames(8)
	report["dialogue_open"] = director.is_dialogue_open()
	var sizes := {}
	for sz in [Vector2i(1280, 720), Vector2i(640, 360)]:
		DisplayServer.window_set_size(sz)
		for _i in 30:
			await process_frame
		var vp := main.get_viewport()
		var vr := vp.get_visible_rect()
		var scale := UiScale.physical_per_logical(vp)
		var srect := director.status_panel.panel_rect()
		var drect := director.dialogue_panel.panel_rect()
		var sfont := director.status_panel.current_font_px() * scale
		var dfont := director.dialogue_panel.current_font_px() * scale
		var ok := vr.encloses(srect) and vr.encloses(drect) and not srect.intersects(drect) and sfont >= 12.5 and dfont >= 12.5
		sizes["%dx%d" % [sz.x, sz.y]] = {
			"ok": ok,
			"status_font_phys": snappedf(sfont, 0.1),
			"dialogue_font_phys": snappedf(dfont, 0.1),
			"window": [DisplayServer.window_get_size().x, DisplayServer.window_get_size().y],
			"view": [vr.size.x, vr.size.y],
			"status_rect": [srect.position.x, srect.position.y, srect.size.x, srect.size.y],
			"dialogue_rect": [drect.position.x, drect.position.y, drect.size.x, drect.size.y],
			"enclosed": [vr.encloses(srect), vr.encloses(drect)],
			"overlap": srect.intersects(drect),
		}
		var image := root.get_viewport().get_texture().get_image()
		image.save_png("res://docs/integration/m03/screenshots/ui_%d_%d_godot.png" % [sz.x, sz.y])
	report["sizes"] = sizes
	var failed := false
	for key in sizes.keys():
		if not sizes[key]["ok"]:
			failed = true
	_write(report)
	print("UI ", JSON.stringify(report))
	quit(0 if report["dialogue_open"] and not failed else 1)


func _frames(n: int) -> void:
	for _i in n:
		await physics_frame


func _key(physical: int, pressed: bool) -> void:
	var ev := InputEventKey.new()
	ev.physical_keycode = physical as Key
	ev.keycode = physical as Key
	ev.pressed = pressed
	Input.parse_input_event(ev)


func _write(report: Dictionary) -> void:
	var handle := FileAccess.open("res://docs/integration/m03/ui_sizes.json", FileAccess.WRITE)
	handle.store_string(JSON.stringify(report, "  "))
	handle.close()
