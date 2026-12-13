class_name GameContent
extends RefCounted
## Read-only authored content (items, NPCs, quests, dialogue) loaded from JSON.
## Content is never mutated at runtime. All progression lives in GameState.
## Cross-references are validated on load. `errors` lists every problem
## found, and `is_valid()` is false if any exist.

const DEFAULT_DIR := "res://game/content"
const STAGE_NOT_STARTED := 0
const STAGE_ACCEPTED := 1
const STAGE_OBJECTIVE_COMPLETE := 2
const STAGE_TURNED_IN := 3
const STAGE_NAMES := ["not_started", "accepted", "objective_complete", "turned_in"]
const EMPLOYMENT_STATES := ["unemployed", "trial_unlocked", "trial_complete", "hired"]
const QUEST_ACTIVE := "active"
const QUEST_DRAFT_INACTIVE := "draft_inactive"
const ACTION_TYPES := ["accept_quest", "complete_objective", "turn_in_quest", "abandon_quest"]

var items: Dictionary = {}        ## item_id -> {id,name,quest_item,max_stack}
var item_order: PackedStringArray = []
var npcs: Dictionary = {}         ## npc_id -> {id,name,role,quest,dialogue}
var npc_order: PackedStringArray = []  ## staff order as authored
var quests: Dictionary = {}       ## quest_id -> definition
var quest_order: PackedStringArray = []
var dialogues: Dictionary = {}    ## dialogue_id -> {entries,nodes}
var anchor_business_id: String = "lukes"
var trial_threshold: int = 30
var trial_tasks: PackedStringArray = []
var errors: PackedStringArray = []


static func load_from(dir: String = DEFAULT_DIR) -> GameContent:
	var c := GameContent.new()
	var items_doc: Variant = c._read_json(dir.path_join("items.json"))
	var npcs_doc: Variant = c._read_json(dir.path_join("npcs.json"))
	var quests_doc: Variant = c._read_json(dir.path_join("quests.json"))
	var dialogue_doc: Variant = c._read_json(dir.path_join("dialogue.json"))
	if c.errors.is_empty():
		c._ingest(items_doc, npcs_doc, quests_doc, dialogue_doc)
	if not c.errors.is_empty():
		for e in c.errors:
			push_error("[GameContent] " + e)
	return c


## Builds content from in-memory dictionaries (used by tests and fixtures).
static func from_dicts(items_doc: Dictionary, npcs_doc: Dictionary, quests_doc: Dictionary, dialogue_doc: Dictionary) -> GameContent:
	var c := GameContent.new()
	c._ingest(items_doc, npcs_doc, quests_doc, dialogue_doc)
	return c


func is_valid() -> bool:
	return errors.is_empty()


func is_quest_active(quest_id: String) -> bool:
	return quests.has(quest_id) and quests[quest_id].status == QUEST_ACTIVE


func active_quest_ids() -> PackedStringArray:
	var out: PackedStringArray = []
	for q in quest_order:
		if is_quest_active(q):
			out.append(q)
	return out


func item_name(item_id: String) -> String:
	return items[item_id].name if items.has(item_id) else item_id


func npc_name(npc_id: String) -> String:
	return npcs[npc_id].name if npcs.has(npc_id) else npc_id


## Business IDs the active content needs in the world (giver anchor + destinations).
func required_business_ids() -> PackedStringArray:
	var out: PackedStringArray = [anchor_business_id]
	for q in active_quest_ids():
		var dest: Variant = quests[q].destination
		if dest is String and not out.has(dest):
			out.append(dest)
	return out


# ---------------------------------------------------------------- loading

func _read_json(path: String) -> Variant:
	if not FileAccess.file_exists(path):
		errors.append("missing content file %s" % path)
		return null
	var text := FileAccess.get_file_as_string(path)
	var json := JSON.new()
	if json.parse(text) != OK:
		errors.append("%s: JSON parse error line %d: %s" % [path, json.get_error_line(), json.get_error_message()])
		return null
	if not json.data is Dictionary:
		errors.append("%s: root must be an object" % path)
		return null
	return json.data


static func _int(v: Variant, fallback: int = -1) -> int:
	if v is int:
		return v
	if v is float and is_finite(v) and v == floorf(v) and absf(v) < 1e9:
		return int(v)
	return fallback


static func _is_snake_id(s: Variant) -> bool:
	if not s is String or (s as String).is_empty():
		return false
	var re := RegEx.create_from_string("^[a-z][a-z0-9_]*$")
	return re.search(s) != null


