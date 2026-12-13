@tool
class_name Interactable
extends Area3D
## Generic interaction target. Future doors, clothing racks and NPCs extend
## this and override `_perform_interaction()`.
##
## Contract:
## - Lives on physics layer 3 ("interactable"); detected by the player's
##   InteractionController, never triggers on proximity alone.
## - `interact()` is the only entry point and is idempotent per frame, so a
##   single key press can never emit twice.

signal interacted(interactor: Node)

const INTERACTABLE_LAYER_BIT := 3

## Shown in the prompt when this object is the current target.
@export var prompt_text: String = "Interact"
@export var enabled: bool = true
## Minimum seconds between two accepted interactions (guards against
## duplicate emission from repeated input in the same moment).
@export_range(0.0, 2.0, 0.05) var cooldown_s: float = 0.25
## Height of the floating prompt above this node's origin, in meters.
@export var prompt_height_m: float = 2.3
## Detection volume created when the node has no CollisionShape3D child
## (e.g. when generated from a world marker). Bottom sits at the origin.
@export var default_shape_size_m: Vector3 = Vector3(1.6, 2.2, 1.2)

var _prompt: Label3D
var _last_accepted_frame: int = -1000000


func _ready() -> void:
	collision_layer = 1 << (INTERACTABLE_LAYER_BIT - 1)
	collision_mask = 0
	monitoring = false
	monitorable = true
	_ensure_shape()
	_prompt = Label3D.new()
	_prompt.name = "Prompt"
	_prompt.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_prompt.no_depth_test = true
	_prompt.fixed_size = true
	_prompt.pixel_size = 0.0012
	_prompt.font_size = 28
	_prompt.outline_size = 8
	_prompt.position = Vector3(0.0, prompt_height_m, 0.0)
	_prompt.visible = false
	add_child(_prompt, false, Node.INTERNAL_MODE_BACK)


func _ensure_shape() -> void:
	for child in get_children():
		if child is CollisionShape3D:
			return
	var box := BoxShape3D.new()
	box.size = default_shape_size_m
	var shape := CollisionShape3D.new()
	shape.name = "AutoShape"
	shape.shape = box
	shape.position = Vector3(0.0, default_shape_size_m.y * 0.5, 0.0)
	add_child(shape, false, Node.INTERNAL_MODE_BACK)


func can_interact(_interactor: Node) -> bool:
	return enabled and is_inside_tree()


## Called by the interaction controller on an explicit player action.
## Returns true if the interaction was accepted.
func interact(interactor: Node) -> bool:
	if not can_interact(interactor):
		return false
	# Physics-frame based so behaviour is identical at any frame rate.
	var frame := Engine.get_physics_frames()
	var cooldown_frames := maxi(1, ceili(cooldown_s * Engine.physics_ticks_per_second))
	if frame - _last_accepted_frame < cooldown_frames:
		return false
	_last_accepted_frame = frame
	_perform_interaction(interactor)
	interacted.emit(interactor)
	return true


## Override in subclasses.
func _perform_interaction(_interactor: Node) -> void:
	pass


func get_prompt() -> String:
	return prompt_text


## Minimal visible indication that this object is the current target.
func set_highlighted(value: bool) -> void:
	if _prompt == null:
		return
	_prompt.text = "[F] %s" % get_prompt()
	_prompt.visible = value
