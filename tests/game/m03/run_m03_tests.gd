extends SceneTree
## M03-C gameplay acceptance tests.
##   U*  pure logic (GameContent, GameState, Inventory, SaveService, DialogueRunner)
##   I*  scene integration through the real Main scene, the real Player
##       controller, InputMap actions and parsed key events, stepping real physics
##   W*  optional real-world adapter against res://world/lower_east_side/broome_orchard.tscn
##       (read-only; nothing in world/ is modified)
##   C*  character / wardrobe / animation interfaces (G5)
##
## Run (from repo root):
##   godot --headless --path . --fixed-fps 60 -s res://tests/game/m03/run_m03_tests.gd -- --report=docs/game/m03/evidence/m03_headless.json
##   xvfb-run -a -s "-screen 0 1280x720x24" godot --path . --fixed-fps 60 -s res://tests/game/m03/run_m03_tests.gd -- --report=docs/game/m03/evidence/m03_xvfb.json
## All saves go to an isolated user://m03_test_saves/ folder that is wiped first.

const MAIN_SCENE := "res://game/main.tscn"
const FIXTURE := "res://tests/game/gameplay_fixture.tscn"
const M01_FIXTURE := "res://tests/game/test_environment.tscn"
const REAL_WORLD := "res://world/lower_east_side/broome_orchard.tscn"
const SAVE_DIR := "user://m03_test_saves"
const Q := "luke_intro_favor"
const STAFF := ["luke", "nate", "kris", "matan", "andruw", "kemal"]
const BUSINESS_IDS := ["lukes", "bar_valentina", "dudleys", "sunday_to_sunday", "kallmeyer"]

var results: Array[Dictionary] = []
var report_path := "user://m03_results.json"
var content: GameContent
var main: Main
var director: GameplayDirector
var player: Player
var cam: CameraController


func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--report="):
			report_path = arg.substr(9)
	_run.call_deferred()


func _run() -> void:
	print("[m03] display=%s renderer=%s engine=%s" % [DisplayServer.get_name(), RenderingServer.get_current_rendering_method(), Engine.get_version_info().string])
	_wipe_saves()
	content = GameContent.load_from()
	u01_content(); u02_happy_path(); u03_illegal(); u04_no_duplicate_reward(); u05_abandon_retry()
	u06_inventory(); u07_cash(); u08_reputation(); u09_employment(); u10_save_roundtrip()
	u11_corrupt_saves(); u12_atomic_and_quarantine(); u13_dialogue_runner(); u14_content_validation()
	await i01_activation()
	await i02_dialogue_input_lock()
	await i03_end_to_end()
	await i04_save_reload_in_game()
	await i05_status_ui()
	await w01_real_world()
	await c01_wardrobe_and_animation()
	_teardown()
	_write_report()
	var failed := results.filter(func(r): return r.status == "FAIL").size()
	print("[m03] done: %d results, %d FAIL, %d NOT_RUN" % [results.size(), failed, results.filter(func(r): return r.status == "NOT_RUN").size()])
	quit(1 if failed > 0 else 0)


# ---------------------------------------------------------------- helpers

func _rec(id: String, ok: bool, expected: String, actual: String, method := "runtime", limitations := "") -> void:
	var status := "PASS" if ok else "FAIL"
	results.append({"test_id": id, "status": status, "expected_result": expected, "actual_result": actual, "method": method, "limitations": limitations})
	print("[%s] %s — %s" % [id, status, actual])


func _not_run(id: String, expected: String, why: String) -> void:
	results.append({"test_id": id, "status": "NOT_RUN", "expected_result": expected, "actual_result": "", "method": "runtime", "limitations": why})
	print("[%s] NOT_RUN — %s" % [id, why])


func _new_state() -> GameState:
	return GameState.new(content)


func _wipe_saves() -> void:
	var d := DirAccess.open("user://")
	if d and d.dir_exists("m03_test_saves"):
		var sd := DirAccess.open(SAVE_DIR)
		for f in sd.get_files():
			sd.remove(f)
	DirAccess.make_dir_recursive_absolute(SAVE_DIR)


func _write_text(path: String, text: String) -> void:
	var f := FileAccess.open(path, FileAccess.WRITE)
	f.store_string(text)
	f.close()


func _frames(n: int) -> void:
	for i in n:
		await physics_frame


func _key(physical: int, pressed: bool, keycode: int = KEY_NONE) -> void:
	var ev := InputEventKey.new()
	ev.physical_keycode = physical as Key
	ev.keycode = (keycode if keycode != KEY_NONE else physical) as Key
	ev.pressed = pressed
	Input.parse_input_event(ev)


func _tap(physical: int, keycode: int = KEY_NONE) -> void:
	_key(physical, true, keycode)
	await process_frame
	await physics_frame
	_key(physical, false, keycode)
	await process_frame
	await physics_frame
	await _frames(2)


func _release_moves() -> void:
	for a in [&"move_forward", &"move_backward", &"move_left", &"move_right", &"sprint", &"camera_left", &"camera_right"]:
		Input.action_release(a)


func _start(world: String, save_name: String, new_game: bool = true) -> void:
	if is_instance_valid(main):
		main.queue_free()
		await process_frame
		await physics_frame
	var packed := load(MAIN_SCENE) as PackedScene
	main = packed.instantiate() as Main
	main.world_scene = load(world) as PackedScene
	director = main.get_node(^"Gameplay") as GameplayDirector
	director.save_path = SAVE_DIR.path_join(save_name)
	director.autoload_save = not new_game
	root.add_child(main)
	for i in 240:
		await physics_frame
		if director.active or (not director.inactive_reason.is_empty() and director.inactive_reason != "not started"):
			break
	await _frames(2)
	player = main.player
	cam = player.camera_controller if player else null


## Drives the real controller toward `target` with analog InputMap actions
## (camera yaw fixed at 0 so +X = right, -Z = forward). Returns arrival.
func _walk_to(target: Vector3, tol := 0.3, timeout_s := 20.0) -> bool:
	cam.yaw_deg = 0.0
	for i in int(timeout_s * Engine.physics_ticks_per_second):
		var d := target - player.global_position
		d.y = 0.0
		if d.length() < tol:
			_release_moves()
			await _frames(12)
			return true
		var dir := d.normalized()
		var s := clampf(d.length() / 0.6, 0.35, 1.0)
		Input.action_press(&"move_right", maxf(dir.x, 0.0) * s)
		Input.action_press(&"move_left", maxf(-dir.x, 0.0) * s)
		Input.action_press(&"move_backward", maxf(dir.z, 0.0) * s)
		Input.action_press(&"move_forward", maxf(-dir.z, 0.0) * s)
		await physics_frame
	_release_moves()
	return false


