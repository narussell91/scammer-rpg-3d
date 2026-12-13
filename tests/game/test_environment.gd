@tool
extends Node3D
## Neutral engineering fixture for gameplay tests. NOT the Lower East Side
## and not final art. Geometry is generated from BOXES at load time so the
## layout is data, and the whole scene can be removed without touching any
## player code. Units: meters, +X east, -Z north, Y up.
##
## Layout (spawn at 0,0,6 facing north):
##   West block face x=-6 and East block face x=4 oppose across the street.
##   East block south-west corner at (4, 0) is the external corner.
##   Sidewalk along the west block: 0.15 m curb at x=-3.
##   Wall across z=-14 with a 1.0 m gap at x in [-0.5, 0.5] = narrow passage.
##   Column at (6, 6) = camera obstruction.

const FIXTURE_LAYER := 1

## name, min corner, max corner, colour
const BOXES := [
	["Ground", Vector3(-30, -1, -30), Vector3(30, 0, 30), Color(0.42, 0.43, 0.45)],
	["WestBlock", Vector3(-10, 0, -24), Vector3(-6, 6, 12), Color(0.62, 0.6, 0.58)],
	["Sidewalk", Vector3(-6, 0, -12), Vector3(-3, 0.15, 12), Color(0.68, 0.68, 0.66)],
	["EastBlock", Vector3(4, 0, -8), Vector3(12, 8, 0), Color(0.56, 0.58, 0.62)],
	["PassageWallW", Vector3(-6, 0, -14.5), Vector3(-0.5, 3, -13.5), Color(0.5, 0.5, 0.52)],
	["PassageWallE", Vector3(0.5, 0, -14.5), Vector3(12, 3, -13.5), Color(0.5, 0.5, 0.52)],
	["CameraColumn", Vector3(5.4, 0, 5.4), Vector3(6.6, 4, 6.6), Color(0.48, 0.46, 0.44)],
	["DoorLukes", Vector3(3.96, 0, -4.6), Vector3(4.02, 2.2, -3.4), Color(0.2, 0.22, 0.25)],
	["DoorTestShop", Vector3(-6.02, 0.15, 3.4), Vector3(-5.96, 2.35, 4.6), Color(0.2, 0.22, 0.25)],
]

const GENERATED_GROUP := &"fixture_generated"


func _ready() -> void:
	_build()


func _build() -> void:
	for child in get_children(true):
		if child.is_in_group(GENERATED_GROUP):
			child.free()
	var ground_tex := _checker_texture()
	for entry in BOXES:
		var min_c: Vector3 = entry[1]
		var max_c: Vector3 = entry[2]
		var size := max_c - min_c
		var body := StaticBody3D.new()
		body.name = entry[0]
		body.collision_layer = 1 << (FIXTURE_LAYER - 1)
		body.collision_mask = 0
		body.position = (min_c + max_c) * 0.5
		body.add_to_group(GENERATED_GROUP)
		var shape := CollisionShape3D.new()
		var box := BoxShape3D.new()
		box.size = size
		shape.shape = box
		body.add_child(shape)
		var mesh := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = size
		var mat := StandardMaterial3D.new()
		mat.albedo_color = entry[3]
		mat.roughness = 0.9
		mat.uv1_triplanar = true
		mat.albedo_texture = ground_tex
		mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS
		mat.uv1_scale = Vector3(0.5, 0.5, 0.5)
		bm.material = mat
		mesh.mesh = bm
		body.add_child(mesh)
		add_child(body, false, Node.INTERNAL_MODE_FRONT)


## 2-tone 1 m grid so motion and scale are readable in screenshots.
func _checker_texture() -> ImageTexture:
	var img := Image.create(16, 16, false, Image.FORMAT_RGB8)
	for y in 16:
		for x in 16:
			var v := 1.0 if ((x / 8) + (y / 8)) % 2 == 0 else 0.86
			img.set_pixel(x, y, Color(v, v, v))
	return ImageTexture.create_from_image(img)
