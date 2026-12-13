class_name DialogueRunner
extends RefCounted
## Walks one authored dialogue graph for one NPC against a GameState.
## Content (GameContent.dialogues) is read-only. The only side effects are
## the explicit option actions, which go through GameState's validated
## quest API, so dialogue can never bypass quest rules.
##
## View model returned by `current()`:
##   {"node_id", "speaker", "text", "options": [{"text", "index"}]}
## Only options whose `when` condition holds are visible.

signal action_performed(action: Dictionary, ok: bool, error: String)

var content: GameContent
var state: GameState
var npc_id: String
var dialogue_id: String
var node_id: String = ""
var is_open: bool = false
var _visible_options: Array = []


func _init(game_content: GameContent, game_state: GameState, for_npc: String) -> void:
	content = game_content
	state = game_state
	npc_id = for_npc
	dialogue_id = content.npcs[for_npc].dialogue if content.npcs.has(for_npc) else ""


## Picks the first entry whose condition holds. Returns false if none.
func start() -> bool:
	is_open = false
	node_id = ""
	if not content.dialogues.has(dialogue_id):
		push_warning("[Dialogue] npc '%s' has no dialogue '%s'" % [npc_id, dialogue_id])
		return false
	for e in content.dialogues[dialogue_id].entries:
		if _holds(e.get("when", {})):
			return _enter(str(e.node))
	return false


func current() -> Dictionary:
	if not is_open:
		return {}
	var node: Dictionary = content.dialogues[dialogue_id].nodes[node_id]
	var opts := []
	for i in _visible_options.size():
		opts.append({"text": _fmt(str(_visible_options[i].text)), "index": i})
	var speaker := str(node.get("speaker", "$npc"))
	return {
		"node_id": node_id,
		"speaker": content.npc_name(npc_id) if speaker == "$npc" else speaker,
		"text": _fmt(str(node.text)),
		"options": opts,
	}


## Chooses a visible option. Performs its action (if any), then moves to
## `next`, or to `fail_next` if the action was rejected. Returns true while
## the dialogue is still open afterwards.
func choose(index: int) -> bool:
	if not is_open or index < 0 or index >= _visible_options.size():
		return is_open
	var opt: Dictionary = _visible_options[index]
	var next: Variant = opt.get("next")
	var act: Variant = opt.get("action")
	if act is Dictionary:
		var ok := _perform(act)
		action_performed.emit(act, ok, "" if ok else state.last_error)
		if not ok:
			next = opt.get("fail_next")
	if next == null:
		close()
		return false
	return _enter(str(next))


func close() -> void:
	is_open = false
	node_id = ""
	_visible_options = []


func _enter(id: String) -> bool:
	var nodes: Dictionary = content.dialogues[dialogue_id].nodes
	if not nodes.has(id):
		push_error("[Dialogue] unknown node '%s' in '%s'" % [id, dialogue_id])
		close()
		return false
	node_id = id
	_visible_options = []
	for opt in nodes[id].options:
		if _holds(opt.get("when", {})):
			_visible_options.append(opt)
	if _visible_options.is_empty():
		# Never trap the player in a node with no way out.
		_visible_options.append({"text": "[Leave]", "next": null})
	is_open = true
	return true


func _perform(act: Dictionary) -> bool:
	var q := str(act.get("quest", ""))
	match str(act.get("type", "")):
		"accept_quest":
			return state.accept_quest(q)
		"complete_objective":
			return state.complete_objective(q)
		"turn_in_quest":
			return state.turn_in_quest(q)
		"abandon_quest":
			return state.abandon_quest(q)
	state.last_error = "unknown action %s" % act
	return false


func _holds(when: Variant) -> bool:
	if not when is Dictionary:
		return false
	for k in when:
		var v: Array = when[k]
		match k:
			"quest_stage":
				if state.stage(str(v[0])) != int(v[1]):
					return false
			"has_item":
				if not state.inventory.has(str(v[0]), int(v[1])):
					return false
			_:
				return false
	return true


func _fmt(text: String) -> String:
	return text.replace("{npc}", content.npc_name(npc_id))
