class_name GameState
extends RefCounted
## All mutable progression: quest stages, inventory, cash, per-staff
## reputation and employment. Deterministic (no time, no randomness) and
## independent of scenes, so it is fully testable headless.
##
## Quest stages: 0 not_started, 1 accepted, 2 objective_complete, 3 turned_in.
## Legal transitions only:
##   accept_quest        0 -> 1
##   complete_objective  1 -> 2   (grants the objective item)
##   turn_in_quest       2 -> 3   (consumes the objective item, grants reward once)
##   abandon_quest       1|2 -> 0 (removes the objective item; favor can be retried)
## Each successful transition emits `quest_stage_changed` exactly once. A
## rejected transition changes nothing, emits nothing and sets `last_error`.

signal quest_stage_changed(quest_id: String, old_stage: int, new_stage: int)
signal reward_granted(quest_id: String, reward: Dictionary)
signal cash_changed(cash: int)
signal reputation_changed(staff_id: String, value: int)
signal employment_changed(old_state: String, new_state: String)
## Emitted after a whole snapshot (save) is applied.
signal state_replaced

const STARTING_CASH := 20
const REPUTATION_MIN := 0
const REPUTATION_MAX := 100
const CASH_MAX := 1_000_000

var content: GameContent
var inventory: Inventory
var cash: int = STARTING_CASH
var reputation: Dictionary = {}     ## staff_id -> int 0..100
var quest_stages: Dictionary = {}   ## quest_id -> int 0..3
var employment: String = "unemployed"
var trial_tasks_done: PackedStringArray = []
var last_error: String = ""


func _init(game_content: GameContent) -> void:
	content = game_content
	inventory = Inventory.new(content.items)
	for staff in content.npc_order:
		reputation[staff] = 0
	for q in content.quest_order:
		quest_stages[q] = GameContent.STAGE_NOT_STARTED


# ---------------------------------------------------------------- quests

func stage(quest_id: String) -> int:
	return quest_stages.get(quest_id, -1)


func accept_quest(quest_id: String) -> bool:
	if not _check_quest(quest_id, GameContent.STAGE_NOT_STARTED, "accept"):
		return false
	_set_stage(quest_id, GameContent.STAGE_ACCEPTED)
	return true


func complete_objective(quest_id: String) -> bool:
	if not _check_quest(quest_id, GameContent.STAGE_ACCEPTED, "complete objective"):
		return false
	var obj: Dictionary = content.quests[quest_id].objective
	if not inventory.apply({obj.item: int(obj.count)}):
		return _fail("cannot grant objective item: " + inventory.last_error)
	_set_stage(quest_id, GameContent.STAGE_OBJECTIVE_COMPLETE)
	return true


func turn_in_quest(quest_id: String) -> bool:
	if not _check_quest(quest_id, GameContent.STAGE_OBJECTIVE_COMPLETE, "turn in"):
		return false
	var def: Dictionary = content.quests[quest_id]
	var reward: Dictionary = def.reward
	# Build one inventory transaction: consume objective items + grant reward items.
	var tx := {}
	tx[def.objective.item] = -int(def.objective.count)
	for item in reward.items:
		tx[item] = int(tx.get(item, 0)) + int(reward.items[item])
	for k in tx.keys():
		if tx[k] == 0:
			tx.erase(k)
	if not tx.is_empty() and not inventory.can_apply(tx):
		return _fail("turn-in rejected: " + inventory.last_error)
	if cash + int(reward.cash) > CASH_MAX:
		return _fail("turn-in rejected: cash would exceed %d" % CASH_MAX)
	# Commit. The stage moves to the terminal state first, so even a
	# re-entrant call from a signal handler cannot grant the reward twice.
	_set_stage_silent(quest_id, GameContent.STAGE_TURNED_IN)
	if not tx.is_empty():
		inventory.apply(tx)
	if int(reward.cash) != 0:
		_set_cash(cash + int(reward.cash))
	for staff in reward.reputation:
		add_reputation(staff, int(reward.reputation[staff]))
	quest_stage_changed.emit(quest_id, GameContent.STAGE_OBJECTIVE_COMPLETE, GameContent.STAGE_TURNED_IN)
	reward_granted.emit(quest_id, reward.duplicate(true))
	try_unlock_trial()
	return true


func abandon_quest(quest_id: String) -> bool:
	var s := stage(quest_id)
	if not content.quests.has(quest_id):
		return _fail("unknown quest '%s'" % quest_id)
	if s != GameContent.STAGE_ACCEPTED and s != GameContent.STAGE_OBJECTIVE_COMPLETE:
		return _fail("cannot abandon '%s' from stage %s" % [quest_id, _stage_name(s)])
	var obj: Dictionary = content.quests[quest_id].objective
	var held := mini(inventory.count(obj.item), int(obj.count))
	if s == GameContent.STAGE_OBJECTIVE_COMPLETE and held > 0:
		inventory.apply({obj.item: -held})
	_set_stage(quest_id, GameContent.STAGE_NOT_STARTED)
	return true


