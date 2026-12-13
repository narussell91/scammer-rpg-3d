extends Node3D

## Static collision from the generated meshes.
## Faces come from the GLB, which is the same geometry the exporter checked
## against blender_to_godot. Layer 1, mask 0. These bodies do not collide
## with each other. A player uses layer 2 and mask 1.


func _ready() -> void:
	_add_collision(self)


func _add_collision(node: Node) -> void:
	var children: Array = node.get_children()
	if node is MeshInstance3D:
		var mesh_node := node as MeshInstance3D
		if mesh_node.mesh and mesh_node.get_node_or_null("CollisionBody") == null:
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
		_add_collision(child)
