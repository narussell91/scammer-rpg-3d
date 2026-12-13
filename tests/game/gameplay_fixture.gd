@tool
extends Node3D
## Standalone M03 gameplay fixture. NOT the Lower East Side and not final
## art. It reproduces only the world *interface* the gameplay layer depends
## on: Node3D root, `PlayerSpawn` Marker3D, `Entrances/<business_id>` plain
## Marker3Ds with `business_id` metadata, and world collision on layer 1.
## Units: meters, +X east, -Z north, Y up.
##
## Layout: a north-south street x∈[-5,5]; 0.15 m sidewalks x∈[-8,-5] and
## [5,8]; building blocks beyond. `lukes`, `bar_valentina`, `dudleys` on the
## west facade (x=-8); `sunday_to_sunday`, `kallmeyer` on the east facade
## (x=8). Marker +Z deliberately points INTO the building for the east-side
## markers so the spawn adapter's side detection is exercised. A bollard
## blocks the first NPC slot beside `lukes` to exercise slot rejection.

const LAYER := 1
const BOXES := [
	["Ground", Vector3(-40, -1, -40), Vector3(40, 0, 40), Color(0.36, 0.37, 0.4)],
	["WestBlock", Vector3(-16, 0, -30), Vector3(-8, 7, 30), Color(0.62, 0.58, 0.54)],
	["WestSidewalk", Vector3(-8, 0, -30), Vector3(-5, 0.15, 30), Color(0.66, 0.66, 0.64)],
	["EastBlock", Vector3(8, 0, -30), Vector3(16, 9, 30), Color(0.55, 0.57, 0.62)],
	["EastSidewalk", Vector3(5, 0, -30), Vector3(8, 0.15, 30), Color(0.66, 0.66, 0.64)],
	["Bollard", Vector3(-6.9, 0.15, -2.7), Vector3(-6.5, 1.2, -2.3), Color(0.25, 0.25, 0.27)],
]
const SIGNS := [
	["lukes", "LUKE'S (fixture)"],
	["bar_valentina", "BAR VALENTINA (fixture)"],
	["dudleys", "DUDLEY'S (fixture)"],
	["sunday_to_sunday", "SUNDAY TO SUNDAY (fixture)"],
	["kallmeyer", "KALLMEYER (fixture)"],
]
const GENERATED := &"fixture_generated"


func _ready() -> void:
	for child in get_children(true):
		if child.is_in_group(GENERATED):
			child.free()
	for e in BOXES:
		var a: Vector3 = e[1]
		var b: Vector3 = e[2]
		var body := StaticBody3D.new()
		body.name = e[0]
		body.collision_layer = 1 << (LAYER - 1)
		body.collision_mask = 0
		body.position = (a + b) * 0.5
		body.add_to_group(GENERATED)
		var cs := CollisionShape3D.new()
		var box := BoxShape3D.new()
		box.size = b - a
		cs.shape = box
		body.add_child(cs)
		var mi := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = b - a
		var mat := StandardMaterial3D.new()
		mat.albedo_color = e[3]
		mat.roughness = 0.9
		bm.material = mat
		mi.mesh = bm
		body.add_child(mi)
		add_child(body, false, Node.INTERNAL_MODE_FRONT)
	var markers := get_node_or_null(^"Entrances")
	for s in SIGNS:
		var m := markers.get_node_or_null(NodePath(s[0])) as Node3D if markers else null
		if m == null:
			continue
		var label := Label3D.new()
		label.text = s[1]
		label.font_size = 72
		label.outline_size = 12
		label.add_to_group(GENERATED)
		# Put the sign on the facade, facing the street, above the door.
		var street_dir := Vector3(-signf(m.position.x), 0, 0)
		label.position = m.position + Vector3(0, 3.0, 0) + street_dir * 0.05
		label.rotation.y = atan2(street_dir.x, street_dir.z)
		add_child(label, false, Node.INTERNAL_MODE_FRONT)