## Text for the active objective of `quest_id`, or "" when none.
func objective_text(quest_id: String) -> String:
	var s := stage(quest_id)
	if s < GameContent.STAGE_ACCEPTED or s > GameContent.STAGE_OBJECTIVE_COMPLETE:
		return ""
	return str((content.quests[quest_id].get("objective_text", {}) as Dictionary).get(str(s), ""))


## First quest in authored order that is accepted or objective_complete.
func active_quest_id() -> String:
	for q in content.quest_order:
		var s := stage(q)
		if s == GameContent.STAGE_ACCEPTED or s == GameContent.STAGE_OBJECTIVE_COMPLETE:
			return q
	return ""


func _check_quest(quest_id: String, required: int, verb: String) -> bool:
	if not content.quests.has(quest_id):
		return _fail("unknown quest '%s'" % quest_id)
	if not content.is_quest_active(quest_id):
		return _fail("quest '%s' is an inactive draft" % quest_id)
	var s := stage(quest_id)
	if s != required:
		return _fail("cannot %s '%s': stage is %s, needs %s" % [verb, quest_id, _stage_name(s), _stage_name(required)])
	last_error = ""
	return true


func _set_stage(quest_id: String, new_stage: int) -> void:
	var old: int = quest_stages[quest_id]
	quest_stages[quest_id] = new_stage
	last_error = ""
	quest_stage_changed.emit(quest_id, old, new_stage)


func _set_stage_silent(quest_id: String, new_stage: int) -> void:
	quest_stages[quest_id] = new_stage
	last_error = ""


static func _stage_name(s: int) -> String:
	return GameContent.STAGE_NAMES[s] if s >= 0 and s < 4 else "invalid(%d)" % s


func _fail(msg: String) -> bool:
	last_error = msg
	return false


# ---------------------------------------------------------------- cash

## Integer in-game cash only. No real financial transactions exist anywhere.
func add_cash(delta: int) -> bool:
	if cash + delta < 0:
		return _fail("insufficient cash: have %d, need %d" % [cash, -delta])
	if cash + delta > CASH_MAX:
		return _fail("cash cap %d" % CASH_MAX)
	_set_cash(cash + delta)
	return true


func _set_cash(v: int) -> void:
	if v == cash:
		return
	cash = v
	cash_changed.emit(cash)


# ---------------------------------------------------------------- reputation

## Adds (or subtracts) reputation, clamped to 0..100. Returns false for unknown staff.
func add_reputation(staff_id: String, delta: int) -> bool:
	if not reputation.has(staff_id):
		return _fail("unknown staff '%s'" % staff_id)
	var v := clampi(int(reputation[staff_id]) + delta, REPUTATION_MIN, REPUTATION_MAX)
	if v != reputation[staff_id]:
		reputation[staff_id] = v
		reputation_changed.emit(staff_id, v)
	return true


func get_reputation(staff_id: String) -> int:
	return reputation.get(staff_id, 0)


# ---------------------------------------------------------------- employment

## Trial unlock requires EVERY staff member at or above the threshold.
## Completing a single favor is never enough with the current content.
func meets_trial_requirement() -> bool:
	for staff in reputation:
		if int(reputation[staff]) < content.trial_threshold:
			return false
	return not reputation.is_empty()


func try_unlock_trial() -> bool:
	if employment != "unemployed":
		return _fail("trial already unlocked (state %s)" % employment)
	if not meets_trial_requirement():
		return _fail("trial needs %d reputation with every staff member" % content.trial_threshold)
	_set_employment("trial_unlocked")
	return true


## Records a playable trial-shift task. Only valid while the trial is unlocked.
func record_trial_task(task_id: String) -> bool:
	if employment != "trial_unlocked":
		return _fail("trial tasks need state trial_unlocked (state %s)" % employment)
	if not task_id in content.trial_tasks:
		return _fail("unknown trial task '%s'" % task_id)
	if task_id in trial_tasks_done:
		return _fail("trial task '%s' already recorded" % task_id)
	trial_tasks_done.append(task_id)
	last_error = ""
	return true


func complete_trial() -> bool:
	if employment != "trial_unlocked":
		return _fail("cannot complete trial from %s" % employment)
	if trial_tasks_done.is_empty():
		return _fail("trial needs at least one completed trial task")
	_set_employment("trial_complete")
	return true


func hire() -> bool:
	if employment != "trial_complete":
		return _fail("cannot hire from %s" % employment)
	_set_employment("hired")
	return true


