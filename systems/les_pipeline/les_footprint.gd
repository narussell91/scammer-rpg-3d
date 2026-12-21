class_name LesFootprint
extends RefCounted
## Plan geometry shared by the manifest checks, asset checks and collision.
## Rings are counter-clockwise in (east, north), as in the manifest.


static func signed_area(ring: PackedVector2Array) -> float:
	var total := 0.0
	for i in ring.size():
		total += ring[i].cross(ring[(i + 1) % ring.size()])
	return total * 0.5


static func is_simple(ring: PackedVector2Array) -> bool:
	var n := ring.size()
	for i in n:
		for j in range(i + 2, n):
			if i == 0 and j == n - 1:
				continue
			if Geometry2D.segment_intersects_segment(ring[i], ring[(i + 1) % n], ring[j], ring[(j + 1) % n]) != null:
				return false
	return not Geometry2D.triangulate_polygon(ring).is_empty()


## Unit vector pointing out of the building across edge `index`.
static func outward(ring: PackedVector2Array, index: int) -> Vector2:
	var d := (ring[(index + 1) % ring.size()] - ring[index]).normalized()
	return Vector2(d.y, -d.x)


## Chord midpoint and outward direction of a run of consecutive edges.
## Empty when the edges are not one consecutive run.
static func frontage(ring: PackedVector2Array, edges: Array) -> Dictionary:
	var n := ring.size()
	var members := {}
	for e in edges:
		if int(e) >= n:
			return {}
		members[int(e)] = true
	var first := -1
	for e: int in members:
		if not members.has((e + n - 1) % n):
			if first != -1:
				return {}
			first = e
	if first == -1:
		return {}
	var a := ring[first]
	var b := ring[(first + members.size()) % n]
	var d := (b - a).normalized()
	return {"midpoint": (a + b) * 0.5, "outward": Vector2(d.y, -d.x), "length": a.distance_to(b)}


## Ring in the asset's own frame: x = local X, y = local Z.
static func to_local(ring: PackedVector2Array, placement: Transform3D) -> PackedVector2Array:
	var inverse := placement.affine_inverse()
	var out := PackedVector2Array()
	for p in ring:
		var q := inverse * Vector3(p.x, placement.origin.y, -p.y)
		out.append(Vector2(q.x, q.z))
	return out


static func bounds(ring: PackedVector2Array) -> Rect2:
	var rect := Rect2(ring[0], Vector2.ZERO)
	for p in ring:
		rect = rect.expand(p)
	return rect


static func area_of(polygons: Array[PackedVector2Array]) -> float:
	var total := 0.0
	for p in polygons:
		total += signed_area(p)
	return absf(total)


## Overlap that survives shrinking both footprints by `slack` metres.
## Surveyed neighbours already cross by centimetres; that is not an error.
static func deep_overlap(a: PackedVector2Array, b: PackedVector2Array, slack: float) -> float:
	if not bounds(a).intersects(bounds(b)):
		return 0.0
	var total := 0.0
	for sa in Geometry2D.offset_polygon(a, -slack):
		for sb in Geometry2D.offset_polygon(b, -slack):
			total += area_of(Geometry2D.intersect_polygons(sa, sb))
	return total


## Extruded walls and roof as outward-facing triangles in the asset frame.
static func extrusion_faces(local_ring: PackedVector2Array, height: float) -> PackedVector3Array:
	var faces := PackedVector3Array()
	var n := local_ring.size()
	for i in n:
		var a := local_ring[i]
		var b := local_ring[(i + 1) % n]
		var a0 := Vector3(a.x, 0, a.y)
		var b0 := Vector3(b.x, 0, b.y)
		var a1 := Vector3(a.x, height, a.y)
		var b1 := Vector3(b.x, height, b.y)
		# Godot front faces wind clockwise.
		faces.append_array([a0, a1, b1, a0, b1, b0])
	var tris := Geometry2D.triangulate_polygon(local_ring)
	for i in range(0, tris.size(), 3):
		var p := [local_ring[tris[i]], local_ring[tris[i + 1]], local_ring[tris[i + 2]]]
		if (p[1] - p[0]).cross(p[2] - p[0]) < 0.0:
			p.reverse()
		for q: Vector2 in p:
			faces.append(Vector3(q.x, height, q.y))
	return faces