## Approaches a node from in front (its -Z), ending ~0.8 m away facing it.
func _approach(node: Node3D) -> bool:
	var fwd := -node.global_basis.z
	fwd.y = 0.0
	fwd = fwd.normalized()
	if not await _walk_to(node.global_position + fwd * 1.6):
		return false
	return await _walk_to(node.global_position + fwd * 0.85, 0.2)


func _choose(n: int) -> void:
	await _tap(KEY_1 + n - 1)
	await _frames(3)


func _snapshot_equal(a: Dictionary, b: Dictionary) -> bool:
	return JSON.stringify(a, "", true) == JSON.stringify(b, "", true)


# ---------------------------------------------------------------- U: logic

func u01_content() -> void:
	var ids := Array(content.npc_order)
	var active := Array(content.active_quest_ids())
	var drafts := content.quest_order.size() - active.size()
	var ok := content.is_valid() and ids == STAFF and active == [Q] and drafts == 5
	var dest_ok: bool = content.quests[Q].destination == "sunday_to_sunday" and content.quests[Q].draft == true and str(content.quests[Q].draft_note).contains("Lunch Run")
	for q in content.quest_order:
		if q != Q and content.is_quest_active(q):
			ok = false
	_rec("U01", ok and dest_ok, "content valid; staff IDs luke,nate,kris,matan,andruw,kemal; exactly one active favor (draft replacement for The Lunch Run at sunday_to_sunday); five inactive drafts",
		"valid=%s staff=%s active=%s drafts=%d dest=%s draft_flag=%s errors=%s" % [content.is_valid(), ids, active, drafts, content.quests[Q].destination, content.quests[Q].draft, content.errors], "unit")


func u02_happy_path() -> void:
	var s := _new_state()
	var log: Array = []
	s.quest_stage_changed.connect(func(q, a, b): log.append([q, a, b]))
	var ok := s.stage(Q) == 0
	ok = ok and s.accept_quest(Q) and s.stage(Q) == 1
	ok = ok and s.complete_objective(Q) and s.stage(Q) == 2 and s.inventory.count("coffee_token") == 1
	ok = ok and s.turn_in_quest(Q) and s.stage(Q) == 3 and s.inventory.count("coffee_token") == 0
	var expected_log := [[Q, 0, 1], [Q, 1, 2], [Q, 2, 3]]
	_rec("U02", ok and log == expected_log and s.cash == 25 and s.get_reputation("luke") == 30,
		"0→1→2→3 with exactly one stage_changed per transition; token granted then consumed; cash 20→25; luke 0→30",
		"log=%s cash=%d luke=%d token=%d" % [log, s.cash, s.get_reputation("luke"), s.inventory.count("coffee_token")], "unit")


func u03_illegal() -> void:
	var s := _new_state()
	var emits := [0]
	s.quest_stage_changed.connect(func(_q, _a, _b): emits[0] += 1)
	var cases := []
	var snap := s.to_snapshot()
	cases.append(["complete before accept", s.complete_objective(Q)])
	cases.append(["turn in before accept", s.turn_in_quest(Q)])
	cases.append(["abandon not started", s.abandon_quest(Q)])
	var unchanged0 := _snapshot_equal(snap, s.to_snapshot())
	s.accept_quest(Q)
	var e_after_accept: int = emits[0]
	snap = s.to_snapshot()
	cases.append(["accept twice", s.accept_quest(Q)])
	cases.append(["turn in before objective", s.turn_in_quest(Q)])
	var unchanged1 := _snapshot_equal(snap, s.to_snapshot())
	s.complete_objective(Q)
	snap = s.to_snapshot()
	cases.append(["complete objective twice", s.complete_objective(Q)])
	cases.append(["accept while objective complete", s.accept_quest(Q)])
	var unchanged2 := _snapshot_equal(snap, s.to_snapshot())
	for d in ["nate_first_favor", "kris_first_favor", "matan_first_favor", "andruw_first_favor", "kemal_first_favor"]:
		cases.append(["accept inactive draft " + d, s.accept_quest(d)])
	cases.append(["unknown quest", s.accept_quest("no_such_quest")])
	var accepted := cases.filter(func(c): return c[1])
	_rec("U03", accepted.is_empty() and unchanged0 and unchanged1 and unchanged2 and emits[0] == 2 and e_after_accept == 1,
		"every illegal transition rejected, state unchanged, no extra emissions (only the 2 legal ones)",
		"illegal_accepted=%s emits=%d unchanged=%s/%s/%s last_error='%s'" % [accepted, emits[0], unchanged0, unchanged1, unchanged2, s.last_error], "unit")


func u04_no_duplicate_reward() -> void:
	var s := _new_state()
	var rewards := [0]
	s.reward_granted.connect(func(_q, _r): rewards[0] += 1)
	# Re-entrant attempt: a listener tries to turn in again during the emission.
	var reentrant := [null]
	s.quest_stage_changed.connect(func(q, _a, b):
		if b == 3:
			reentrant[0] = s.turn_in_quest(q))
	s.accept_quest(Q); s.complete_objective(Q)
	var first := s.turn_in_quest(Q)
	var again: Array = []
	for i in 5:
		again.append(s.turn_in_quest(Q))
	_rec("U04", first and not again.has(true) and reentrant[0] == false and rewards[0] == 1 and s.cash == 25 and s.get_reputation("luke") == 30,
		"reward granted exactly once even with repeated and re-entrant turn-in",
		"first=%s repeats=%s reentrant=%s rewards=%d cash=%d luke=%d" % [first, again, reentrant[0], rewards[0], s.cash, s.get_reputation("luke")], "unit")


func u05_abandon_retry() -> void:
	var s := _new_state()
	var steps: Array = []
	steps.append(s.accept_quest(Q)); steps.append(s.abandon_quest(Q)); steps.append(s.stage(Q) == 0)
	steps.append(s.accept_quest(Q)); steps.append(s.complete_objective(Q)); steps.append(s.abandon_quest(Q))
	steps.append(s.stage(Q) == 0 and s.inventory.count("coffee_token") == 0)
	steps.append(s.accept_quest(Q)); steps.append(s.complete_objective(Q)); steps.append(s.turn_in_quest(Q))
	steps.append(not s.abandon_quest(Q))  # terminal stage cannot be abandoned
	_rec("U05", not steps.has(false) and s.cash == 25 and s.get_reputation("luke") == 30,
		"abandon from accepted and objective_complete resets to not_started and removes the token; retry completes; no softlock; turned_in is terminal",
		"steps=%s stage=%d cash=%d luke=%d" % [steps, s.stage(Q), s.cash, s.get_reputation("luke")], "unit")


