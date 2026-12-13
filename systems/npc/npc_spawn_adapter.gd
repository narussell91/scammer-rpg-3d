class_name NpcSpawnAdapter
extends RefCounted
## Places gameplay props (NPCs, objective proxies) relative to the world's
## existing business entrance markers. Nothing in world/ is edited. It reads
## marker positions and queries world collision (layer 1) only.
##
## Marker *orientation* is deliberately not trusted. In the M02 world the
## marker axes are not aligned with the facades, and sidewalks run
## diagonally in marker space. Instead:
##   1. Explicit override: a Marker3D at `<world>/NpcSpawns/<key>` (optional,
##      not required from the world owner) is used as-is.
##   2. Otherwise a 0.35 m grid of candidate points around the marker is probed.
##      A candidate is valid when its floor is level with the marker (same
##      sidewalk, so never the roadway below a curb), a capsule fits, and there
##      is a clear line from the entrance. Slots are chosen nearest-first with
##      minimum spacing, keeping the doorway itself free. Candidates in the
##      "facade band" (0.75–1.5 m off the nearest wall) are preferred, so props
##      form one row along the storefront and every one can be approached
##      from the street. Any other valid slot is used only if the band runs out.
##   3. Each slot faces away from its nearest wall, toward the street.

const WORLD_MASK := 1
const OVERRIDE_PARENT := ^"NpcSpawns"

var min_radius_m: float = 1.1
var max_radius_m: float = 8.0
var grid_step_m: float = 0.35
## Preferred distance between chosen slots (and from `avoid` points). If a
## narrow frontage cannot fit every key, spacing relaxes in steps down to
## `min_spacing_m` before placement is reported as failed.
var spacing_m: float = 1.4
var min_spacing_m: float = 1.05
## Spacing actually used by the last successful `place()`.
var used_spacing_m: float = 0.0
var facade_band_m: Vector2 = Vector2(0.75, 1.5)
## Floor must be level with the marker. 0.06 m rejects a 0.15 m curb drop.
var max_floor_delta_m: float = 0.06
var clearance_radius_m: float = 0.3
## Diagnostics for tests and the handoff report.
var last_report: Array[Dictionary] = []
var rejected_count: int = 0


## Returns one transform per key (origin on the floor, -Z facing away from
## the nearest wall) or an empty array if not enough valid slots exist.
## `avoid` lists points (e.g. previously placed props) to keep `spacing_m` from.
func place(world: Node3D, anchor: Node3D, keys: PackedStringArray, avoid: PackedVector3Array = PackedVector3Array()) -> Array[Transform3D]:
	last_report.clear()
	rejected_count = 0
	var out: Array[Transform3D] = []
	var space := world.get_world_3d().direct_space_state
	var origin := anchor.global_position
	var all := _candidates(space, origin)
	var band: Array[Vector3] = []
	var rest: Array[Vector3] = []
	for c in all:
		var wd := _wall_distance(space, c)
		if wd >= facade_band_m.x and wd <= facade_band_m.y:
			band.append(c)
		else:
			rest.append(c)
	var candidates: Array[Vector3] = band.duplicate()
	candidates.append_array(rest)
	var sp := spacing_m
	while sp >= min_spacing_m - 1e-3:
		var attempt := _select(space, world, origin, keys, candidates, avoid, sp)
		if attempt.size() == keys.size():
			used_spacing_m = sp
			return attempt
		sp -= 0.1
	push_warning("[NpcSpawnAdapter] could not place %d props near '%s' (%d valid of %d probed)" % [keys.size(), anchor.name, all.size(), all.size() + rejected_count])
	last_report.clear()
	return out


func _select(space: PhysicsDirectSpaceState3D, world: Node3D, origin: Vector3, keys: PackedStringArray, candidates: Array[Vector3], avoid: PackedVector3Array, spacing: float) -> Array[Transform3D]:
	last_report.clear()
	var out: Array[Transform3D] = []
	var overrides := world.get_node_or_null(OVERRIDE_PARENT)
	var taken: PackedVector3Array = avoid.duplicate()
	for key in keys:
		var ov := overrides.get_node_or_null(NodePath(key)) as Marker3D if overrides else null
		if ov != null:
			out.append(ov.global_transform)
			taken.append(ov.global_position)
			last_report.append({"key": key, "source": "override", "position": ov.global_position})
			continue
		var chosen := Vector3.INF
		for c: Vector3 in candidates:
			if _far_from(c, taken, spacing):
				chosen = c
				break
		if chosen == Vector3.INF:
			return out
		taken.append(chosen)
		var facing := _away_from_wall(space, chosen, origin)
		out.append(Transform3D(Basis.looking_at(facing, Vector3.UP), chosen))
		last_report.append({"key": key, "source": "derived", "position": chosen, "distance": chosen.distance_to(origin), "spacing": spacing})
	return out


