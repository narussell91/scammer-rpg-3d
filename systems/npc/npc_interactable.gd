@tool
class_name NpcInteractable
extends Interactable
## A staff NPC the player talks to with the existing explicit `interact`
## action (F). Reuses the Interactable contract (layer 3, cooldown, echo-safe,
## floating prompt). It does not run dialogue itself. It emits
## `talk_requested(npc_id)` and the GameplayDirector owns the conversation.
##
## Visual: a deliberately generic grey mannequin built from primitives, with
## no likeness, clothing or features. It is not solid (no collision body), so
## it can never trap the player on a narrow real-world sidewalk.

signal talk_requested(npc_id: String)

@export var npc_id: String = ""
@export var display_name: String = ""
@export var role_label: String = ""
## Set false while a conversation is open so no second talk can start.
var talk_enabled: bool = true


func _ready() -> void:
	default_shape_size_m = Vector3(1.0, 2.0, 1.0)
	super._ready()
	if not Engine.is_editor_hint():
		_build_placeholder()


func can_interact(interactor: Node) -> bool:
	return super.can_interact(interactor) and talk_enabled and not npc_id.is_empty()


func get_prompt() -> String:
	return "Talk to %s" % (display_name if not display_name.is_empty() else npc_id)


func _perform_interaction(_interactor: Node) -> void:
	talk_requested.emit(npc_id)


## Faces the mannequin's front (-Z) along `direction` (flattened).
func face(direction: Vector3) -> void:
	direction.y = 0.0
	if direction.length_squared() > 1e-6:
		rotation.y = atan2(-direction.x, -direction.z)


func _build_placeholder() -> void:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.7, 0.7, 0.68)
	mat.roughness = 0.85
	var body := MeshInstance3D.new()
	body.name = "PlaceholderBody"
	var cap := CapsuleMesh.new()
	cap.radius = 0.26
	cap.height = 1.7
	cap.material = mat
	body.mesh = cap
	body.position = Vector3(0, 0.85, 0)
	add_child(body, false, Node.INTERNAL_MODE_BACK)
	# Small front marker so facing is readable. Not a face.
	var front := MeshInstance3D.new()
	front.name = "FrontMarker"
	var fm := BoxMesh.new()
	fm.size = Vector3(0.16, 0.05, 0.04)
	var fmat := StandardMaterial3D.new()
	fmat.albedo_color = Color(0.3, 0.32, 0.36)
	fm.material = fmat
	front.mesh = fm
	front.position = Vector3(0, 1.45, -0.26)
	add_child(front, false, Node.INTERNAL_MODE_BACK)
	var tag := Label3D.new()
	tag.name = "NameTag"
	tag.text = "%s\n%s" % [display_name, role_label] if not role_label.is_empty() else display_name
	tag.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	tag.fixed_size = true
	tag.pixel_size = 0.0009
	tag.font_size = 26
	tag.outline_size = 8
	tag.position = Vector3(0, 1.95, 0)
	add_child(tag, false, Node.INTERNAL_MODE_BACK)
	prompt_height_m = 2.35
	if _prompt:
		_prompt.position.y = prompt_height_m