func u06_inventory() -> void:
	var inv := Inventory.new(content.items)
	var r := []
	r.append(inv.add("coffee_token", 2) == true and inv.count("coffee_token") == 2)
	r.append(inv.remove("coffee_token", 3) == false and inv.count("coffee_token") == 2)  # insufficient
	r.append(inv.add("not_an_item", 1) == false)
	r.append(inv.add("coffee_token", 0) == false)
	r.append(inv.apply({"coffee_token": 1.5}) == false)
	r.append(inv.apply({"coffee_token": -1, "phone_charger": -1}) == false and inv.count("coffee_token") == 2)  # atomic
	r.append(inv.apply({"coffee_token": -2, "phone_charger": 1}) == true and inv.count("coffee_token") == 0 and inv.count("phone_charger") == 1)
	r.append(inv.add("phone_charger", 9) == false)  # max_stack 9
	r.append(not inv.to_dict().has("coffee_token"))  # zero counts are dropped
	_rec("U06", not r.has(false), "stable IDs, integer nonnegative quantities, all-or-nothing transactions, insufficient stock / unknown / zero / fractional / overflow rejected",
		"checks=%s final=%s" % [r, inv.to_dict()], "unit")


func u07_cash() -> void:
	var s := _new_state()
	var r := [s.cash == 20, s.add_cash(-20), s.cash == 0, not s.add_cash(-1), s.cash == 0, s.add_cash(7), s.cash == 7]
	_rec("U07", not r.has(false), "starting cash 20 (draft); integer only; cannot go negative", "checks=%s cash=%d" % [r, s.cash], "unit")


func u08_reputation() -> void:
	var s := _new_state()
	s.add_reputation("kris", 150)
	var hi := s.get_reputation("kris")
	s.add_reputation("kris", -500)
	var lo := s.get_reputation("kris")
	var unknown := s.add_reputation("scarr", 10)
	var all_zero := true
	for st in STAFF:
		if st != "kris" and s.get_reputation(st) != 0:
			all_zero = false
	_rec("U08", hi == 100 and lo == 0 and not unknown and all_zero and s.reputation.size() == 6,
		"per-staff reputation clamps to 0..100; unknown staff rejected; six tracked", "hi=%d lo=%d unknown_accepted=%s keys=%s" % [hi, lo, unknown, s.reputation.keys()], "unit")


func u09_employment() -> void:
	var s := _new_state()
	var r := {}
	s.accept_quest(Q); s.complete_objective(Q); s.turn_in_quest(Q)
	r["after_one_favor_unemployed"] = s.employment == "unemployed"
	r["unlock_rejected_after_one_favor"] = not s.try_unlock_trial()
	r["trial_task_rejected_while_unemployed"] = not s.record_trial_task("trial_shift_draft")
	r["complete_trial_rejected_while_unemployed"] = not s.complete_trial()
	r["hire_rejected_while_unemployed"] = not s.hire()
	for st in STAFF:
		s.add_reputation(st, 30)
	s.add_reputation("kemal", -1)  # kemal 29
	r["one_short_rejected"] = not s.try_unlock_trial() and s.employment == "unemployed"
	s.add_reputation("kemal", 1)
	r["all_at_threshold_unlocks"] = s.try_unlock_trial() and s.employment == "trial_unlocked"
	r["no_double_unlock"] = not s.try_unlock_trial()
	r["complete_without_task_rejected"] = not s.complete_trial()
	r["hire_before_complete_rejected"] = not s.hire()
	r["unknown_task_rejected"] = not s.record_trial_task("made_up")
	r["task_recorded"] = s.record_trial_task("trial_shift_draft")
	r["duplicate_task_rejected"] = not s.record_trial_task("trial_shift_draft")
	r["trial_complete"] = s.complete_trial() and s.employment == "trial_complete"
	r["hired"] = s.hire() and s.employment == "hired"
	r["no_rehire"] = not s.hire()
	var failed := r.keys().filter(func(k): return not r[k])
	_rec("U09", failed.is_empty(), "unemployed→trial_unlocked only when all six ≥30 (one favor is not enough); trial_complete needs a trial task; hired only from trial_complete",
		"failed_checks=%s final=%s" % [failed, s.employment], "unit (fixture reputations)")


func u10_save_roundtrip() -> void:
	var path := SAVE_DIR.path_join("u10.json")
	var r := {}
	for stage_target in [0, 1, 2, 3]:
		var s := _new_state()
		if stage_target >= 1: s.accept_quest(Q)
		if stage_target >= 2: s.complete_objective(Q)
		if stage_target >= 3: s.turn_in_quest(Q)
		s.add_reputation("nate", 7)
		var err := SaveService.save(s, path)
		var t := _new_state()
		var lr := SaveService.load_into(t, path)
		r["stage%d" % stage_target] = err.is_empty() and lr.ok and _snapshot_equal(s.to_snapshot(), t.to_snapshot())
	# Reload at objective_complete, then turn in exactly once.
	var a := _new_state(); a.accept_quest(Q); a.complete_objective(Q)
	SaveService.save(a, path)
	var b := _new_state(); SaveService.load_into(b, path)
	r["turn_in_after_reload"] = b.turn_in_quest(Q) and b.cash == 25
	SaveService.save(b, path)
	var c := _new_state(); SaveService.load_into(c, path)
	r["no_duplicate_after_reload"] = not c.turn_in_quest(Q) and c.cash == 25 and c.get_reputation("luke") == 30
	r["no_tmp_left"] = not FileAccess.file_exists(path + ".tmp")
	var text := FileAccess.get_file_as_string(path)
	r["no_absolute_paths"] = not text.contains("/home") and not text.contains(":\\") and not text.contains("user://")
	r["versioned"] = text.contains("\"version\": 1") and text.contains(SaveService.FORMAT)
	r["user_dir_only"] = SaveService.save(c, "/tmp/evil.json").begins_with("save path must") and SaveService.save(c, "res://x.json") != "" and SaveService.save(c, "user://../x.json") != ""
	var failed := r.keys().filter(func(k): return not r[k])
	_rec("U10", failed.is_empty(), "versioned user:// JSON round-trips every stage, cash, reputation, items, employment; reload cannot duplicate rewards; non-user:// paths refused",
		"failed=%s path=%s" % [failed, ProjectSettings.globalize_path(path).replace(OS.get_user_data_dir(), "<user_data>")], "unit")


