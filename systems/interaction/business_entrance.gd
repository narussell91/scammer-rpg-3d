@tool
class_name BusinessEntrance
extends Interactable
## A storefront entrance identified by a stable business ID (see
## docs/ENGINEERING_CONTRACT.json world.locations[].id, e.g. "lukes").
## Interacting requests entry; it never enters on proximity and does not
## load an interior (interiors are deferred past M01).

signal entry_requested(business_id: String)

@export var business_id: String = ""
## Human-readable name for the prompt; falls back to business_id.
@export var display_name: String = ""


func _ready() -> void:
	super._ready()
	if business_id.is_empty() and not Engine.is_editor_hint():
		push_warning("[BusinessEntrance] '%s' has no business_id; it will not accept interactions." % get_path())


func can_interact(interactor: Node) -> bool:
	return super.can_interact(interactor) and not business_id.is_empty()


func get_prompt() -> String:
	return "Enter %s" % (display_name if not display_name.is_empty() else business_id)


func _perform_interaction(_interactor: Node) -> void:
	entry_requested.emit(business_id)
