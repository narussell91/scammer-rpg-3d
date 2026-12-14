extends Node3D

## Retexture the surveyed road and sidewalk meshes. Geometry is unchanged.


func _ready() -> void:
	var shader := load("res://world/lower_east_side/street_surface.gdshader") as Shader
	var asphalt := load("res://assets/textures/environment/asphalt.png")
	var concrete := load("res://assets/textures/environment/concrete.png")
	var curb := load("res://assets/textures/environment/curb.png")
	var macro := load("res://assets/textures/environment/macro.png")
	_dress(self, shader, asphalt, concrete, curb, macro)


func _dress(node: Node, shader: Shader, asphalt: Texture2D, concrete: Texture2D, curb: Texture2D, macro: Texture2D) -> void:
	if node is MeshInstance3D:
		var mesh_node := node as MeshInstance3D
		if mesh_node.mesh:
			for index in mesh_node.mesh.get_surface_count():
				var source := mesh_node.mesh.surface_get_material(index)
				var label := ""
				if source:
					label = source.resource_name.to_lower()
				var material := ShaderMaterial.new()
				material.shader = shader
				material.set_shader_parameter("macro", macro)
				if "road" in label:
					material.set_shader_parameter("albedo", asphalt)
					material.set_shader_parameter("tile_m", 8.0)
					material.set_shader_parameter("tint", Color(1.0, 1.0, 1.0))
					material.set_shader_parameter("roughness_value", 0.96)
				elif "curb" in label:
					material.set_shader_parameter("albedo", curb)
					material.set_shader_parameter("tile_m", 2.0)
					material.set_shader_parameter("macro_m", 12.0)
					material.set_shader_parameter("tint", Color(0.94, 0.92, 0.88))
					material.set_shader_parameter("roughness_value", 0.9)
				elif "courtyard" in label:
					material.set_shader_parameter("albedo", concrete)
					material.set_shader_parameter("tile_m", 3.048)
					material.set_shader_parameter("tint", Color(0.78, 0.76, 0.72))
				else:
					material.set_shader_parameter("albedo", concrete)
					material.set_shader_parameter("tile_m", 3.048)
					material.set_shader_parameter("tint", Color(0.90, 0.88, 0.84))
				mesh_node.set_surface_override_material(index, material)
	for child in node.get_children():
		if child is StaticBody3D and String(child.name) == "CollisionBody":
			continue
		_dress(child, shader, asphalt, concrete, curb, macro)
