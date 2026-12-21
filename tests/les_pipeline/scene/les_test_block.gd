extends Node3D
## Isolated viewer for the LES building pipeline. Open the scene and press F6.
## Also works as a walkable world in the real game:
##   godot --path . -- --world=res://tests/les_pipeline/scene/les_test_block.tscn

const REPLACEMENT := "res://tests/les_pipeline/fixtures/slot_02_replacement.json"
## Inspection poses as [eye, target, field of view], in metres relative to the
## middle of the row: x along the frontage, y up, z out into the street.
const POSES := {
	"street": [Vector3(-13.0, 1.65, 13.0), Vector3(1.0, 5.5, 0.0), 65.0],
	"street_front": [Vector3(0.0, 1.65, 24.0), Vector3(0.0, 7.5, 0.0), 65.0],
	"elevated": [Vector3(-24.0, 27.0, 32.0), Vector3(0.0, 5.0, -6.0), 50.0],
	"rear": [Vector3(22.0, 24.0, -46.0), Vector3(0.0, 5.0, -10.0), 50.0],
}

@onready var loader: LesBlockLoader = $Buildings
@onready var camera: Camera3D = $InspectionCamera
@onready var label: Label = $Panel/Label

var _original := {}
var _pose := "street"


func _ready() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--manifest="):
			loader.manifest_path = a.trim_prefix("--manifest=")
			loader.overrides_path = ""
		elif a.begins_with("--overrides="):
			loader.overrides_path = a.trim_prefix("--overrides=")
	loader.load_block()
	# Under game/main.tscn the player owns the camera and the keys.
	var standalone := get_parent() == get_tree().root
	$Panel.visible = standalone
	set_process_unhandled_key_input(standalone)
	if standalone:
		set_pose(_pose)


func set_pose(pose: String) -> void:
	_pose = pose
	var row := row_transform()
	camera.fov = POSES[pose][2]
	camera.look_at_from_position(row * POSES[pose][0], row * POSES[pose][1])
	camera.make_current()
	_refresh()


## Middle of the row, facing the way the first building faces.
func row_transform() -> Transform3D:
	var middle := Vector3.ZERO
	var specs := loader.manifest.buildings()
	if specs.is_empty():
		return Transform3D.IDENTITY
	for spec: Dictionary in specs:
		middle += LesGeoFrame.placement_transform(spec["placement"]).origin / specs.size()
	return Transform3D(LesGeoFrame.placement_transform(specs[0]["placement"]).basis, middle)


func toggle_replacement() -> void:
	var id := "syn:slot_02"
	if loader.spec_of(id).is_empty():
		return
	if _original.is_empty():
		_original = loader.spec_of(id)
		loader.replace_building(LesManifest.load_file(REPLACEMENT).buildings()[0])
	else:
		loader.replace_building(_original)
		_original = {}
	_refresh()


func toggle_overrides() -> void:
	loader.set_overrides_enabled(not loader.overrides_enabled)
	_refresh()


func _unhandled_key_input(event: InputEvent) -> void:
	if not event.is_pressed() or event.is_echo():
		return
	match (event as InputEventKey).keycode:
		KEY_1: set_pose("street")
		KEY_2: set_pose("street_front")
		KEY_3: set_pose("elevated")
		KEY_4: set_pose("rear")
		KEY_R: toggle_replacement()
		KEY_H: toggle_overrides()


func _refresh() -> void:
	var lines := PackedStringArray(["LES pipeline test block", "1-4 camera (%s)   R replace slot 02   H hero overrides" % _pose, ""])
	for id: String in loader.report:
		var shops: Dictionary = loader.report[id]["storefronts"]
		lines.append("%s  %s%s" % [id, loader.report[id]["status"], "  + authored storefront " + ", ".join(shops.keys()) if not shops.is_empty() else ""])
	lines.append("%d errors, %d warnings" % [loader.diagnostics.count("error"), loader.diagnostics.count("warning")])
	label.text = "\n".join(lines)
