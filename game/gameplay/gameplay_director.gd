class_name GameplayDirector
extends Node
## Composes the M03 favor loop on top of Main without changing Main's
## contract (Main.entry_requested, player_spawned and --world= all stay as
## they were). Child of Main in game/main.tscn.
##
## Activation is automatic and conservative. The director only activates if
## the loaded world exposes a BusinessEntrance for every business the active
## content needs (giver anchor `lukes` plus each active quest destination).
## Otherwise it stays inert, so worlds such as the M01 fixture behave exactly
## as before.
##
## Keys (raw keys, no project.godot changes): F interact (existing action),
## F5 save, F9 load, Tab toggle status detail. Dialogue: see DialoguePanel.
## Command-line user args: --save-path=user://….json, --new-game (skip autoload).

signal activated
signal dialogue_opened(npc_id: String)
signal dialogue_closed(npc_id: String)
signal feedback(text: String)

@export var content_dir: String = GameContent.DEFAULT_DIR
@export var save_path: String = SaveService.DEFAULT_PATH
@export var autoload_save: bool = true

var active: bool = false
var inactive_reason: String = "not started"
var main: Main
var player: Player
var content: GameContent
var state: GameState
var entrances: Dictionary = {}   ## business_id -> BusinessEntrance
var npcs: Dictionary = {}        ## npc_id -> NpcInteractable
var objectives: Dictionary = {}  ## quest_id -> ObjectiveInteractable
var dialogue_panel: DialoguePanel
var status_panel: StatusPanel
var runner: DialogueRunner
var open_npc: String = ""
var adapter_report: Array[Dictionary] = []
var adapter_rejected: int = 0
var npc_spacing_m: float = 0.0
var feedback_log: PackedStringArray = []
var _actors: Node3D


func _ready() -> void:
	main = get_parent() as Main
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--save-path="):
			var p := arg.substr(12)
			if SaveService.is_allowed_path(p):
				save_path = p
			else:
				push_warning("[Gameplay] ignoring --save-path '%s' (must be user://….json)" % p)
		elif arg == "--new-game":
			autoload_save = false
	if main == null:
		inactive_reason = "parent is not Main"
		return
	main.player_spawned.connect(func(p: Player): _setup.call_deferred(p))


func _setup(p: Player) -> void:
	player = p
	content = GameContent.load_from(content_dir)
	if not content.is_valid():
		_inactive("content invalid: %s" % "; ".join(content.errors))
		return
	for node in main.world.find_children("*", "BusinessEntrance", true, false):
		var e := node as BusinessEntrance
		if not e.business_id.is_empty() and not entrances.has(e.business_id):
			entrances[e.business_id] = e
	var missing: PackedStringArray = []
	for id in content.required_business_ids():
		if not entrances.has(id):
			missing.append(id)
	if not missing.is_empty():
		_inactive("world has no entrance for %s" % ", ".join(missing))
		return

	state = GameState.new(content)
	state.quest_stage_changed.connect(_on_stage_changed)
	state.reward_granted.connect(_on_reward)
	state.employment_changed.connect(func(_o: String, n: String): _say("Employment: %s" % n.replace("_", " ")))
	if autoload_save:
		_autoload()

	# Collision for the world must be registered before slot probing.
	await get_tree().physics_frame
	await get_tree().physics_frame
	_actors = Node3D.new()
	_actors.name = "GameplayActors"
	main.add_child(_actors)
	if not _spawn_npcs() or not _spawn_objectives():
		_inactive("could not place NPCs/objectives near entrance markers (see adapter report)")
		_actors.queue_free()
		return

	status_panel = StatusPanel.new()
	status_panel.name = "StatusPanel"
	add_child(status_panel)
	status_panel.bind(content, state)
	dialogue_panel = DialoguePanel.new()
	dialogue_panel.name = "DialoguePanel"
	add_child(dialogue_panel)
	dialogue_panel.option_selected.connect(_on_option)
	dialogue_panel.cancel_requested.connect(close_dialogue)
	active = true
	inactive_reason = ""
	print("[Gameplay] active: %d NPCs at '%s' (spacing %.2f m), %d objective proxies, save=%s" % [npcs.size(), content.anchor_business_id, npc_spacing_m, objectives.size(), save_path])
	activated.emit()


func _inactive(reason: String) -> void:
	active = false
	inactive_reason = reason
	print("[Gameplay] inactive: %s" % reason)


func _autoload() -> void:
	var r := SaveService.load_into(state, save_path)
	if r.ok:
		_say("Save loaded")
	elif not r.missing:
		var moved := SaveService.quarantine(save_path)
		_say("Save could not be loaded (%s). New game started; old file kept as %s" % [r.error, moved if not moved.is_empty() else "(not moved)"])


func _spawn_npcs() -> bool:
	var adapter := NpcSpawnAdapter.new()
	var anchor: Node3D = entrances[content.anchor_business_id]
	# Keep the player's spawn point free so nobody starts inside a mannequin.
	var slots := adapter.place(main.world, anchor, content.npc_order, PackedVector3Array([player.global_position]))
	adapter_report.append_array(adapter.last_report)
	adapter_rejected += adapter.rejected_count
	npc_spacing_m = adapter.used_spacing_m
	if slots.size() != content.npc_order.size():
		return false
	for i in content.npc_order.size():
		var id: String = content.npc_order[i]
		var npc := NpcInteractable.new()
		npc.name = "Npc_%s" % id
		npc.npc_id = id
		npc.display_name = content.npc_name(id)
		npc.role_label = content.npcs[id].role
		_actors.add_child(npc)
		npc.global_transform = slots[i]
		npc.talk_requested.connect(open_dialogue)
		npcs[id] = npc
	return true


