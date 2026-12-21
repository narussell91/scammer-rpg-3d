extends SceneTree
## Renders the fixed inspection poses. Needs a display (or xvfb-run).
##   godot --path . -s res://tests/les_pipeline/capture.gd -- --out=/abs/dir

const SCENE := "res://tests/les_pipeline/scene/les_test_block.tscn"


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var out := "user://les_capture"
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="):
			out = a.trim_prefix("--out=")
	if DisplayServer.get_name() == "headless":
		printerr("capture needs a display; headless Godot renders nothing")
		quit(2)
		return
	DirAccess.make_dir_recursive_absolute(out)
	root.size = Vector2i(1280, 720)
	var scene := (load(SCENE) as PackedScene).instantiate()
	root.add_child(scene)
	scene.get_node("Panel").visible = false
	for pose: String in scene.POSES:
		await _shot(scene, pose, out.path_join("01_hero_%s.png" % pose))
	scene.toggle_replacement()
	await _shot(scene, "street_front", out.path_join("02_slot02_replaced_street_front.png"))
	scene.toggle_replacement()
	scene.toggle_overrides()
	await _shot(scene, "street_front", out.path_join("03_generated_only_street_front.png"))
	print("[les-capture] wrote ", out)
	quit()


func _shot(scene: Node, pose: String, path: String) -> void:
	scene.set_pose(pose)
	for i in 4:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(path)