func _set_employment(s: String) -> void:
	var old := employment
	employment = s
	last_error = ""
	employment_changed.emit(old, s)


# ---------------------------------------------------------------- snapshots

func to_snapshot() -> Dictionary:
	return {
		"cash": cash,
		"inventory": inventory.to_dict(),
		"reputation": reputation.duplicate(),
		"quests": quest_stages.duplicate(),
		"employment": employment,
		"trial_tasks_done": Array(trial_tasks_done),
	}


## Validates a snapshot completely, then replaces this state. On any error
## the state is untouched and the error text is returned. Returns "" on success.
func apply_snapshot(snap: Variant) -> String:
	if not snap is Dictionary:
		return "state must be an object"
	var s := snap as Dictionary
	for key in s:
		if not key in ["cash", "inventory", "reputation", "quests", "employment", "trial_tasks_done"]:
			return "unknown state field '%s'" % key
	for key in ["cash", "inventory", "reputation", "quests", "employment"]:
		if not s.has(key):
			return "missing state field '%s'" % key

	var new_cash := GameContent._int(s.cash)
	if not _is_integral(s.cash) or new_cash < 0 or new_cash > CASH_MAX:
		return "cash must be an integer 0..%d" % CASH_MAX

	if not s.inventory is Dictionary:
		return "inventory must be an object"
	var new_inv := {}
	for id in s.inventory:
		if not inventory.is_known(id):
			return "unknown item '%s'" % id
		var n := GameContent._int(s.inventory[id])
		if not _is_integral(s.inventory[id]) or n < 0 or n > inventory.max_stack(id):
			return "item '%s' quantity must be an integer 0..%d" % [id, inventory.max_stack(id)]
		new_inv[id] = n

	if not s.reputation is Dictionary:
		return "reputation must be an object"
	var new_rep := {}
	for staff in s.reputation:
		if not reputation.has(staff):
			return "unknown staff '%s'" % staff
		var r := GameContent._int(s.reputation[staff])
		if not _is_integral(s.reputation[staff]) or r < REPUTATION_MIN or r > REPUTATION_MAX:
			return "reputation for '%s' must be an integer 0..100" % staff
		new_rep[staff] = r
	for staff in reputation:
		if not new_rep.has(staff):
			return "missing reputation for '%s'" % staff

	if not s.quests is Dictionary:
		return "quests must be an object"
	var new_q := {}
	for q in content.quest_order:
		new_q[q] = 0  # quests added to content after the save default to not_started
	for q in s.quests:
		if not content.quests.has(q):
			return "unknown quest '%s'" % q
		var st := GameContent._int(s.quests[q])
		if not _is_integral(s.quests[q]) or st < 0 or st > 3:
			return "quest '%s' stage must be an integer 0..3" % q
		if st != 0 and not content.is_quest_active(q):
			return "inactive draft quest '%s' cannot have progress" % q
		new_q[q] = st
	# A quest holding its objective must actually hold the item, otherwise
	# the save would describe an impossible state.
	for q in new_q:
		if new_q[q] == GameContent.STAGE_OBJECTIVE_COMPLETE:
			var obj: Dictionary = content.quests[q].objective
			if int(new_inv.get(obj.item, 0)) < int(obj.count):
				return "quest '%s' is objective_complete but '%s' is missing" % [q, obj.item]

	if not s.employment is String or not s.employment in GameContent.EMPLOYMENT_STATES:
		return "employment must be one of %s" % [GameContent.EMPLOYMENT_STATES]
	var new_tasks: PackedStringArray = []
	var raw_tasks: Variant = s.get("trial_tasks_done", [])
	if not raw_tasks is Array:
		return "trial_tasks_done must be an array"
	for t in raw_tasks:
		if not t is String or not t in content.trial_tasks or t in new_tasks:
			return "invalid trial task '%s'" % [t]
		new_tasks.append(t)
	var emp_idx: int = GameContent.EMPLOYMENT_STATES.find(s.employment)
	if emp_idx >= 1:
		for staff in new_rep:
			if new_rep[staff] < content.trial_threshold:
				return "employment '%s' requires reputation >= %d with every staff member" % [s.employment, content.trial_threshold]
	if emp_idx == 0 and not new_tasks.is_empty():
		return "trial tasks recorded while unemployed"
	if emp_idx >= 2 and new_tasks.is_empty():
		return "employment '%s' requires a completed trial task" % s.employment

	# Commit.
	cash = new_cash
	inventory._replace(new_inv)
	reputation = new_rep
	quest_stages = new_q
	employment = s.employment
	trial_tasks_done = new_tasks
	last_error = ""
	state_replaced.emit()
	return ""


static func _is_integral(v: Variant) -> bool:
	return v is int or (v is float and is_finite(v) and v == floorf(v) and absf(v) < 1e9)
