extends Node3D

## Visual seals for survey slivers and sidewalk aprons in the pilot.
## Not in the authoritative_collision group, so footprints stay as surveyed.

const DOC_PATH := "res://world/buildings/generated/m05/PILOT_CLOSURES.json"
const BRICK_SHADER := preload("res://world/lower_east_side/facade_surface.gdshader")
const STREET_SHADER := preload("res://world/lower_east_side/street_surface.gdshader")


func _ready() -> void:
	if not FileAccess.file_exists(DOC_PATH):
		push_warning("[M05] pilot closure document missing")
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(DOC_PATH))
	if typeof(parsed) != TYPE_DICTIONARY:
		push_error("[M05] pilot closure document is not an object")
		return
	var doc: Dictionary = parsed
	_build_walls(doc.get("walls", []))
	_build_aprons(doc.get("aprons", []))


func _build_walls(walls: Array) -> void:
	var grouped := {}
	for wall in walls:
		if typeof(wall) != TYPE_DICTIONARY:
			continue
		var brick := String(wall.get("brick", "brick_red"))
		if not grouped.has(brick):
			grouped[brick] = []
		(grouped[brick] as Array).append(wall)
	for brick in grouped:
		var tool := SurfaceTool.new()
		tool.begin(Mesh.PRIMITIVE_TRIANGLES)
		for wall in grouped[brick]:
			var bottom: Array = wall["bottom"]
			var top: Array = wall["top"]
			if bottom.size() != 4 or top.size() != 4:
				continue
			var low: Array[Vector3] = []
			var high: Array[Vector3] = []
			for index in 4:
				low.append(_vec(bottom[index]))
				high.append(_vec(top[index]))
			for index in 4:
				var nxt := (index + 1) % 4
				_add_quad(tool, [low[index], low[nxt], high[nxt], high[index]])
			_add_quad(tool, [high[0], high[1], high[2], high[3]])
		_commit(tool, "Closure_" + String(brick), _brick_material(String(brick)))


func _build_aprons(aprons: Array) -> void:
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	var count := 0
	for apron in aprons:
		if typeof(apron) != TYPE_DICTIONARY:
			continue
		for quad in apron.get("quads", []):
			var corners: Array = quad.get("corners", [])
			if corners.size() != 4:
				continue
			var points: Array[Vector3] = []
			for corner in corners:
				points.append(_vec(corner))
			_add_quad(tool, [points[0], points[1], points[2], points[3]])
			count += 1
	if count == 0:
		return
	_commit(tool, "SidewalkApron", _apron_material())


func _commit(tool: SurfaceTool, node_name: String, material: Material) -> void:
	var mesh := tool.commit()
	if mesh == null or mesh.get_surface_count() == 0:
		return
	mesh.surface_set_material(0, material)
	var view := MeshInstance3D.new()
	view.name = node_name
	view.mesh = mesh
	view.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(view)


func _add_quad(tool: SurfaceTool, corners: Array) -> void:
	_add_tri(tool, corners[0], corners[1], corners[2])
	_add_tri(tool, corners[0], corners[2], corners[3])
	# The facade and street shaders cull back faces. The second winding
	# keeps a thin closure readable from either side of the crack.
	_add_tri(tool, corners[0], corners[2], corners[1])
	_add_tri(tool, corners[0], corners[3], corners[2])


func _add_tri(tool: SurfaceTool, a: Vector3, b: Vector3, c: Vector3) -> void:
	var normal := (b - a).cross(c - a)
	if normal.length_squared() < 1e-8:
		return
	normal = normal.normalized()
	tool.set_normal(normal)
	tool.set_uv(Vector2(a.x, a.y) * 0.5)
	tool.add_vertex(a)
	tool.set_normal(normal)
	tool.set_uv(Vector2(b.x, b.y) * 0.5)
	tool.add_vertex(b)
	tool.set_normal(normal)
	tool.set_uv(Vector2(c.x, c.y) * 0.5)
	tool.add_vertex(c)


func _vec(value: Variant) -> Vector3:
	var row: Array = value
	return Vector3(float(row[0]), float(row[1]), float(row[2]))


func _brick_material(brick: String) -> ShaderMaterial:
	var material := ShaderMaterial.new()
	material.shader = BRICK_SHADER
	var path := "res://assets/textures/environment/%s.png" % brick
	if ResourceLoader.exists(path):
		material.set_shader_parameter("albedo", load(path))
	return material


func _apron_material() -> ShaderMaterial:
	var material := ShaderMaterial.new()
	material.shader = STREET_SHADER
	material.set_shader_parameter("albedo", load("res://assets/textures/environment/concrete.png"))
	material.set_shader_parameter("macro", load("res://assets/textures/environment/macro.png"))
	material.set_shader_parameter("tile_m", 3.048)
	material.set_shader_parameter("tint", Color(0.90, 0.88, 0.84))
	material.set_shader_parameter("roughness_value", 0.94)
	return material
