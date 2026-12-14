extends SceneTree
## M04-QA external reproduction of the M03 status-panel resize anomaly.
## Production files are NOT modified. This script only instantiates
## res://game/main.tscn and reads public node properties.
##
## Recorded per step: window size, visible rect, StatusPanel PanelContainer
## rect, its Label size / minimum size / line count, font size, physical
## scale, and whether the panel is enclosed by the view and overlaps the
## dialogue panel. Saves are isolated under user://m04_qa/.
##
## Run (needs a display; headless reports NOT_RENDERED and exits 2):
##   godot --path . -s res://tests/visual/ui/status_panel_repro.gd -- --out=docs/qa/m04/status_panel/run.json [--world=res://...tscn] [--sequence=all]

const SAVE := "user://m04_qa/status_panel_repro.json"

var out_path := "user://m04_qa/status_panel_repro_result.json"
var world_path := ""
var shots_dir := ""
var steps: Array = []
var main: Main
var director: GameplayDirector


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="):
			out_path = a.substr(6)
		elif a.begins_with("--world="):
			world_path = a.substr(8)
		elif a.begins_with("--shots="):
			shots_dir = a.substr(8)
	_run.call_deferred()


func _run() -> void:
	var headless := DisplayServer.get_name() == "headless"
	DirAccess.make_dir_recursive_absolute("user://m04_qa")
	if FileAccess.file_exists(SAVE):
		DirAccess.remove_absolute(SAVE)
	DisplayServer.window_set_size(Vector2i(1280, 720))
	await _boot(false)
	if director == null or not director.active:
		_finish({"error": "gameplay director inactive: %s" % (director.inactive_reason if director else "no director")}, 1)
		return
	await _measure("A1_boot_1280_no_resize")
	# Same-size resize request (what ui_sizes.gd did first).
	DisplayServer.window_set_size(Vector2i(1280, 720))
	await _settle()
	await _measure("A2_same_size_request_1280")
	# Status text refresh without any resize (Tab twice re-runs build_text()).
	director.status_panel.toggle()
	director.status_panel.toggle()
	await _settle()
	await _measure("A3_after_refresh_toggle_1280")
	await _open_dialogue()
	await _measure("B1_dialogue_open_1280")
	DisplayServer.window_set_size(Vector2i(640, 360))
	await _settle()
	await _measure("B2_dialogue_open_640")
	DisplayServer.window_set_size(Vector2i(1280, 720))
	await _settle()
	await _measure("B3_dialogue_open_back_1280")
	director.close_dialogue()
	await _settle()
	await _measure("B4_dialogue_closed_1280")
	# Save, then load (F9 path: GameState.state_replaced -> StatusPanel.refresh).
	director.state.accept_quest("luke_intro_favor")
	await _settle()
	await _measure("C1_quest_accepted_1280")
	director.save_game()
	director.state.abandon_quest("luke_intro_favor")
	await _settle()
	director.load_game()
	await _settle()
	await _measure("C2_after_F9_load_1280")
	DisplayServer.window_set_size(Vector2i(640, 360))
	await _settle()
	await _measure("C3_after_load_640")
	DisplayServer.window_set_size(Vector2i(1280, 720))
	await _settle()
	await _measure("C4_after_load_back_1280")
	# Relaunch-equivalent: new Main instance autoloads the save.
	await _boot(true)
	await _measure("D1_relaunch_autoload_1280")
	DisplayServer.window_set_size(Vector2i(640, 360))
	await _settle()
	await _measure("D2_relaunch_640")
	DisplayServer.window_set_size(Vector2i(1280, 720))
	await _settle()
	await _measure("D3_relaunch_back_1280")
	# Start small, then grow (the opposite order).
	DisplayServer.window_set_size(Vector2i(640, 360))
	await _boot(false)
	await _measure("E1_boot_at_640")
	DisplayServer.window_set_size(Vector2i(1280, 720))
	await _settle()
	await _measure("E2_grow_to_1280")
	var anomalous := steps.filter(func(s): return not s.ok)
	_finish({"headless": headless, "anomalous_steps": anomalous.map(func(s): return s.step)}, 0)


func _boot(autoload: bool) -> void:
	if is_instance_valid(main):
		main.queue_free()
		await process_frame
		await physics_frame
	main = (load("res://game/main.tscn") as PackedScene).instantiate() as Main
	if not world_path.is_empty():
		main.world_scene = load(world_path) as PackedScene
	director = main.get_node(^"Gameplay") as GameplayDirector
	director.save_path = SAVE
	director.autoload_save = autoload
	root.add_child(main)
	for i in 300:
		await physics_frame
		if director.active or (director.inactive_reason != "not started" and not director.inactive_reason.is_empty()):
			break
	await _settle()


