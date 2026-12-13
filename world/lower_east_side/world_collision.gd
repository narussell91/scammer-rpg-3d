extends Node3D

## Static collision from the surveyed building and street meshes only.
##
## Decorative facade, prop, awning and marking meshes must not reach this
## path. A previous version trimeshed every MeshInstance3D, which would have
## turned windows, fire escapes and furniture into solid walls. Authoritative
## meshes are the ones under a node in the `authoritative_collision` group.
## Layer 1, mask 0. Players use layer 2 and mask 1.


func _ready() -> void:
	_add_collision(self)


func _authoritative(node: Node) -> bool:
	var current: Node = node
	while current:
		if current.is_in_group(&"authoritative_collision"):
			return true
		current = current.get_parent()
	return false


func _add_collision(node: Node) -> void:
	var children: Array = node.get_children()
	if node is MeshInstance3D and _authoritative(node):
		var mesh_node := node as MeshInstance3D
		if mesh_node.mesh and mesh_node.get_node_or_null(^"CollisionBody") == null:
			var shape: Shape3D = mesh_node.mesh.create_trimesh_shape()
			if shape:
				var body := StaticBody3D.new()
				body.name = "CollisionBody"
				body.collision_layer = 1
				body.collision_mask = 0
				var col := CollisionShape3D.new()
				col.shape = shape
				body.add_child(col)
				mesh_node.add_child(body)
	for child in children:
		if child is StaticBody3D and String(child.name) == "CollisionBody":
			continue
		_add_collision(child)