## Valid floor points around `origin`, nearest first.
func _candidates(space: PhysicsDirectSpaceState3D, origin: Vector3) -> Array[Vector3]:
	var found: Array[Vector3] = []
	var n := int(ceil(max_radius_m / grid_step_m))
	for ix in range(-n, n + 1):
		for iz in range(-n, n + 1):
			var off := Vector3(ix * grid_step_m, 0.0, iz * grid_step_m)
			var d := off.length()
			if d < min_radius_m or d > max_radius_m:
				continue
			var v := validate(space, origin, origin + off)
			if v.ok:
				found.append(v.floor)
			else:
				rejected_count += 1
	found.sort_custom(func(p, q): return p.distance_squared_to(origin) < q.distance_squared_to(origin))
	return found


func _far_from(p: Vector3, others: PackedVector3Array, spacing: float) -> bool:
	for o in others:
		if Vector2(p.x - o.x, p.z - o.z).length() < spacing:
			return false
	return true


## Checks one candidate point against the world. Public for tests.
func validate(space: PhysicsDirectSpaceState3D, from: Vector3, to: Vector3) -> Dictionary:
	var eye := Vector3.UP * 1.0
	var dir := _flat(to - from)
	var ray := PhysicsRayQueryParameters3D.create(from + eye + dir * 0.2, to + eye, WORLD_MASK)
	if not space.intersect_ray(ray).is_empty():
		return {"ok": false, "reason": "blocked line from entrance"}
	var down := PhysicsRayQueryParameters3D.create(to + Vector3.UP * 1.5, to + Vector3.DOWN * 1.5, WORLD_MASK)
	var hit := space.intersect_ray(down)
	if hit.is_empty():
		return {"ok": false, "reason": "no floor"}
	if (hit.normal as Vector3).angle_to(Vector3.UP) > deg_to_rad(20.0):
		return {"ok": false, "reason": "floor too steep"}
	var floor_pos: Vector3 = hit.position
	if absf(floor_pos.y - from.y) > max_floor_delta_m:
		return {"ok": false, "reason": "floor not level with entrance (%.2f m)" % (floor_pos.y - from.y)}
	var shape := SphereShape3D.new()
	shape.radius = clearance_radius_m
	var q := PhysicsShapeQueryParameters3D.new()
	q.shape = shape
	q.collision_mask = WORLD_MASK
	for h in [0.45, 1.0, 1.5]:
		q.transform = Transform3D(Basis(), floor_pos + Vector3.UP * h)
		if not space.intersect_shape(q, 1).is_empty():
			return {"ok": false, "reason": "no clearance"}
	return {"ok": true, "floor": floor_pos}


func _wall_distance(space: PhysicsDirectSpaceState3D, p: Vector3) -> float:
	var eye := p + Vector3.UP * 1.0
	var best := INF
	for i in 8:
		var w := _wall_hit(space, eye, Vector3(cos(TAU * i / 8.0), 0.0, sin(TAU * i / 8.0)), 2.5)
		if not w.is_empty():
			best = minf(best, w.distance)
	return best


## A hit counts as a wall only if the surface is wider than a post: rays
## offset ±0.45 m sideways must hit at a similar distance. Bollards, poles
## and hydrants are ignored for row and facing decisions.
func _wall_hit(space: PhysicsDirectSpaceState3D, eye: Vector3, dir: Vector3, max_d: float) -> Dictionary:
	var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(eye, eye + dir * max_d, WORLD_MASK))
	if hit.is_empty():
		return {}
	var d0 := eye.distance_to(hit.position)
	var side := dir.cross(Vector3.UP).normalized() * 0.45
	for o in [side, -side]:
		var h2 := space.intersect_ray(PhysicsRayQueryParameters3D.create(eye + o, eye + o + dir * (max_d + 0.6), WORLD_MASK))
		if h2.is_empty() or absf((eye + o).distance_to(h2.position) - d0) > 0.35:
			return {}
	return {"distance": d0, "normal": _flat(hit.normal)}


## Horizontal direction pointing away from the nearest wall within 4 m;
## falls back to "away from the entrance".
func _away_from_wall(space: PhysicsDirectSpaceState3D, p: Vector3, entrance: Vector3) -> Vector3:
	var best_d := INF
	var best_n := Vector3.ZERO
	var eye := p + Vector3.UP * 1.0
	for i in 16:
		var a := TAU * i / 16.0
		var w := _wall_hit(space, eye, Vector3(cos(a), 0.0, sin(a)), 4.0)
		if not w.is_empty() and w.distance < best_d:
			best_d = w.distance
			best_n = w.normal
	if best_n != Vector3.ZERO and best_n != Vector3.FORWARD:
		return best_n
	return _flat(p - entrance)


static func _flat(v: Vector3) -> Vector3:
	v.y = 0.0
	return v.normalized() if v.length_squared() > 1e-8 else Vector3.FORWARD