func u11_corrupt_saves() -> void:
	var path := SAVE_DIR.path_join("u11.json")
	var good := SaveService.build_document(_new_state())
	var mk := func(mut: Callable) -> String:
		var d: Dictionary = good.duplicate(true)
		mut.call(d)
		return JSON.stringify(d)
	var cases := {
		"empty file": "",
		"malformed json": "{\"format\": \"scammer_rpg_ii_save\", \"version\": 1, ",
		"root is array": "[1,2,3]",
		"wrong format": mk.call(func(d): d.format = "other_game"),
		"newer version": mk.call(func(d): d.version = 2),
		"version zero": mk.call(func(d): d.version = 0),
		"version string": mk.call(func(d): d.version = "1"),
		"missing state": mk.call(func(d): d.erase("state")),
		"missing cash": mk.call(func(d): d.state.erase("cash")),
		"fractional cash": mk.call(func(d): d.state.cash = 20.5),
		"negative cash": mk.call(func(d): d.state.cash = -1),
		"cash as string": mk.call(func(d): d.state.cash = "20"),
		"unknown item": mk.call(func(d): d.state.inventory = {"gold_bar": 1}),
		"negative item": mk.call(func(d): d.state.inventory = {"coffee_token": -1}),
		"item over stack": mk.call(func(d): d.state.inventory = {"coffee_token": 99}),
		"rep 101": mk.call(func(d): d.state.reputation.luke = 101),
		"rep bool": mk.call(func(d): d.state.reputation.luke = true),
		"unknown staff": mk.call(func(d): d.state.reputation.scarr = 5),
		"missing staff": mk.call(func(d): d.state.reputation.erase("kemal")),
		"unknown quest": mk.call(func(d): d.state.quests.lunch_run = 1),
		"stage 4": mk.call(func(d): d.state.quests[Q] = 4),
		"draft quest progress": mk.call(func(d): d.state.quests.nate_first_favor = 1),
		"stage2 without item": mk.call(func(d): d.state.quests[Q] = 2),
		"unknown employment": mk.call(func(d): d.state.employment = "manager"),
		"hired without reqs": mk.call(func(d): d.state.employment = "hired"),
		"trial without reps": mk.call(func(d): d.state.employment = "trial_unlocked"),
		"unknown field": mk.call(func(d): d.state.debug_god_mode = true),
		"tasks while unemployed": mk.call(func(d): d.state.trial_tasks_done = ["trial_shift_draft"]),
		"oversize": "{\"pad\": \"" + "x".repeat(SaveService.MAX_BYTES + 10) + "\"}",
	}
	var wrongly_accepted: Array = []
	var mutated: Array = []
	for name in cases:
		_write_text(path, cases[name])
		var s := _new_state()
		s.accept_quest(Q)  # a live state that must survive a bad load untouched
		var before := s.to_snapshot()
		var r := SaveService.load_into(s, path)
		if r.ok:
			wrongly_accepted.append(name)
		if not _snapshot_equal(before, s.to_snapshot()):
			mutated.append(name)
	# Positive control: the untouched good document loads.
	_write_text(path, JSON.stringify(good))
	var ctl: bool = SaveService.load_into(_new_state(), path).ok
	# Missing file is reported as missing, not as an error.
	DirAccess.remove_absolute(path)
	var miss := SaveService.load_into(_new_state(), path)
	_rec("U11", wrongly_accepted.is_empty() and mutated.is_empty() and ctl and miss.missing,
		"%d malformed/unsupported/out-of-range/unknown-ID/inconsistent saves rejected with state untouched; valid control loads; missing file reported as missing" % cases.size(),
		"cases=%d wrongly_accepted=%s state_mutated=%s control_ok=%s missing=%s" % [cases.size(), wrongly_accepted, mutated, ctl, miss.missing], "unit")


func u12_atomic_and_quarantine() -> void:
	var path := SAVE_DIR.path_join("u12.json")
	var r := {}
	var s := _new_state()
	SaveService.save(s, path)
	# Simulated crash mid-write: a stale/partial .tmp beside a good save.
	_write_text(path + ".tmp", "{\"format\": \"scammer_rp")
	var t := _new_state()
	r["good_save_survives_partial_tmp"] = SaveService.load_into(t, path).ok
	s.add_cash(3)
	r["next_save_replaces_tmp"] = SaveService.save(s, path).is_empty() and not FileAccess.file_exists(path + ".tmp")
	var u := _new_state()
	SaveService.load_into(u, path)
	r["replaced_content"] = u.cash == 23
	_write_text(path, "garbage")
	var moved := SaveService.quarantine(path)
	r["quarantine_moves_bad_file"] = moved.ends_with(".rejected") and FileAccess.file_exists(moved) and not FileAccess.file_exists(path)
	var failed := r.keys().filter(func(k): return not r[k])
	_rec("U12", failed.is_empty(), "atomic temp-write + rename; a partial temp file never corrupts the real save; unreadable saves are moved aside, never silently overwritten",
		"failed=%s" % [failed], "unit")


func u13_dialogue_runner() -> void:
	var s := _new_state()
	var r := {}
	var dr := DialogueRunner.new(content, s, "luke")
	r["offer_at_stage0"] = dr.start() and dr.node_id == "offer" and dr.current().speaker == "Luke"
	r["accept_option"] = dr.choose(0) and dr.node_id == "accepted" and s.stage(Q) == 1
	dr.choose(0)
	r["closed_on_null_next"] = not dr.is_open
	r["waiting_at_stage1"] = dr.start() and dr.node_id == "waiting"
	dr.close()
	s.complete_objective(Q)
	dr.start()
	var labels: Array = dr.current().options.map(func(o): return o.text)
	r["return_offers_handover"] = dr.node_id == "return" and labels[0] == "Here you go."
	# Remove the token behind the runner's back: hand-over option must disappear
	# and the player must still be able to drop the favor (no softlock).
	s.inventory.remove("coffee_token", 1)
	dr.start()
	var labels2: Array = dr.current().options.map(func(o): return o.text)
	r["handover_hidden_without_item"] = not labels2.has("Here you go.") and labels2.has("I can't do this one right now.")
	s.inventory.add("coffee_token", 1)
	dr.start()
	r["turn_in"] = dr.choose(0) and dr.node_id == "rewarded" and s.stage(Q) == 3
	dr.close()
	r["after_node"] = dr.start() and dr.node_id == "after" and dr.current().options.size() == 1
	var cash_before := s.cash
	dr.choose(0)
	r["after_grants_nothing"] = s.cash == cash_before
	for npc in ["nate", "kris", "matan", "andruw", "kemal"]:
		var d2 := DialogueRunner.new(content, s, npc)
		var ok: bool = d2.start() and d2.node_id == "start" and d2.current().speaker == content.npc_name(npc)
		var snap := s.to_snapshot()
		d2.choose(0)
		r["draft_" + npc] = ok and not d2.is_open and _snapshot_equal(snap, s.to_snapshot())
	var failed := r.keys().filter(func(k): return not r[k])
	_rec("U13", failed.is_empty(), "authored data drives speaker/text/options by quest stage; actions go through GameState; options gated by conditions; draft staff give a neutral no-favor line with no side effects",
		"failed=%s" % [failed], "unit")


