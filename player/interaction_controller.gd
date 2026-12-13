class_name InteractionController
extends Area3D
## Attach to the player's InteractionArea. Tracks nearby Interactables
## (physics layer 3), picks one target, and fires it only on an explicit
## `interact` press. Proximity alone never triggers anything.

signal target_changed(target: Interactable)
signal interaction_performed(target: Interactable)

## Node used for "in front of me" scoring (usually the VisualRoot).
@export var facing_reference: Node3D
## Weight of facing vs distance when choosing between several targets.
@export_range(0.0, 2.0) var facing_weight: float = 0.75

var current_target: Interactable = null
## False while modal UI owns input; F presses are then ignored here.
var input_enabled: bool = true
var _candidates: Array[Interactable] = []
var _interactor: Node


func _ready() -> void:
	collision_layer = 0
	collision_mask = 1 << (Interactable.INTERACTABLE_LAYER_BIT - 1)
	monitoring = true
	monitorable = false
	_interactor = owner if owner != null else get_parent()
	area_entered.connect(_on_area_entered)
	area_exited.connect(_on_area_exited)


func _on_area_entered(area: Area3D) -> void:
	var it := area as Interactable
	if it != null and not _candidates.has(it):
		_candidates.append(it)


func _on_area_exited(area: Area3D) -> void:
	var it := area as Interactable
	if it != null:
		_candidates.erase(it)


func _physics_process(_delta: float) -> void:
	_refresh_target()


func _unhandled_input(event: InputEvent) -> void:
	if not input_enabled:
		return
	# is_action_pressed(..., false) ignores key-repeat echoes.
	if event.is_action_pressed(&"interact", false):
		if try_interact():
			get_viewport().set_input_as_handled()


## Interacts with the current target, if any. Returns true when accepted.
func try_interact() -> bool:
	if not input_enabled:
		return false
	_refresh_target()
	if current_target == null:
		return false
	var target := current_target
	if target.interact(_interactor):
		interaction_performed.emit(target)
		return true
	return false


func _refresh_target() -> void:
	var best: Interactable = null
	var best_score := INF
	var origin := global_position
	var facing := Vector3.ZERO
	if facing_reference != null:
		facing = -facing_reference.global_basis.z
		facing.y = 0.0
		facing = facing.normalized()
	for i in range(_candidates.size() - 1, -1, -1):
		var it := _candidates[i]
		if not is_instance_valid(it):
			_candidates.remove_at(i)
			continue
		if not it.can_interact(_interactor):
			continue
		var to := it.global_position - origin
		to.y = 0.0
		var score := to.length()
		if facing != Vector3.ZERO and to.length_squared() > 1e-4:
			score -= facing.dot(to.normalized()) * facing_weight
		if score < best_score:
			best_score = score
			best = it
	if best != current_target:
		if is_instance_valid(current_target):
			current_target.set_highlighted(false)
		current_target = best
		if current_target != null:
			current_target.set_highlighted(true)
		target_changed.emit(current_target)
