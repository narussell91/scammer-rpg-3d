extends SceneTree

## Headless check that storefronts, dressing and NPC markers agree with
## the surveyed entrances. Not a screenshot.


func _initialize() -> void:
	var world := (load("res://world/lower_east_side/broome_orchard.tscn") as PackedScene).instantiate()
	root.add_child(world)
	for _i in 8:
		await physics_frame
	var failed := 0
	failed += _storefronts(world)
	failed += _dressing(world)
	failed += _npcs(world)
	quit(1 if failed > 0 else 0)


func _storefronts(world: Node) -> int:
	var manifest: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://assets/models/businesses/MANIFEST.json"))
	var facades := world.get_node("Architecture/Facades")
	var bad := 0
	for row in manifest.get("assets", []):
		var id := String(row["business_id"])
		var asset := facades.find_child("BusinessAsset_" + id, true, false) as Node3D
		var generic := facades.find_child("storefront_" + id, true, false) as Node3D
		var marker := world.get_node_or_null("Entrances/" + id) as Node3D
		if asset == null or generic == null or generic.visible or marker == null:
			print("STOREFRONT_FAIL ", id, " asset ", asset != null, " generic_visible ", generic.visible if generic else "missing")
			bad += 1
			continue
		var local: Vector3 = asset.global_transform.affine_inverse() * marker.global_position
		var door_x := float(row.get("door_center_x_m", 0.0))
		var lateral := absf(local.x - door_x)
		var yaw_asset := asset.global_transform.basis.get_euler().y
		print("STOREFRONT ", id, " lateral_m ", snappedf(lateral, 0.001), " local ", local.snappedf(0.01), " yaw ", snappedf(yaw_asset, 0.001), " anchor_y ", snappedf(asset.global_position.y, 0.001))
		if lateral > 0.25:
			bad += 1
	return bad


func _dressing(world: Node) -> int:
	var dressing := world.get_node_or_null("Dressing")
	if dressing == null:
		print("DRESSING_MISSING")
		return 1
	var multis := 0
	var vehicles := 0
	var poles := 0
	var leaked := 0
	var pending: Array[Node] = [dressing]
	while not pending.is_empty():
		var item: Node = pending.pop_back()
		if item is MultiMeshInstance3D:
			multis += 1
		if item is StaticBody3D:
			var body := item as StaticBody3D
			if body.is_in_group(&"m02_collision_proxy"):
				leaked += 1
			if body.is_in_group(&"m03_vehicle_proxy"):
				vehicles += 1
			if body.is_in_group(&"m03_collision_proxy"):
				poles += 1
			if body.collision_layer != 1 or body.collision_mask != 0:
				leaked += 1
			var path_s := str(body.get_path())
			if path_s.contains("Architecture") or path_s.contains("Facades"):
				leaked += 1
		pending.append_array(item.get_children())
	var decals := dressing.get_node_or_null("Decals")
	var decal_count := decals.get_child_count() if decals else 0
	print("DRESSING multis ", multis, " vehicles ", vehicles, " poles ", poles, " decals ", decal_count, " leaked ", leaked)
	return 1 if leaked > 0 or vehicles < 2 or decal_count < 1 else 0


func _npcs(world: Node) -> int:
	var folder := world.get_node_or_null("NpcSpawns")
	if folder == null:
		print("NPC_FOLDER_MISSING")
		return 1
	var space: PhysicsDirectSpaceState3D = world.get_world_3d().direct_space_state
	var lukes := world.get_node("Entrances/lukes") as Node3D
	var sunday := world.get_node("Entrances/sunday_to_sunday") as Node3D
	var spawn := world.get_node("PlayerSpawn") as Node3D
	var shape := SphereShape3D.new()
	shape.radius = 0.25
	var query := PhysicsShapeQueryParameters3D.new()
	query.shape = shape
	query.collision_mask = 1
	var bad := 0
	var points: Array[Vector3] = []
	for child in folder.get_children():
		var marker := child as Node3D
		if marker == null:
			continue
		var p := marker.global_position
		if str(marker.name).begins_with("objective_"):
			var near := p.distance_to(sunday.global_position) < 5.0 and absf(p.y - sunday.global_position.y) < 0.07
			print("OBJECTIVE ", marker.name, " ", p.snappedf(0.01), " near ", near)
			if not near:
				bad += 1
			continue
		query.transform = Transform3D(Basis(), p + Vector3.UP * 0.9)
		var clear: bool = space.intersect_shape(query, 1).is_empty()
		var down: Dictionary = space.intersect_ray(PhysicsRayQueryParameters3D.create(p + Vector3.UP, p + Vector3.DOWN, 1))
		var on_floor: bool = not down.is_empty() and absf(down.position.y - p.y) < 0.05
		var level := absf(p.y - lukes.global_position.y) < 0.07
		var spawn_free := Vector2(p.x - spawn.global_position.x, p.z - spawn.global_position.z).length() >= 1.3
		var near_luke := p.distance_to(lukes.global_position) < 9.0
		var facing := -marker.global_basis.z
		print("NPC ", marker.name, " ", p.snappedf(0.01), " clear ", clear, " floor ", on_floor, " level ", level, " spawn ", spawn_free, " luke ", near_luke, " facing ", facing.snappedf(0.01))
		if not (clear and on_floor and level and spawn_free and near_luke):
			bad += 1
		points.append(p)
	for i in points.size():
		for j in range(i + 1, points.size()):
			if points[i].distance_to(points[j]) < 1.0:
				print("NPC_GAP ", snappedf(points[i].distance_to(points[j]), 0.01))
				bad += 1
	return bad