func u14_content_validation() -> void:
	# Broken synthetic content must be rejected with explicit errors.
	var bad := GameContent.from_dicts(
		{"items": [{"id": "token"}]},
		{"npcs": [{"id": "luke", "name": "Luke", "quest": "q1", "dialogue": "missing_dialogue"}]},
		{"employment": {"trial_threshold_per_staff": 300}, "quests": [{"id": "q1", "giver": "nobody", "status": "active", "objective": {"type": "collect", "item": "ghost"}, "destination": null, "reward": {"cash": -5}}]},
		{"dialogues": {"d": {"entries": [{"node": "nope"}], "nodes": {}}}})
	var expect := ["missing_dialogue", "threshold", "giver", "known item", "destination", "cash", "unknown node"]
	var missing := expect.filter(func(e): return not "\n".join(bad.errors).contains(e))
	_rec("U14", not bad.is_valid() and missing.is_empty(), "content loader rejects broken references, ranges and graphs with explicit errors",
		"errors=%d missing_expected=%s" % [bad.errors.size(), missing], "unit")


# ---------------------------------------------------------------- I: scene integration

func i01_activation() -> void:
	await _start(M01_FIXTURE, "i01_m01.json")
	var m01_inert := not director.active and director.inactive_reason.contains("sunday_to_sunday")
	await _start(FIXTURE, "i01.json")
	var r := {"m01_fixture_inert": m01_inert, "fixture_active": director.active, "six_npcs": director.npcs.size() == 6}
	var marker: Node3D = main.world.get_node(^"Entrances/lukes")
	for id in STAFF:
		var n: Node3D = director.npcs.get(id)
		var p := n.global_position if n else Vector3.INF
		# Outward = street side (x > -8 facade), on the sidewalk, near Luke's.
		r["npc_%s_on_sidewalk" % id] = n != null and p.x > -8.0 and p.x < -5.0 and absf(p.y - 0.15) < 0.02 and p.distance_to(marker.global_position) < 8.0
		# Faces the street (+X here), away from the west facade.
		r["npc_%s_faces_street" % id] = n != null and (-n.global_basis.z).dot(Vector3.RIGHT) > 0.9
	# The bollard (centre -6.7, -2.5) must not host an NPC, and NPCs keep spacing.
	var bollard := Vector3(-6.7, 0.15, -2.5)
	r["bollard_avoided"] = not director.npcs.values().any(func(n): return Vector2(n.global_position.x - bollard.x, n.global_position.z - bollard.z).length() < 0.55)
	var min_gap := INF
	var vals := director.npcs.values()
	for a in vals.size():
		for b in range(a + 1, vals.size()):
			min_gap = minf(min_gap, vals[a].global_position.distance_to(vals[b].global_position))
	r["npc_spacing"] = min_gap >= 1.35 and is_equal_approx(director.npc_spacing_m, 1.4)
	r["candidates_rejected"] = director.adapter_rejected > 0
	var obj: Node3D = director.objectives.get(Q)
	# sunday_to_sunday marker +Z points INTO the east block: adapter must pick -Z (street side).
	r["objective_on_street_side"] = obj != null and obj.global_position.x > 5.0 and obj.global_position.x < 8.0
	r["objective_not_interactable_before_accept"] = obj != null and not obj.can_interact(player)
	var ids := director.entrances.keys()
	ids.sort()
	var want := BUSINESS_IDS.duplicate()
	want.sort()
	r["five_business_ids_bound"] = ids == want
	var failed := r.keys().filter(func(k): return not r[k])
	var pos := {}
	for id in STAFF:
		if director.npcs.has(id):
			pos[id] = director.npcs[id].global_position.snappedf(0.01)
	_rec("I01", failed.is_empty(), "gameplay inert in the M01 fixture; active in the gameplay fixture with 6 neutral NPCs placed from the lukes marker on the street side; blocked slot rejected; objective proxy on the street side of sunday_to_sunday; not interactable before acceptance",
		"failed=%s npc_pos=%s objective=%s" % [failed, pos, obj.global_position.snappedf(0.01) if obj else null])


func i02_dialogue_input_lock() -> void:
	await _start(FIXTURE, "i02.json")
	var opened := [0]
	director.dialogue_opened.connect(func(_id): opened[0] += 1)
	var r := {}
	r["approached"] = await _approach(director.npcs["nate"])
	r["target_is_nate"] = player.interaction.current_target == director.npcs["nate"]
	cam.pitch_deg = -15.0
	cam.target_distance_m = 5.0
	await _frames(30)
	var yaw0 := cam.yaw_deg
	var pitch0 := cam.pitch_deg
	var dist0 := cam.target_distance_m
	await _tap(KEY_F)
	r["opened_by_F"] = director.is_dialogue_open() and director.open_npc == "nate" and opened[0] == 1
	r["mouse_free_for_ui"] = Input.mouse_mode == Input.MOUSE_MODE_VISIBLE
	# Duplicate input while open: F again, then held movement and camera keys.
	await _tap(KEY_F)
	await _tap(KEY_F)
	r["no_duplicate_open"] = opened[0] == 1 and director.open_npc == "nate"
	var p0 := player.global_position
	Input.action_press(&"move_forward"); Input.action_press(&"camera_right"); Input.action_press(&"sprint")
	await _frames(45)
	_release_moves()
	r["no_move_while_open"] = player.global_position.distance_to(p0) < 0.05
	r["no_camera_while_open"] = is_equal_approx(cam.yaw_deg, yaw0)
	var ev := InputEventMouseButton.new()
	ev.button_index = MOUSE_BUTTON_WHEEL_DOWN
	ev.pressed = true
	Input.parse_input_event(ev)
	await _frames(3)
	r["no_zoom_while_open"] = is_equal_approx(cam.target_distance_m, dist0)
	r["options_shown"] = director.dialogue_panel.option_texts().size() == 1 and director.dialogue_panel.focused_index() == 0
	await _tap(KEY_ESCAPE, KEY_ESCAPE)
	r["esc_closes"] = not director.is_dialogue_open() and not director.dialogue_panel.is_open()
	r["camera_state_restored"] = is_equal_approx(cam.yaw_deg, yaw0) and is_equal_approx(cam.pitch_deg, pitch0) and is_equal_approx(cam.target_distance_m, dist0)
	Input.action_press(&"camera_right")
	await _frames(20)
	_release_moves()
	r["camera_control_restored"] = not is_equal_approx(cam.yaw_deg, yaw0)
	cam.yaw_deg = 0.0
	var p1 := player.global_position
	Input.action_press(&"move_backward")
	await _frames(30)
	_release_moves()
	r["movement_restored"] = player.global_position.distance_to(p1) > 0.5
	# Keyboard navigation: open again, ↓ moves focus... (single option here) and Enter closes.
	await _approach(director.npcs["nate"])
	await _frames(20)
	await _tap(KEY_F)
	var reopened := director.is_dialogue_open()
	await _tap(KEY_ENTER, KEY_ENTER)
	r["enter_selects_and_closes"] = reopened and not director.is_dialogue_open() and opened[0] == 2
	r["no_state_change"] = director.state.stage(Q) == 0 and director.state.cash == 20
	var failed := r.keys().filter(func(k): return not r[k])
	_rec("I02", failed.is_empty(), "explicit F opens dialogue once; repeated F, movement, camera keys and zoom are ignored while open; Esc/Enter close; movement and camera (yaw/pitch/zoom) restored after close",
		"failed=%s opens=%d" % [failed, opened[0]], "runtime (parsed key events + InputMap actions, real physics)")