func _ingest(items_doc: Variant, npcs_doc: Variant, quests_doc: Variant, dialogue_doc: Variant) -> void:
	# Items
	for it in (items_doc as Dictionary).get("items", []):
		if not it is Dictionary or not _is_snake_id(it.get("id")):
			errors.append("item with invalid id: %s" % [it])
			continue
		if items.has(it.id):
			errors.append("duplicate item id %s" % it.id)
			continue
		items[it.id] = {"id": it.id, "name": str(it.get("name", it.id)), "quest_item": bool(it.get("quest_item", false)), "max_stack": maxi(1, _int(it.get("max_stack", 99), 99))}
		item_order.append(it.id)

	# NPCs
	anchor_business_id = str((npcs_doc as Dictionary).get("anchor_business_id", "lukes"))
	for n in (npcs_doc as Dictionary).get("npcs", []):
		if not n is Dictionary or not _is_snake_id(n.get("id")):
			errors.append("npc with invalid id: %s" % [n])
			continue
		if npcs.has(n.id):
			errors.append("duplicate npc id %s" % n.id)
			continue
		npcs[n.id] = {"id": n.id, "name": str(n.get("name", n.id)), "role": str(n.get("role", "")), "quest": str(n.get("quest", "")), "dialogue": str(n.get("dialogue", ""))}
		npc_order.append(n.id)

	# Quests + employment
	var qd := quests_doc as Dictionary
	var emp: Dictionary = qd.get("employment", {})
	trial_threshold = _int(emp.get("trial_threshold_per_staff", 30), -1)
	if trial_threshold < 0 or trial_threshold > 100:
		errors.append("trial_threshold_per_staff must be an integer 0..100")
	for t in emp.get("trial_tasks", []):
		if t is Dictionary and _is_snake_id(t.get("id")):
			trial_tasks.append(t.id)
	for q in qd.get("quests", []):
		if not q is Dictionary or not _is_snake_id(q.get("id")):
			errors.append("quest with invalid id: %s" % [q])
			continue
		if quests.has(q.id):
			errors.append("duplicate quest id %s" % q.id)
			continue
		var def := (q as Dictionary).duplicate(true)
		def.status = str(def.get("status", QUEST_DRAFT_INACTIVE))
		if not def.status in [QUEST_ACTIVE, QUEST_DRAFT_INACTIVE]:
			errors.append("quest %s has unknown status %s" % [q.id, def.status])
		if not npcs.has(str(def.get("giver", ""))):
			errors.append("quest %s giver '%s' is not a known npc" % [q.id, def.get("giver")])
		def.reward = _normalize_reward(q.id, def.get("reward", {}))
		if def.status == QUEST_ACTIVE:
			var obj: Variant = def.get("objective")
			if not obj is Dictionary or obj.get("type") != "collect" or not items.has(str(obj.get("item", ""))):
				errors.append("active quest %s needs a collect objective with a known item" % q.id)
			elif _int(obj.get("count", 1)) < 1:
				errors.append("quest %s objective count must be >= 1" % q.id)
			else:
				obj.count = _int(obj.get("count", 1))
			if not def.get("destination") is String:
				errors.append("active quest %s needs an in-scope destination business id" % q.id)
		quests[q.id] = def
		quest_order.append(q.id)
	for npc_id in npc_order:
		var qid: String = npcs[npc_id].quest
		if not qid.is_empty() and not quests.has(qid):
			errors.append("npc %s references unknown quest %s" % [npc_id, qid])

	# Dialogue
	dialogues = ((dialogue_doc as Dictionary).get("dialogues", {}) as Dictionary).duplicate(true)
	for npc_id in npc_order:
		var did: String = npcs[npc_id].dialogue
		if not dialogues.has(did):
			errors.append("npc %s references unknown dialogue %s" % [npc_id, did])
	for did in dialogues:
		_validate_dialogue(did, dialogues[did])


func _normalize_reward(qid: String, r: Variant) -> Dictionary:
	var out := {"cash": 0, "reputation": {}, "items": {}}
	if not r is Dictionary:
		errors.append("quest %s reward must be an object" % qid)
		return out
	out.cash = _int(r.get("cash", 0))
	if out.cash < 0:
		errors.append("quest %s reward cash must be a nonnegative integer" % qid)
		out.cash = 0
	for staff in (r.get("reputation", {}) as Dictionary):
		var v := _int(r.reputation[staff])
		if not npcs.has(staff) or v < 0 or v > 100:
			errors.append("quest %s reputation reward invalid for %s" % [qid, staff])
		else:
			out.reputation[staff] = v
	for item in (r.get("items", {}) as Dictionary):
		var n := _int(r.items[item])
		if not items.has(item) or n < 1:
			errors.append("quest %s item reward invalid for %s" % [qid, item])
		else:
			out.items[item] = n
	return out


func _validate_dialogue(did: String, d: Variant) -> void:
	if not d is Dictionary or not d.get("nodes") is Dictionary or not d.get("entries") is Array:
		errors.append("dialogue %s needs entries[] and nodes{}" % did)
		return
	var nodes: Dictionary = d.nodes
	for e in d.entries:
		if not nodes.has(str(e.get("node", ""))):
			errors.append("dialogue %s entry points at unknown node %s" % [did, e.get("node")])
		_validate_condition(did, e.get("when", {}))
	for nid in nodes:
		var node: Dictionary = nodes[nid]
		if not node.get("text") is String or not node.get("options") is Array or (node.options as Array).is_empty():
			errors.append("dialogue %s node %s needs text and at least one option" % [did, nid])
			continue
		for opt in node.options:
			for key in ["next", "fail_next"]:
				var nxt: Variant = opt.get(key)
				if nxt != null and not nodes.has(str(nxt)):
					errors.append("dialogue %s node %s option -> unknown node %s" % [did, nid, nxt])
			_validate_condition(did, opt.get("when", {}))
			var act: Variant = opt.get("action")
			if act != null:
				if not act is Dictionary or not act.get("type") in ACTION_TYPES or not quests.has(str(act.get("quest", ""))):
					errors.append("dialogue %s node %s has invalid action %s" % [did, nid, act])


func _validate_condition(did: String, w: Variant) -> void:
	if not w is Dictionary:
		errors.append("dialogue %s condition must be an object" % did)
		return
	for k in w:
		match k:
			"quest_stage":
				if not quests.has(str(w[k][0])) or _int(w[k][1]) < 0 or _int(w[k][1]) > 3:
					errors.append("dialogue %s bad quest_stage condition %s" % [did, w[k]])
			"has_item":
				if not items.has(str(w[k][0])) or _int(w[k][1]) < 1:
					errors.append("dialogue %s bad has_item condition %s" % [did, w[k]])
			_:
				errors.append("dialogue %s unknown condition %s" % [did, k])