func _open_dialogue() -> void:
	var player := main.player
	var luke: Node3D = director.npcs["luke"]
	var f := -luke.global_basis.z
	f.y = 0.0
	player.place_at(Transform3D(Basis.looking_at(-f.normalized(), Vector3.UP), luke.global_position + f.normalized() * 0.85))
	for i in 15:
		await physics_frame
	director.open_dialogue("luke")
	await _settle()


func _settle() -> void:
	for i in 30:
		await process_frame


func _measure(step: String) -> void:
	var sp: StatusPanel = director.status_panel
	var panel := sp.get_node(^"Root/Status") as PanelContainer
	var label := panel.get_node(^"Text") as Label
	var vp := main.get_viewport()
	var vr := vp.get_visible_rect()
	var srect := sp.panel_rect()
	var drect: Rect2 = director.dialogue_panel.panel_rect() if director.dialogue_panel.is_open() else Rect2()
	var rec := {
		"step": step,
		"window": [DisplayServer.window_get_size().x, DisplayServer.window_get_size().y],
		"view": [vr.size.x, vr.size.y],
		"phys_per_logical": snappedf(UiScale.physical_per_logical(vp), 0.001),
		"font_px": sp.current_font_px(),
		"panel_rect": [srect.position.x, srect.position.y, srect.size.x, srect.size.y],
		"panel_custom_min": [panel.custom_minimum_size.x, panel.custom_minimum_size.y],
		"panel_combined_min": [panel.get_combined_minimum_size().x, panel.get_combined_minimum_size().y],
		"label_size": [label.size.x, label.size.y],
		"label_global_rect": [label.get_global_rect().position.x, label.get_global_rect().position.y, label.get_global_rect().size.x, label.get_global_rect().size.y],
		"label_min": [label.get_minimum_size().x, label.get_minimum_size().y],
		"label_lines": label.get_line_count(),
		"text_lines": label.text.split("\n").size(),
		"dialogue_open": director.dialogue_panel.is_open(),
		"enclosed": vr.encloses(srect),
		"overlaps_dialogue": drect.size != Vector2.ZERO and srect.intersects(drect),
		"quest_stage": director.state.stage("luke_intro_favor"),
	}
	# Panel content margin is 10 px top + bottom (StatusPanel._box). Slack is
	# the empty panel area beyond what the label text needs.
	rec.slack_px = snappedf(srect.size.y - label.get_minimum_size().y - 20.0, 0.1)
	var lr := label.get_global_rect()
	rec.text_visible = vr.encloses(lr) and srect.encloses(lr) and lr.size.y >= label.get_minimum_size().y - 1.0
	# Anomaly classes (diagnostic):
	#   boot_tall   panel taller than the view (A1/D1/E1 pattern)
	#   stale_tall  panel > 8 px taller than its text needs after a resize
	rec.anomaly = "boot_tall" if srect.size.y > vr.size.y else ("stale_tall" if rec.slack_px > 8.0 else "")
	rec.ok = rec.enclosed and not rec.overlaps_dialogue and rec.anomaly.is_empty() and rec.text_visible
	steps.append(rec)
	print("[status_repro] %s ok=%s anomaly=%s panel=%s label=%s slack=%.0f text_visible=%s font=%d" % [step, rec.ok, rec.anomaly, rec.panel_rect, rec.label_global_rect, rec.slack_px, rec.text_visible, rec.font_px])
	if not shots_dir.is_empty() and DisplayServer.get_name() != "headless":
		DirAccess.make_dir_recursive_absolute(shots_dir)
		root.get_viewport().get_texture().get_image().save_png(shots_dir.path_join(step + ".png"))


func _finish(extra: Dictionary, code: int) -> void:
	var doc := {
		"tool": "tests/visual/ui/status_panel_repro.gd",
		"engine": Engine.get_version_info().string,
		"display": DisplayServer.get_name(),
		"renderer": RenderingServer.get_current_rendering_method(),
		"adapter": RenderingServer.get_video_adapter_name(),
		"world": main.world.scene_file_path if is_instance_valid(main) and main.world else "",
		"rendered": DisplayServer.get_name() != "headless",
		"steps": steps,
	}
	doc.merge(extra)
	var dir := out_path.get_base_dir()
	if not dir.is_empty():
		DirAccess.make_dir_recursive_absolute(dir)
	var f := FileAccess.open(out_path, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(doc, "  "))
		f.close()
	if FileAccess.file_exists(SAVE):
		DirAccess.remove_absolute(SAVE)
	print("[status_repro] wrote %s anomalous=%s" % [out_path, extra.get("anomalous_steps", [])])
	if is_instance_valid(main):
		main.queue_free()
	quit(2 if DisplayServer.get_name() == "headless" and code == 0 else code)