func i03_end_to_end() -> void:
	await _start(FIXTURE, "i03.json")
	var st := director.state
	var log: Array = []
	var rewards := [0]
	st.quest_stage_changed.connect(func(q, a, b): log.append("%s:%d>%d" % [q, a, b]))
	st.reward_granted.connect(func(_q, _r): rewards[0] += 1)
	var r := {}
	var obj: ObjectiveInteractable = director.objectives[Q]
	var luke: NpcInteractable = director.npcs["luke"]
	# 1. Try the objective before accepting: no prompt, no effect.
	r["walk_to_pickup_early"] = await _approach(obj)
	await _tap(KEY_F)
	r["pickup_refused_before_accept"] = st.stage(Q) == 0 and st.inventory.count("coffee_token") == 0 and player.interaction.current_target != obj
	# 2. Talk to Luke and accept.
	r["walk_to_luke"] = await _approach(luke)
	r["target_luke"] = player.interaction.current_target == luke
	await _tap(KEY_F)
	r["offer_node"] = director.runner != null and director.runner.node_id == "offer"
	await _choose(1)
	r["accepted"] = st.stage(Q) == 1 and director.runner.node_id == "accepted"
	r["status_shows_objective"] = director.status_panel.build_text().contains("Pick up a coffee token at Sunday to Sunday")
	await _choose(1)
	r["closed_after_accept"] = not director.is_dialogue_open()
	# 3. Travel to Sunday to Sunday and use the exterior pickup proxy.
	r["walk_to_pickup"] = await _approach(obj)
	r["target_pickup"] = player.interaction.current_target == obj
	await _tap(KEY_F)
	r["objective_complete"] = st.stage(Q) == 2 and st.inventory.count("coffee_token") == 1
	await _frames(30)
	await _tap(KEY_F)
	r["pickup_not_repeatable"] = st.inventory.count("coffee_token") == 1 and player.interaction.current_target != obj
	r["feedback_pickup"] = director.feedback_log.has("Picked up: Coffee token")
	# 4. Return to Luke and hand over.
	r["walk_back"] = await _approach(luke)
	await _tap(KEY_F)
	r["return_node"] = director.runner.node_id == "return"
	await _choose(1)
	r["rewarded_node"] = director.runner.node_id == "rewarded" and st.stage(Q) == 3
	await _choose(1)
	r["reward_once"] = rewards[0] == 1 and st.cash == 25 and st.get_reputation("luke") == 30 and st.inventory.count("coffee_token") == 0
	r["still_unemployed"] = st.employment == "unemployed"
	# 5. Mash F on Luke afterwards: "after" node only, no further reward.
	for i in 3:
		await _frames(20)
		await _tap(KEY_F)
		if director.is_dialogue_open():
			r["after_node_%d" % i] = director.runner.node_id == "after"
			await _tap(KEY_ENTER, KEY_ENTER)
	r["no_repeat_reward"] = rewards[0] == 1 and st.cash == 25 and st.get_reputation("luke") == 30
	r["feedback_reward"] = Array(director.feedback_log).any(func(t): return t.begins_with("Favor complete: Coffee Run. +30 Luke reputation, +$5"))
	r["stage_log"] = log == ["%s:0>1" % Q, "%s:1>2" % Q, "%s:2>3" % Q]
	var failed := r.keys().filter(func(k): return not r[k])
	_rec("I03", failed.is_empty(), "complete favor playable end-to-end in the fixture: accept → travel → exterior pickup → return → reward + dialogue feedback; no pickup before accept; no repeat pickup or reward",
		"failed=%s log=%s cash=%d luke=%d rewards=%d player_end=%s" % [failed, log, st.cash, st.get_reputation("luke"), rewards[0], player.global_position.snappedf(0.01)],
		"runtime (player walked by analog InputMap actions with real physics, F/1/Enter as parsed key events)")


