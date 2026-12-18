extends SceneTree
var failures: Array[String] = []
func _initialize() -> void:
	call_deferred("_run")

func inspect(n: Node, parent: Transform3D, stats: Dictionary) -> void:
	var xform := parent
	if n is Node3D:
		xform = parent * n.transform
	if n is Camera3D or n is Light3D:
		failures.append("Preview object leaked: " + str(n.name))
	if n is MeshInstance3D:
		if not n.mesh:
			failures.append("Empty mesh " + str(n.name))
		else:
			stats.meshes += 1
			stats.surfaces += n.mesh.get_surface_count()
			var bounds: AABB = xform * n.get_aabb()
			if stats.bounds == null:
				stats.bounds = bounds
			else:
				stats.bounds = stats.bounds.merge(bounds)
			for s in n.mesh.get_surface_count():
				var arr: Array = n.mesh.surface_get_arrays(s)
				var indices = arr[Mesh.ARRAY_INDEX]
				var vertices = arr[Mesh.ARRAY_VERTEX]
				if indices != null and indices.size() > 0:
					stats.triangles += indices.size() / 3
				elif vertices != null:
					stats.triangles += vertices.size() / 3
	for child in n.get_children():
		inspect(child, xform, stats)

func _run() -> void:
	var results := []
	var files := DirAccess.get_files_at("res://models")
	for file in files:
		if not file.ends_with(".glb"):
			continue
		var scene := load("res://models/" + file) as PackedScene
		if scene == null:
			failures.append("Failed to load " + file)
			continue
		var instance := scene.instantiate()
		var stats := {"meshes": 0, "triangles": 0, "surfaces": 0, "bounds": null}
		inspect(instance, Transform3D.IDENTITY, stats)
		if stats.meshes == 0 or stats.triangles == 0:
			failures.append("Empty asset " + file)
		var bb: AABB = stats.bounds
		results.append({"file": file, "meshes":stats.meshes, "triangles":stats.triangles, "surfaces":stats.surfaces, "min": [bb.position.x,bb.position.y,bb.position.z], "max": [bb.end.x,bb.end.y,bb.end.z]})
		instance.free()
	if results.size() != 7:
		failures.append("Expected 7 GLBs, got " + str(results.size()))
	var report := {"godot_version":Engine.get_version_info().string, "isolated_import":true,"results":results,"failures":failures}
	print(JSON.stringify(report))
	quit(0 if failures.is_empty() else 1)
