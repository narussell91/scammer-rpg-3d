class_name LesAssetSource
extends RefCounted
## Opens a GLB or scene and says exactly why when it cannot.
## res:// files use Godot's importer. Anything else (user://, absolute paths)
## is read with GLTFDocument, so a delivery can be checked before it is added.


static func open(path: String, building_id: String, diag: LesDiagnostics) -> Node3D:
	var imported := path.begins_with("res://") and ResourceLoader.exists(path)
	var on_disk := FileAccess.file_exists(path)
	if not imported and not on_disk:
		diag.error("LES-ASSET-MISSING", building_id, path, "asset file does not exist", "deliver the file or correct the path in the manifest")
		return null
	if on_disk and path.get_extension() == "glb":
		var fault := glb_fault(path)
		if fault != "":
			diag.error("LES-ASSET-CORRUPT", building_id, path, fault, "re-export the GLB")
			return null
	if path.begins_with("res://") and not imported:
		diag.error("LES-ASSET-NOT-IMPORTED", building_id, path, "file exists but Godot has not imported it", "run: godot --headless --path . --import")
		return null
	var node: Node = _import_scene(path) if imported else _read_gltf(path)
	if node is Node3D:
		return node
	if node != null:
		node.free()
	diag.error("LES-ASSET-UNREADABLE", building_id, path, "Godot could not build a 3D scene from it", "check the import log; the root must be a Node3D")
	return null


static func _import_scene(path: String) -> Node:
	var packed := load(path) as PackedScene
	return packed.instantiate() if packed != null else null


static func _read_gltf(path: String) -> Node:
	var doc := GLTFDocument.new()
	var state := GLTFState.new()
	if doc.append_from_file(path, state) != OK:
		return null
	return doc.generate_scene(state)


## Container check done before Godot sees the file. Empty string when sound.
static func glb_fault(path: String) -> String:
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		return "file cannot be opened"
	var size := f.get_length()
	if size < 20:
		return "only %d bytes, too short to be a GLB" % size
	if f.get_32() != 0x46546C67:
		return "missing the glTF magic number; this is not a binary GLB"
	var version := f.get_32()
	if version != 2:
		return "glTF version %d, expected 2" % version
	var declared := f.get_32()
	if declared != size:
		return "header declares %d bytes, file has %d; it is truncated or damaged" % [declared, size]
	var json_length := f.get_32()
	if f.get_32() != 0x4E4F534A or json_length > size - 20:
		return "first chunk is not JSON"
	var json := JSON.new()
	if json.parse(f.get_buffer(json_length).get_string_from_utf8()) != OK or not json.data is Dictionary:
		return "JSON chunk does not parse"
	if (json.data as Dictionary).get("meshes", []).is_empty():
		return "contains no meshes"
	return ""