func i04_save_reload_in_game() -> void:
	var name := "i04.json"
	await _start(FIXTURE, name)
	var st := director.state
	var r := {}
	var luke: NpcInteractable = director.npcs["luke"]
	var obj: ObjectiveInteractable = director.objectives[Q]
	await _approach(luke); await _tap(KEY_F); await _choose(1); await _choose(1)
	await _approach(obj); await _tap(KEY_F)
	r["at_stage2"] = st.stage(Q) == 2
	await _tap(KEY_F5)
	var path := director.save_path
	r["saved_file"] = FileAccess.file_exists(path) and director.feedback_log.has("Game saved")
	# Drop the favor through dialogue, then F9 restores the saved progress.
	await _approach(luke); await _tap(KEY_F)
	await _choose(3)  # "I can't do this one right now."
	await _choose(1)
	r["dropped"] = st.stage(Q) == 0 and st.inventory.count("coffee_token") == 0
	await _tap(KEY_F9)
	r["f9_restores"] = st.stage(Q) == 2 and st.inventory.count("coffee_token") == 1 and director.feedback_log.has("Game loaded")
	r["status_after_load"] = director.status_panel.build_text().contains("Bring the coffee token back")
	# Fresh process-equivalent: a new Main instance autoloads the same file.
	await _start(FIXTURE, name, false)
	st = director.state
	r["autoload_stage2"] = st.stage(Q) == 2 and st.inventory.count("coffee_token") == 1 and st.cash == 20
	luke = director.npcs["luke"]
	await _approach(luke); await _tap(KEY_F); await _choose(1); await _choose(1)
	r["turned_in_after_reload"] = st.stage(Q) == 3 and st.cash == 25 and st.get_reputation("luke") == 30
	await _tap(KEY_F5)
	await _start(FIXTURE, name, false)
	st = director.state
	var rewards := [0]
	st.reward_granted.connect(func(_q, _r): rewards[0] += 1)
	await _approach(director.npcs["luke"]); await _tap(KEY_F)
	r["after_node_post_reload"] = director.runner.node_id == "after"
	await _choose(1)
	r["no_duplicate_after_reload"] = rewards[0] == 0 and st.cash == 25 and st.get_reputation("luke") == 30 and st.stage(Q) == 3
	# Corrupt the save: startup falls back to a new game and keeps the bad file.
	_write_text(path, "{ not json")
	await _start(FIXTURE, name, false)
	r["corrupt_fallback_new_game"] = director.active and director.state.stage(Q) == 0 and director.state.cash == 20
	r["corrupt_file_kept"] = FileAccess.file_exists(path + ".rejected") and not FileAccess.file_exists(path)
	r["corrupt_feedback"] = Array(director.feedback_log).any(func(t): return t.begins_with("Save could not be loaded"))
	var failed := r.keys().filter(func(k): return not r[k])
	_rec("I04", failed.is_empty(), "F5/F9 save and load in game; progression (stage, token, cash, reputation) persists across a fresh Main instance; reload never duplicates the reward; corrupt save falls back safely",
		"failed=%s save=%s" % [failed, path], "runtime (parsed F5/F9 key events; isolated user://m03_test_saves)")


func i05_status_ui() -> void:
	await _start(FIXTURE, "i05.json")
	var sp := director.status_panel
	var r := {}
	var t := sp.build_text()
	r["content"] = t.contains("Cash: $20") and t.contains("Items: none") and t.contains("Employment: Unemployed") and STAFF.all(func(s): return t.contains(content.npc_name(s) + " 0"))
	await _tap(KEY_TAB)
	r["tab_collapses"] = not sp.expanded and not sp.build_text().contains("Reputation")
	await _tap(KEY_TAB)
	r["tab_expands"] = sp.expanded
	var sizes := {}
	if DisplayServer.get_name() == "headless":
		var vr := main.get_viewport().get_visible_rect()
		r["inside_1280x720"] = vr.encloses(sp.panel_rect())
		_rec("I05", not r.values().has(false), "status shows objective/items/cash/six reputations/employment; Tab toggles; panel inside 1280x720",
			"checks=%s rect=%s" % [r, sp.panel_rect()], "runtime (headless)", "Window resizing needs a display; see the Xvfb run for 1280x720 → 640x360.")
		return
	# Real window resizes under X11 (canvas_items stretch, aspect expand).
	await _approach(director.npcs["luke"])
	await _tap(KEY_F)  # open dialogue so both panels are checked together
	for sz in [Vector2i(1280, 720), Vector2i(1024, 768), Vector2i(960, 540), Vector2i(800, 450), Vector2i(640, 360)]:
		DisplayServer.window_set_size(sz)
		for i in 10:
			await process_frame
		var vp := main.get_viewport()
		var vr := vp.get_visible_rect()
		var scale := UiScale.physical_per_logical(vp)
		var srect := sp.panel_rect()
		var drect := director.dialogue_panel.panel_rect()
		var phys_font := sp.current_font_px() * scale
		var dphys := director.dialogue_panel.current_font_px() * scale
		var ok := vr.encloses(srect) and vr.encloses(drect) and not srect.intersects(drect) and phys_font >= 12.5 and dphys >= 12.5
		sizes["%dx%d" % [sz.x, sz.y]] = {"ok": ok, "status_font_phys": snappedf(phys_font, 0.1), "dialogue_font_phys": snappedf(dphys, 0.1), "window": DisplayServer.window_get_size()}
		r["size_%dx%d" % [sz.x, sz.y]] = ok
	DisplayServer.window_set_size(Vector2i(1280, 720))
	await _tap(KEY_ESCAPE, KEY_ESCAPE)
	var failed := r.keys().filter(func(k): return not r[k])
	_rec("I05", failed.is_empty(), "status shows objective/items/cash/six reputations/employment; Tab toggles; status and dialogue panels stay inside the view, do not overlap, and text stays ≥12.5 physical px from 1280x720 down to 640x360",
		"failed=%s sizes=%s" % [failed, sizes], "runtime (X11 window resize)")


# ---------------------------------------------------------------- W: real world adapter