func _spawn_objectives() -> bool:
	for q in content.active_quest_ids():
		var def: Dictionary = content.quests[q]
		var e: BusinessEntrance = entrances[def.destination]
		var adapter := NpcSpawnAdapter.new()
		var avoid := PackedVector3Array()
		for n in npcs.values():
			avoid.append(n.global_position)
		var slots := adapter.place(main.world, e, PackedStringArray(["objective_" + q]), avoid)
		adapter_report.append_array(adapter.last_report)
		adapter_rejected += adapter.rejected_count
		if slots.is_empty():
			return false
		var obj := ObjectiveInteractable.new()
		obj.name = "Objective_%s" % q
		obj.quest_id = q
		obj.business_id = def.destination
		obj.prompt_text = str(def.objective.get("proxy_prompt", "Pick up"))
		obj.state = state
		_actors.add_child(obj)
		obj.global_transform = slots[0]
		obj.objective_requested.connect(_on_objective)
		objectives[q] = obj
	return true


# ---------------------------------------------------------------- dialogue

func open_dialogue(npc_id: String) -> bool:
	if not active or not open_npc.is_empty() or not content.npcs.has(npc_id):
		return false
	runner = DialogueRunner.new(content, state, npc_id)
	if not runner.start():
		return false
	open_npc = npc_id
	_set_world_interaction(false)
	player.set_gameplay_input_enabled(false)
	dialogue_panel.show_view(runner.current())
	print("[Gameplay] dialogue open: %s node=%s" % [npc_id, runner.node_id])
	dialogue_opened.emit(npc_id)
	return true


func close_dialogue() -> void:
	if open_npc.is_empty():
		return
	var id := open_npc
	if runner:
		runner.close()
	dialogue_panel.hide_panel()
	open_npc = ""
	player.set_gameplay_input_enabled(true)
	_set_world_interaction(true)
	print("[Gameplay] dialogue closed: %s" % id)
	dialogue_closed.emit(id)


func is_dialogue_open() -> bool:
	return not open_npc.is_empty()


func _on_option(index: int) -> void:
	if runner == null or not runner.is_open:
		return
	if runner.choose(index):
		dialogue_panel.show_view(runner.current())
		print("[Gameplay] dialogue node: %s" % runner.node_id)
	else:
		close_dialogue()


func _set_world_interaction(enabled: bool) -> void:
	for n in npcs.values():
		n.talk_enabled = enabled
	for o in objectives.values():
		o.talk_enabled = enabled


# ---------------------------------------------------------------- feedback

func _on_objective(quest_id: String) -> void:
	if state.complete_objective(quest_id):
		var obj: Dictionary = content.quests[quest_id].objective
		_say("Picked up: %s" % content.item_name(obj.item))
	else:
		_say("Can't do that now (%s)" % state.last_error)


func _on_stage_changed(quest_id: String, old_stage: int, new_stage: int) -> void:
	print("[Gameplay] quest %s %s -> %s" % [quest_id, GameContent.STAGE_NAMES[old_stage], GameContent.STAGE_NAMES[new_stage]])
	var title: String = content.quests[quest_id].title
	if new_stage == GameContent.STAGE_ACCEPTED:
		_say("Favor accepted: %s" % title)
	elif new_stage == GameContent.STAGE_NOT_STARTED:
		_say("Favor dropped: %s (you can take it again)" % title)


func _on_reward(quest_id: String, reward: Dictionary) -> void:
	var parts: PackedStringArray = []
	for staff in reward.reputation:
		parts.append("+%d %s reputation" % [reward.reputation[staff], content.npc_name(staff)])
	if int(reward.cash) > 0:
		parts.append("+$%d" % reward.cash)
	for item in reward.items:
		parts.append("+%d %s" % [reward.items[item], content.item_name(item)])
	_say("Favor complete: %s. %s" % [content.quests[quest_id].title, ", ".join(parts)])


func _say(text: String) -> void:
	feedback_log.append(text)
	print("[Gameplay] " + text)
	if status_panel:
		status_panel.show_toast(text)
	elif main and main.hud:
		main.hud.show_event(text)
	feedback.emit(text)


# ---------------------------------------------------------------- save / input

func save_game() -> bool:
	var err := SaveService.save(state, save_path)
	_say("Game saved" if err.is_empty() else "Save failed: " + err)
	return err.is_empty()


func load_game() -> bool:
	var r := SaveService.load_into(state, save_path)
	if r.ok:
		_say("Game loaded")
	else:
		_say("Load failed (%s). Progress unchanged" % r.error)
	return r.ok


func _unhandled_input(event: InputEvent) -> void:
	if not active or is_dialogue_open():
		return
	if not event is InputEventKey or not event.pressed or event.echo:
		return
	match (event as InputEventKey).physical_keycode:
		KEY_F5:
			save_game()
		KEY_F9:
			load_game()
		KEY_TAB:
			status_panel.toggle()
		_:
			return
	get_viewport().set_input_as_handled()
