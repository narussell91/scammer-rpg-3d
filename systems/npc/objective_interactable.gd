@tool
class_name ObjectiveInteractable
extends Interactable
## Exterior proxy for a quest objective (e.g. a pickup window beside a
## storefront). No interior is required. It is only interactable while its
## quest is in the `accepted` stage, so it has no prompt and does nothing
## before acceptance or after completion.

signal objective_requested(quest_id: String)

@export var quest_id: String = ""
@export var business_id: String = ""
var state: GameState
var talk_enabled: bool = true


func _ready() -> void:
	default_shape_size_m = Vector3(1.2, 2.0, 1.2)
	super._ready()
	if not Engine.is_editor_hint():
		_build_marker()


func can_interact(interactor: Node) -> bool:
	return super.can_interact(interactor) and talk_enabled and state != null \
		and state.stage(quest_id) == GameContent.STAGE_ACCEPTED


func _perform_interaction(_interactor: Node) -> void:
	objective_requested.emit(quest_id)


func _build_marker() -> void:
	# Neutral counter-height post so the pickup point is visible. Not a business asset.
	var mesh := MeshInstance3D.new()
	mesh.name = "PickupPost"
	var m := BoxMesh.new()
	m.size = Vector3(0.5, 1.0, 0.35)
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.85, 0.55, 0.15)
	m.material = mat
	mesh.mesh = m
	mesh.position = Vector3(0, 0.5, 0)
	add_child(mesh, false, Node.INTERNAL_MODE_BACK)
	var tag := Label3D.new()
	tag.text = "Pickup"
	tag.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	tag.fixed_size = true
	tag.pixel_size = 0.0009
	tag.font_size = 24
	tag.outline_size = 8
	tag.position = Vector3(0, 1.35, 0)
	add_child(tag, false, Node.INTERNAL_MODE_BACK)
	prompt_height_m = 1.9
	if _prompt:
		_prompt.position.y = prompt_height_m