func w01_real_world() -> void:
	if not ResourceLoader.exists(REAL_WORLD):
		_not_run("W01", "optional adapter works on the real world", "world scene not present on this branch")
		return
	await _start(REAL_WORLD, "w01.json")
	var r := {"active": director.active}
	if not director.active:
		_rec("W01", false, "adapter active on real world", "inactive: %s" % director.inactive_reason)
		return
	var ids := director.entrances.keys()
	ids.sort()
	var want := BUSINESS_IDS.duplicate()
	want.sort()
	r["five_ids_bound_unchanged"] = ids == want
	var space := main.world.get_world_3d().direct_space_state
	var lukes: Node3D = main.world.get_node(^"Entrances/lukes")
	var shape := SphereShape3D.new()
	shape.radius = 0.25
	var q := PhysicsShapeQueryParameters3D.new()
	q.shape = shape
	q.collision_mask = 1
	var positions := {}
	var spawn_pos: Vector3 = (main.world.get_node(^"PlayerSpawn") as Node3D).global_position
	for id in STAFF:
		var n: Node3D = director.npcs[id]
		var p := n.global_position
		q.transform = Transform3D(Basis(), p + Vector3.UP * 0.9)
		var clear := space.intersect_shape(q, 1).is_empty()
		var down := space.intersect_ray(PhysicsRayQueryParameters3D.create(p + Vector3.UP, p + Vector3.DOWN, 1))
		var on_floor := not down.is_empty() and absf(down.position.y - p.y) < 0.05
		var level := absf(p.y - lukes.global_position.y) < 0.07
		var spawn_free := Vector2(p.x - spawn_pos.x, p.z - spawn_pos.z).length() >= 1.3
		for other in STAFF:
			if other != id and director.npcs[other].global_position.distance_to(p) < 1.0:
				clear = false
		r["npc_%s_valid" % id] = clear and on_floor and level and spawn_free and p.distance_to(lukes.global_position) < 9.0
		positions[id] = p.snappedf(0.01)
	var obj: ObjectiveInteractable = director.objectives[Q]
	var s2s: Node3D = main.world.get_node(^"Entrances/sunday_to_sunday")
	r["objective_near_sunday_to_sunday"] = obj.global_position.distance_to(s2s.global_position) < 5.0 and absf(obj.global_position.y - s2s.global_position.y) < 0.07
	# Loop through the real InteractionController on real world collision
	# (teleported between points; walking routes on real streets are a playtest item).
	var st := director.state
	var luke: NpcInteractable = director.npcs["luke"]
	var stand := func(n: Node3D):
		var f := -n.global_basis.z
		f.y = 0
		player.place_at(Transform3D(Basis.looking_at(-f.normalized(), Vector3.UP), n.global_position + f.normalized() * 0.8))
	stand.call(luke)
	await _frames(20)
	r["luke_targeted"] = player.interaction.current_target == luke
	await _tap(KEY_F); await _choose(1); await _choose(1)
	stand.call(obj)
	await _frames(20)
	r["pickup_targeted"] = player.interaction.current_target == obj
	await _tap(KEY_F)
	stand.call(luke)
	await _frames(20)
	await _tap(KEY_F); await _choose(1); await _choose(1)
	r["loop_complete_real_world"] = st.stage(Q) == 3 and st.cash == 25 and st.get_reputation("luke") == 30
	# Existing Main.entry_requested contract still works for a real entrance.
	var got := [""]
	main.entry_requested.connect(func(id): got[0] = id)
	await _frames(20)
	(director.entrances["lukes"] as BusinessEntrance).interact(player)
	await _frames(2)
	r["entry_requested_intact"] = got[0] == "lukes" and main.last_entry_request == "lukes"
	var failed := r.keys().filter(func(k): return not r[k])
	var rejected := director.adapter_rejected
	_rec("W01", failed.is_empty(), "optional adapter on the real broome_orchard world (unedited): 6 NPCs on walkable, unobstructed ground near the lukes marker; pickup proxy at sunday_to_sunday; favor completes through the real InteractionController; entry_requested intact",
		"failed=%s npc_pos=%s spacing=%.2f objective=%s rejected_candidates=%d" % [failed, positions, director.npc_spacing_m, obj.global_position.snappedf(0.01), rejected], "runtime (teleport between points; real world collision)")


# ---------------------------------------------------------------- C: character interfaces

func c01_wardrobe_and_animation() -> void:
	await _start(FIXTURE, "c01.json")
	var r := {}
	var wa := player.get_node(^"VisualRoot/Attachments") as WardrobeAttachments
	r["contract_slots"] = Array(WardrobeAttachments.SLOTS) == ["headwear", "top", "pants", "shoes"]
	r["mounts_present"] = wa != null and wa.missing_mounts().is_empty()
	var placeholder_kept := player.get_node_or_null(^"VisualRoot/PlaceholderAndroid") != null
	r["placeholder_avatar_kept"] = placeholder_kept
	# Neutral engineering probe (a plain box), not clothing art.
	var probes := {}
	for slot in WardrobeAttachments.SLOTS:
		var probe := MeshInstance3D.new()
		probe.mesh = BoxMesh.new()
		probe.set_meta(&"wardrobe_slot", slot)
		probes[slot] = probe
		r["equip_" + slot] = wa.equip(slot, probe) and probe.get_parent() == wa.get_mount(slot) and probe.global_position.is_equal_approx(wa.get_mount(slot).global_position)
	var wrong := MeshInstance3D.new()
	wrong.set_meta(&"wardrobe_slot", "shoes")
	r["slot_mismatch_rejected"] = not wa.equip("headwear", wrong)
	r["unknown_slot_rejected"] = not wa.equip("cape", MeshInstance3D.new())
	var replacement := MeshInstance3D.new()
	r["replace_detaches_old"] = wa.equip("top", replacement) and probes["top"].get_parent() == null and wa.get_equipped("top") == replacement
	r["unequip_returns"] = wa.unequip("top") == replacement and wa.get_equipped("top") == null
	probes["top"].free(); replacement.free(); wrong.free()
	for slot in ["headwear", "pants", "shoes"]:
		wa.unequip(slot).free()
	# Animation adapter: no clips → tracks state silently.
	var aa := player.get_node(^"AnimationAdapter") as AnimationAdapter
	cam.yaw_deg = 0.0
	Input.action_press(&"move_forward")
	await _frames(40)
	var walking_state := aa.current_state
	_release_moves()
	await _frames(40)
	r["no_anim_player_graceful"] = aa.anim_player == null and aa.current_clip == "" and walking_state == "walk" and aa.current_state == "idle"
	# Inject a rig stand-in with ONLY an idle clip: walk falls back to idle.
	var ap := AnimationPlayer.new()
	var lib := AnimationLibrary.new()
	var idle := Animation.new()
	idle.length = 1.0
	idle.loop_mode = Animation.LOOP_LINEAR
	lib.add_animation(&"idle", idle)
	ap.add_animation_library(&"", lib)
	player.get_node(^"VisualRoot").add_child(ap)
	aa.refresh()
	Input.action_press(&"move_forward"); Input.action_press(&"sprint")
	await _frames(90)
	var run_state := aa.current_state
	var run_clip := aa.current_clip
	_release_moves()
	r["missing_clip_falls_back"] = aa.anim_player == ap and run_state == "run" and run_clip == "idle" and ap.current_animation == "idle"
	ap.queue_free()
	await _frames(2)
	var failed := r.keys().filter(func(k): return not r[k])
	_rec("C01", failed.is_empty(), "placeholder avatar and 4 slot mounts preserved; equip/replace/unequip contract with slot validation; animation adapter degrades gracefully with no AnimationPlayer or missing clips",
		"failed=%s" % [failed], "runtime (neutral box probes; no clothing art)")


# ---------------------------------------------------------------- report

func _teardown() -> void:
	_release_moves()
	if is_instance_valid(main):
		main.queue_free()


func _write_report() -> void:
	var doc := {
		"suite": "M03-C gameplay",
		"engine": Engine.get_version_info().string,
		"display": DisplayServer.get_name(),
		"renderer": RenderingServer.get_current_rendering_method(),
		"physics_ticks_per_second": Engine.physics_ticks_per_second,
		"results": results,
	}
	var f := FileAccess.open(report_path, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify(doc, "  ", false))
		f.close()
		print("[m03] report: %s" % ProjectSettings.globalize_path(report_path))
