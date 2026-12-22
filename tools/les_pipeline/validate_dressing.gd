extends SceneTree
## Isolated GLTF import audit, not a building manifest or gameplay test.
func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 1:
		printerr("Usage: -- <absolute placement.json>")
		quit(1)
		return
	var path := args[0]
	var payload = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not payload is Dictionary or payload.get("production_approved", true):
		quit(1)
		return
	var glb := path.get_base_dir().path_join(str(payload["model"]))
	if FileAccess.get_sha256(glb) != payload["sha256"]:
		quit(1)
		return
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	if doc.append_from_file(glb, state) != OK:
		quit(1)
		return
	var root := doc.generate_scene(state)
	var meshes := root.find_children("*", "MeshInstance3D", true, false)
	if root is MeshInstance3D:
		meshes.append(root)
	var triangles := 0
	var surfaces := 0
	var valid := meshes.size() == 1
	for obj in meshes:
		for i in range(obj.mesh.get_surface_count()):
			surfaces += 1
			var arrays: Array = obj.mesh.surface_get_arrays(i)
			triangles += int(arrays[Mesh.ARRAY_INDEX].size() / 3.0)
			var mat := obj.mesh.surface_get_material(i) as BaseMaterial3D
			if mat == null or mat.shading_mode != BaseMaterial3D.SHADING_MODE_UNSHADED or not mat.vertex_color_use_as_albedo or mat.albedo_texture == null or mat.albedo_texture.get_size() != Vector2(256,256) or mat.texture_filter not in [BaseMaterial3D.TEXTURE_FILTER_NEAREST, BaseMaterial3D.TEXTURE_FILTER_NEAREST_WITH_MIPMAPS]:
				valid = false
	valid = valid and surfaces == 1 and triangles == int(payload["audit"]["triangles"])
	print("Dressing import: ", meshes.size(), " meshes, ", surfaces, " surfaces, ", triangles, " triangles, style valid=", valid)
	root.free()
	quit(0 if valid else 1)
