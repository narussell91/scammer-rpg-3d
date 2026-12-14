extends SceneTree
## M04-QA external check: save isolation and non-duplicate reward on the
## default (real) world. Read-only with respect to production files.
##
## 1. Fingerprints the DEFAULT save (user://saves/savegame_v1.json): exists,
##    size, sha256, modified time.
## 2. Runs the Coffee Run through the real InteractionController (teleporting
##    between points) with the save redirected to user://m04_qa/isolation.json.
## 3. Saves, relaunches a fresh Main that autoloads the isolated save, talks to
##    Luke again, and counts reward signals.
## 4. Verifies the default save fingerprint is unchanged.
## Logic test: valid headless or windowed.
##   godot --headless --path . -s res://tests/visual/ui/save_isolation.gd -- --out=/abs/save_isolation.json

const ISO := "user://m04_qa/isolation.json"
const DEFAULT := "user://saves/savegame_v1.json"
const Q := "luke_intro_favor"

var main: Main
var director: GameplayDirector
var out_path := "user://m04_qa/save_isolation_result.json"
var checks := {}
var last_open_node := ""


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="):
			out_path = a.substr(6)
	_run.call_deferred()


func _run() -> void:
	DirAccess.make_dir_recursive_absolute("user://m04_qa")
	for f in [ISO, ISO + ".tmp", ISO + ".rejected"]:
		if FileAccess.file_exists(f):
			DirAccess.remove_absolute(f)
	var before := _fingerprint(DEFAULT)
	await _boot(false)
	checks["director_active"] = director.active
	if not director.active:
		_finish(before, "director inactive: " + director.inactive_reason)
		return
	checks["save_path_redirected"] = director.save_path == ISO
	var st := director.state
	var rewards := [0]
	st.reward_granted.connect(func(_q, _r): rewards[0] += 1)
	await _talk("luke", [0, 0])
	await _use(director.objectives[Q])
	await _talk("luke", [0, 0])
	checks["loop_complete"] = st.stage(Q) == 3 and st.cash == 25 and st.get_reputation("luke") == 30
	await _talk("luke", [0])
	checks["no_second_reward_same_session"] = rewards[0] == 1 and st.cash == 25 and last_open_node == "after"
	checks["saved"] = director.save_game() and FileAccess.file_exists(ISO)
	# Relaunch: fresh Main, autoload the isolated save.
	await _boot(true)
	st = director.state
	var rewards2 := [0]
	st.reward_granted.connect(func(_q, _r): rewards2[0] += 1)
	checks["autoload_restores"] = st.stage(Q) == 3 and st.cash == 25 and st.get_reputation("luke") == 30
	await _talk("luke", [0])
	checks["after_node_after_reload"] = last_open_node == "after"
	checks["no_duplicate_reward_after_reload"] = rewards2[0] == 0 and st.cash == 25 and st.get_reputation("luke") == 30
	var after := _fingerprint(DEFAULT)
	checks["default_save_untouched"] = JSON.stringify(before) == JSON.stringify(after)
	_finish(before, "", after)


func _boot(autoload: bool) -> void:
	if is_instance_valid(main):
		main.queue_free()
		await process_frame
		await physics_frame
	main = (load("res://game/main.tscn") as PackedScene).instantiate() as Main
	director = main.get_node(^"Gameplay") as GameplayDirector
	director.save_path = ISO
	director.autoload_save = autoload
	root.add_child(main)
	for i in 300:
		await physics_frame
		if director.active or (director.inactive_reason != "not started" and not director.inactive_reason.is_empty()):
			break
	for i in 5:
		await physics_frame


## Stands in front of an NPC, presses interact via the real controller, then
## picks dialogue options by index (the panel's option_selected path).
func _talk(npc_id: String, picks: Array) -> void:
	await _stand(director.npcs[npc_id])
	last_open_node = ""
	main.player.interaction.try_interact()
	for i in 3:
		await physics_frame
	if director.is_dialogue_open() and director.runner:
		last_open_node = director.runner.node_id
	for idx in picks:
		if director.is_dialogue_open():
			director.dialogue_panel.option_selected.emit(idx)
			for i in 3:
				await process_frame
	if director.is_dialogue_open():
		director.close_dialogue()


func _use(node: Node3D) -> void:
	await _stand(node)
	main.player.interaction.try_interact()
	for i in 3:
		await physics_frame


func _stand(n: Node3D) -> void:
	var f := -n.global_basis.z
	f.y = 0.0
	f = f.normalized()
	main.player.place_at(Transform3D(Basis.looking_at(-f, Vector3.UP), n.global_position + f * 0.8))
	for i in 20:
		await physics_frame


func _fingerprint(path: String) -> Dictionary:
	if not FileAccess.file_exists(path):
		return {"exists": false}
	return {"exists": true, "sha256": FileAccess.get_sha256(path), "modified": FileAccess.get_modified_time(path), "bytes": FileAccess.get_file_as_bytes(path).size()}


func _finish(before: Dictionary, error: String, after: Dictionary = {}) -> void:
	var failed := checks.keys().filter(func(k): return not checks[k])
	var doc := {
		"tool": "tests/visual/ui/save_isolation.gd",
		"engine": Engine.get_version_info().string,
		"display": DisplayServer.get_name(),
		"world": main.world.scene_file_path if is_instance_valid(main) and main.world else "",
		"isolated_save": ISO, "default_save": DEFAULT,
		"note": "default_save_untouched compares the default save fingerprint before/after; if it did not exist before, it must still not exist.",
		"default_save_before": before, "default_save_after": after,
		"checks": checks, "failed": failed, "error": error,
		"status": "PASS" if error.is_empty() and failed.is_empty() else "FAIL",
	}
	DirAccess.make_dir_recursive_absolute(out_path.get_base_dir())
	var f := FileAccess.open(out_path, FileAccess.WRITE)
	f.store_string(JSON.stringify(doc, "  "))
	f.close()
	for p in [ISO, ISO + ".tmp"]:
		if FileAccess.file_exists(p):
			DirAccess.remove_absolute(p)
	print("[save_isolation] %s failed=%s" % [doc.status, failed])
	if is_instance_valid(main):
		main.queue_free()
	quit(0 if doc.status == "PASS" else 1)
