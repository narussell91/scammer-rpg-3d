extends SceneTree
## M05-QA Q03: automated defect audit of the Broome/Orchard pilot area (QA only).
##
##   godot --headless --path . -s res://tests/world/m05/world_audit.gd -- \
##     --out=/abs/audit.json [--world=res://...tscn] [--radius=45] \
##     [--accepted=res://tests/world/m05/accepted_findings.json] [--fail-on=S1,S2]
##
## Probes run against the instantiated world. Visible meshes inside the pilot
## radius are mirrored into test-only trimesh bodies on physics layer 20 (never
## saved, one-sided so back faces can be told apart), so rays can test what the
## player SEES; layer 1 is the authoritative gameplay collision.
##
## Each finding is classified:
##   confirmed  - measured geometric/data fact, reproducible by the probe
##   candidate  - measured, but whether it is wrong needs a human (e.g. a gap
##                that exists in the source footprints may be a real alley)
##   subjective - an artistic observation backed by numbers, not a defect claim
## Severity: S1 blocks gameplay; S2 major visible/gameplay defect; S3 minor;
## S4 cosmetic/informational.
##
## Run it WINDOWED (xvfb-run on display-less Linux): under --headless the dummy
## rendering server does not store MultiMesh instance transforms, so every
## instanced prop reads as sitting at the origin. In headless mode the prop and
## instance-duplicate checks are reported NOT_RUN instead of producing noise.
##
## Exit codes: 0 audit completed (findings do not fail it); 4 --fail-on given and
## a non-accepted finding at those severities exists; 2 the audit could not run.

const VIS := 1 << 19
const WORLD := 1
const GEO := "res://world/geography/"
const PLAYER_RADIUS := 0.32
const PLAYER_HEIGHT := 1.8
const BUILDING_LINE_LAT := 7.7

var args := {}
var findings: Array = []
var stats := {}
var w: Node3D
var space: PhysicsDirectSpaceState3D
var footprints := {}   # building_id -> Array[PackedVector2Array] (world x,z)
var heights := {}      # building_id -> roof height m
var legs := {}         # name -> Vector2 unit dir (world x,z)
var segments: Array = [] # [Vector2 a, Vector2 b, street name] every centreline segment
var sidewalks: Array = []  # PackedVector2Array source sidewalk polygons (world x,z)
var self_bodies := {}  # MeshInstance3D instance id -> Array[RID]
var radius := 45.0


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--"):
			var kv := a.substr(2).split("=", true, 1)
			args[kv[0]] = kv[1] if kv.size() > 1 else "true"
	_run.call_deferred()


func _run() -> void:
	radius = float(args.get("radius", "45"))
	var world_path := str(args.get("world", "res://world/lower_east_side/broome_orchard.tscn"))
	var packed := load(world_path) as PackedScene
	if packed == null:
		_fatal("world %s did not load" % world_path)
		return
	w = packed.instantiate() as Node3D
	root.add_child(w)
	for i in 4:
		await physics_frame
	space = w.get_world_3d().direct_space_state
	if not _load_geography():
		_fatal("geography sources missing")
		return
	var n := _build_visual_bodies()
	for i in 3:
		await physics_frame
	stats["visual_probe_bodies"] = n

	_audit_faces_and_collision()     # missing faces, inverted normals, collision mismatch
	_audit_gaps()                    # unintended gaps / alleys along pilot frontages
	_audit_proportions()             # heights vs register, storefront fit
	_audit_fog()                     # haze (subjective, numeric)
	_audit_floating_and_buried()     # floating / intersecting props
	_audit_duplicates()              # duplicate / coplanar meshes, double facades
	_audit_entrances()               # inaccessible entrances
	_audit_marker_orientation()      # marker yaw vs register facing

	_finish(world_path)


# ------------------------------------------------------------------ setup
func _load_geography() -> bool:
	var b: Variant = _json(GEO + "normalized/buildings.geojson")
	var reg: Variant = _json(GEO + "BUILDING_REGISTER.json")
	var c: Variant = _json(GEO + "normalized/centerlines.geojson")
	if b == null or reg == null or c == null:
		return false
	for f in b.features:
		var g: Dictionary = f.geometry
		var rings: Array = [g.coordinates[0]] if g.type == "Polygon" else g.coordinates.map(func(p): return p[0])
		var bid := str(f.properties.building_id)
		for ring in rings:
			var poly := PackedVector2Array()
			for p in ring:
				poly.append(Vector2(float(p[0]), -float(p[1])))
			if poly.size() > 1 and poly[0].distance_to(poly[poly.size() - 1]) < 0.001:
				poly.remove_at(poly.size() - 1)
			if not footprints.has(bid):
				footprints[bid] = []
			footprints[bid].append(poly)
	var sw: Variant = _json(GEO + "normalized/sidewalks.geojson")
	if sw != null:
		for f in sw.features:
			var g: Dictionary = f.geometry
			var rings: Array = [g.coordinates[0]] if g.type == "Polygon" else g.coordinates.map(func(p): return p[0])
			for ring in rings:
				var poly := PackedVector2Array()
				for p in ring:
					poly.append(Vector2(float(p[0]), -float(p[1])))
				sidewalks.append(poly)
	for row in reg.buildings:
		heights[str(row.building_id)] = float(row.get("roof_y_m", row.get("height_m", 0.0)))
	for f in c.features:
		var name := str(f.properties.get("full_street_name", ""))
		var cpts: Array = f.geometry.coordinates
		for i in cpts.size() - 1:
			segments.append([Vector2(float(cpts[i][0]), -float(cpts[i][1])), Vector2(float(cpts[i + 1][0]), -float(cpts[i + 1][1])), name])
		if name != "BROOME ST" and name != "ORCHARD ST":
			continue
		var pts: Array = f.geometry.coordinates
		for pair in [[pts[0], pts[pts.size() - 1]], [pts[pts.size() - 1], pts[0]]]:
			var a := Vector2(float(pair[0][0]), -float(pair[0][1]))
			var b2 := Vector2(float(pair[1][0]), -float(pair[1][1]))
			if a.length() < 0.01:
				var d := b2.normalized()
				var key := ("orchard_" + ("north" if d.y < 0 else "south")) if name == "ORCHARD ST" else ("broome_" + ("east" if d.x > 0 else "west"))
				legs[key] = d
	return legs.size() == 4


func _pilot_buildings() -> Array:
	var out: Array = []
	for bid in footprints:
		for poly in footprints[bid]:
			for p in poly:
				if p.length() < radius:
					out.append(bid)
					break
			if out.has(bid):
				break
	out.sort()
	return out


func _build_visual_bodies() -> int:
	var count := 0
	for m in w.find_children("*", "MeshInstance3D", true, false):
		var mi := m as MeshInstance3D
		if mi.mesh == null or not mi.is_visible_in_tree():
			continue
		var ab := mi.global_transform * mi.get_aabb()
		var c2 := Vector2(ab.get_center().x, ab.get_center().z)
		var half := Vector2(ab.size.x, ab.size.z).length() / 2.0
		if c2.length() - half > radius + 15.0:
			continue
		var body := StaticBody3D.new()
		body.collision_layer = VIS
		body.collision_mask = 0
		body.set_meta(&"source", str(w.get_path_to(mi)))
		var cs := CollisionShape3D.new()
		var shape := ConcavePolygonShape3D.new()
		shape.set_faces(mi.mesh.get_faces())
		shape.backface_collision = false
		cs.shape = shape
		body.add_child(cs)
		w.add_child(body)
		body.global_transform = mi.global_transform
		self_bodies[mi.get_instance_id()] = [body.get_rid()]
		count += 1
	return count


# ------------------------------------------------------------------ probes
func _ray(from: Vector3, to: Vector3, mask: int, exclude: Array = [], back := true) -> Dictionary:
	var q := PhysicsRayQueryParameters3D.create(from, to, mask, exclude)
	q.hit_back_faces = back
	q.hit_from_inside = false
	return space.intersect_ray(q)


func _inside_other(p: Vector2, me: String) -> String:
	for bid in footprints:
		if bid == me:
			continue
		for poly in footprints[bid]:
			if Geometry2D.is_point_in_polygon(p, poly):
				return bid
	return ""


func _street_facing(p: Vector2) -> bool:
	for k in legs:
		var d: Vector2 = legs[k]
		var along := p.dot(d)
		var lat := absf(p.dot(Vector2(-d.y, d.x)))
		if along > -2.0 and along < radius + 15.0 and lat < BUILDING_LINE_LAT + 3.0:
			return true
	return false


func _audit_faces_and_collision() -> void:
	var probes := 0
	var front := 0
	var back := 0
	var miss := 0
	var coll_mismatch := 0
	for bid in _pilot_buildings():
		var h: float = heights.get(bid, 0.0)
		if h <= 0.5:
			continue
		for poly in footprints[bid]:
			var ccw := _signed_area(poly) > 0.0
			for i in poly.size():
				var a: Vector2 = poly[i]
				var b: Vector2 = poly[(i + 1) % poly.size()]
				if a.distance_to(b) < 1.5:
					continue
				var mid := (a + b) / 2.0
				var t := (b - a).normalized()
				var n := Vector2(t.y, -t.x) if ccw else Vector2(-t.y, t.x)  # outward
				var neighbour := _inside_other(mid + n * 0.6, bid)
				var min_y := 0.0
				if neighbour != "":
					min_y = float(heights.get(neighbour, h)) + 0.75  # only the exposed part of a party wall
				var facing_street := _street_facing(mid + n * 3.0)
				for y in [1.2, h * 0.5, h - 1.2]:
					if y < min_y or y < 0.6 or y > h - 0.4:
						continue
					probes += 1
					var p0 := Vector3(mid.x + n.x * 3.0, y, mid.y + n.y * 3.0)
					var p1 := Vector3(mid.x - n.x * 2.0, y, mid.y - n.y * 2.0)
					var dir := (p1 - p0).normalized()
					var hit := _ray(p0, p1, VIS)
					var where := {"building_id": bid, "edge_mid": [snappedf(mid.x, 0.01), snappedf(mid.y, 0.01)], "height_m": snappedf(y, 0.01),
						"outward": [snappedf(n.x, 0.001), snappedf(n.y, 0.001)], "street_facing": facing_street,
						"exposed_party_wall": neighbour != "", "neighbour": neighbour}
					if hit.is_empty():
						miss += 1
						# How far inside the footprint is the first visible surface, if any?
						var deep := _ray(p0, Vector3(mid.x - n.x * 14.0, y, mid.y - n.y * 14.0), VIS)
						where.first_surface_inside_m = snappedf(p0.distance_to(deep.position) - 3.0, 0.01) if not deep.is_empty() else null
						where.first_surface_source = str(deep.collider.get_meta(&"source", "?")) if not deep.is_empty() else null
						_find("missing_face", "S2" if facing_street else "S3", "confirmed",
							"No visible surface within 3 m outside / 2 m inside the footprint edge (see-through or set-back facade; first_surface_inside_m says where the view stops).", where)
					elif (hit.normal as Vector3).dot(dir) > 0.0:
						back += 1
						where.hit = _arr(hit.position)
						where.source = str(hit.collider.get_meta(&"source", "?"))
						_find("inverted_or_backface_only", "S2" if facing_street else "S3", "confirmed",
							"The first visible surface is a back face (inverted normal or single-sided wall seen from behind).", where)
					else:
						front += 1
					# Collision vs visual at player height only (where it matters).
					if y == 1.2 and facing_street and not hit.is_empty() and (hit.normal as Vector3).dot(dir) < 0.0:
						var ch := _ray(p0, p1, WORLD)
						var vis_d: float = p0.distance_to(hit.position)
						var col_d: float = p0.distance_to(ch.position) if not ch.is_empty() else INF
						var delta := col_d - vis_d
						if is_inf(col_d) or absf(delta) > 0.4:
							coll_mismatch += 1
							where.visual_hit_m = snappedf(vis_d, 0.01)
							where.collision_hit_m = snappedf(col_d, 0.01) if not is_inf(col_d) else null
							where.source = str(hit.collider.get_meta(&"source", "?"))
							var kind := "no collision behind the visible wall (player can walk into it)" if is_inf(col_d) else (
								"collision %.2f m %s the visible surface" % [absf(delta), "in front of" if delta < 0 else "behind"])
							_find("collision_mismatch", "S2" if is_inf(col_d) or delta > 0.4 else "S3", "confirmed", kind + ".", where)
	stats["faces"] = {"probes": probes, "front_face_hits": front, "back_face_hits": back, "misses": miss, "collision_mismatches": coll_mismatch}


func _audit_gaps() -> void:
	## Sweep each pilot frontage just outside the building line at 0.25 m steps;
	## report runs where a ray penetrates > 2 m past the building line (an
	## opening into an alley or a see-through seam). Run edges are refined to
	## 1 cm, so a hairline seam crack is told apart from a real gap. Samples on
	## a crossing street's roadbed are skipped.
	var runs_out: Array = []
	var step := 0.25
	for leg in legs:
		var d: Vector2 = legs[leg]
		var street := "ORCHARD ST" if leg.begins_with("orchard") else "BROOME ST"
		for side in [1, -1]:
			var nrm: Vector2 = Vector2(-d.y, d.x) * side   # street -> buildings
			var opens: Array = []
			var along := 8.0
			var stop := minf(radius + 8.0, 55.0)
			while along <= stop:
				var line := d * along + nrm * BUILDING_LINE_LAT
				if _near_cross_street(line, street, 9.0):
					opens.append(null)
				else:
					opens.append(_opening_depth(d, nrm, along) > 2.0)
				along += step
			var i := 0
			while i < opens.size():
				if opens[i] != true:
					i += 1
					continue
				var j := i
				while j + 1 < opens.size() and opens[j + 1] == true:
					j += 1
				var a0 := _refine(d, nrm, 8.0 + i * step, 8.0 + (i - 1) * step)
				var a1 := _refine(d, nrm, 8.0 + j * step, 8.0 + (j + 1) * step)
				var width := a1 - a0
				var mid_along := (a0 + a1) / 2.0
				var mid := d * mid_along + nrm * BUILDING_LINE_LAT
				var src := _source_gap_at(mid, nrm)
				var rec := {"leg": leg, "side": side, "along_m": [snappedf(a0, 0.01), snappedf(a1, 0.01)], "width_m": snappedf(width, 0.01),
					"depth_past_building_line_m": snappedf(_opening_depth(d, nrm, mid_along), 0.01),
					"world_xz": [snappedf(mid.x, 0.01), snappedf(mid.y, 0.01)], "source_footprints": src}
				runs_out.append(rec)
				if src == "contiguous" and width < 0.25:
					# Ray-level only: a 2-3 cm slit is under one pixel at normal
					# viewing distance; promote it only if a close-up shows it.
					_find("facade_seam_crack", "S4", "candidate",
						"A probe ray passes through a %.2f m slit at a facade seam where the source footprints are contiguous (hollow building shell behind). Check the defect close-up before treating it as visible." % width, rec)
				elif src == "contiguous":
					_find("unintended_gap", "S2", "confirmed",
						"Visible opening %.2f m wide where the source footprints are contiguous." % width, rec)
				else:
					_find("gap_or_alley", "S3", "candidate",
						"Visible opening %.2f m wide that also exists in the source footprints; verify against street imagery whether it is a real alley/air shaft or a footprint-data artefact." % width, rec)
				i = j + 1
	stats["frontage_openings"] = runs_out.size()


func _opening_depth(d: Vector2, nrm: Vector2, along: float) -> float:
	var base := d * along + nrm * (BUILDING_LINE_LAT - 1.5)
	var p0 := Vector3(base.x, 1.5, base.y)
	var p1 := p0 + Vector3(nrm.x, 0, nrm.y) * 9.0
	var hit := _ray(p0, p1, VIS)
	return (9.0 if hit.is_empty() else p0.distance_to(hit.position)) - 1.5


func _refine(d: Vector2, nrm: Vector2, open_at: float, closed_at: float) -> float:
	## Bisect between an open and a closed sample to 1 cm.
	var o := open_at
	var c := closed_at
	for k in 8:
		var m := (o + c) / 2.0
		if _opening_depth(d, nrm, m) > 2.0:
			o = m
		else:
			c = m
	return (o + c) / 2.0


func _near_cross_street(p: Vector2, own: String, dist: float) -> bool:
	for sgm in segments:
		if sgm[2] == own:
			continue
		if p.distance_to(Geometry2D.get_closest_point_to_segment(p, sgm[0], sgm[1])) < dist:
			return true
	return false


func _source_gap_at(mid: Vector2, nrm: Vector2) -> String:
	## Classify the opening against the source data: is the point 0.6 m inside
	## the building line covered by any footprint?
	for k in [0.6, 1.5, 3.0]:
		var p: Vector2 = mid + nrm * float(k)
		if _inside_other(p, "") != "":
			return "contiguous"
	return "gap_in_source_footprints"


func _audit_proportions() -> void:
	var facade := load("res://world/buildings/generated/m02/facades.glb") as PackedScene
	var rows: Array = []
	if facade == null:
		_find("proportions_unmeasured", "S4", "confirmed", "facades.glb did not load; heights not measured.", {})
		return
	var inst := facade.instantiate()
	var pilot := _pilot_buildings()
	for m in inst.find_children("bin_*", "MeshInstance3D", true, false):
		var mi := m as MeshInstance3D
		var bid := "bin:" + String(mi.name).trim_prefix("bin_")
		if not pilot.has(bid):
			continue
		var top := (mi.transform * mi.get_aabb()).end.y
		var want: float = heights.get(bid, 0.0)
		var delta := top - want
		var rec := {"building_id": bid, "mesh_top_m": snappedf(top, 0.01), "register_roof_m": snappedf(want, 0.01), "delta_m": snappedf(delta, 0.01)}
		rows.append(rec)
		# Parapets/cornices add up to ~1.5 m above the surveyed roof.
		if delta < -0.5 or delta > maxf(1.5, want * 0.08):
			_find("height_mismatch", "S3", "candidate", "Facade mesh top differs from the surveyed roof height by %.2f m (could be a deliberate bulkhead/parapet; confirm in the roofline captures)." % delta, rec)
	inst.free()
	# Storefront intervals vs authored business assets (width/height fit).
	var slots: Variant = _json("res://world/buildings/generated/m02/STOREFRONT_SLOTS.json")
	var manifest: Variant = _json("res://assets/models/businesses/MANIFEST.json")
	var by_id := {}
	for a in manifest.assets:
		by_id[str(a.business_id)] = a
	var fits: Array = []
	for s in slots.slots:
		var id := str(s.business_id)
		var node := w.find_child("BusinessAsset_" + id, true, false) as Node3D
		if node == null:
			continue
		var local := _local_aabb(node)
		var rec := {"business_id": id, "slot_width_m": float(s.width_m), "asset_width_m": snappedf(local.size.x, 0.01),
			"asset_height_m": snappedf(local.size.y, 0.01), "manifest_width_m": float(by_id.get(id, {}).get("width_m", 0.0))}
		fits.append(rec)
		var ratio := local.size.x / maxf(float(s.width_m), 0.01)
		if ratio < 0.9 or ratio > 1.1:
			_find("storefront_width_mismatch", "S3", "confirmed",
				"Authored storefront is %.0f%% of its surveyed interval width." % (ratio * 100.0), rec)
	stats["proportions"] = {"buildings": rows, "storefronts": fits}


func _audit_fog() -> void:
	var env_node := w.find_child("WorldEnvironment", true, false) as WorldEnvironment
	if env_node == null or env_node.environment == null:
		return
	var e := env_node.environment
	var rec := {"fog_enabled": e.fog_enabled, "fog_mode": ["exponential", "depth"][e.fog_mode] if e.fog_mode < 2 else str(e.fog_mode),
		"density": e.fog_density, "sky_affect": e.fog_sky_affect, "aerial_perspective": e.fog_aerial_perspective,
		"light_color": [e.fog_light_color.r, e.fog_light_color.g, e.fog_light_color.b], "height_density": e.fog_height_density,
		"volumetric": e.volumetric_fog_enabled}
	if e.fog_enabled and e.fog_mode == Environment.FOG_MODE_EXPONENTIAL:
		var amt := {}
		for dist in [25, 50, 100, 200, 400]:
			amt[str(dist)] = snappedf(1.0 - exp(-e.fog_density * dist), 0.001)
		rec.fog_amount_at_distance_m = amt
		rec.distance_to_50pct_fog_m = snappedf(log(2.0) / maxf(e.fog_density, 1e-6), 0.1)
		var sev := "S4"
		var text := "Exponential fog: %.0f%% at 50 m, %.0f%% at 100 m; sky fully fogged (sky_affect %.2f). Haze is an art-direction judgement, not a measured defect." % [amt["50"] * 100, amt["100"] * 100, e.fog_sky_affect]
		if float(amt["50"]) > 0.35:
			sev = "S3"
			text = "Fog exceeds 35% within 50 m (the far side of the pilot block). " + text
		_find("fog_haze", sev, "subjective", text, rec)
	stats["fog"] = rec


func _headless() -> bool:
	return DisplayServer.get_name() == "headless"


func _audit_floating_and_buried() -> void:
	var items: Array = []  # [label, AABB global, exclude RIDs]
	for root_name in ["Dressing", "HeroDressing", "Architecture/Props"]:
		var r := w.get_node_or_null(root_name)
		if r == null:
			continue
		for m in r.find_children("*", "MeshInstance3D", true, false):
			var mi := m as MeshInstance3D
			if mi.mesh != null and mi.is_visible_in_tree():
				items.append([str(w.get_path_to(mi)), mi.global_transform * mi.get_aabb(), self_bodies.get(mi.get_instance_id(), [])])
		for m in r.find_children("*", "MultiMeshInstance3D", true, false):
			if _headless():
				continue
			var mm := m as MultiMeshInstance3D
			if mm.multimesh == null or mm.multimesh.mesh == null or not mm.is_visible_in_tree():
				continue
			var la := mm.multimesh.mesh.get_aabb()
			for i in mm.multimesh.instance_count:
				var t := mm.global_transform * mm.multimesh.get_instance_transform(i)
				items.append(["%s[%d] (%s)" % [w.get_path_to(mm), i, mm.get_parent().name], t * la, []])
	for n in w.find_children("BusinessAsset_*", "Node3D", true, false):
		for m in n.find_children("*", "MeshInstance3D", true, false):
			var mi := m as MeshInstance3D
			items.append([str(w.get_path_to(mi)), mi.global_transform * mi.get_aabb(), self_bodies.get(mi.get_instance_id(), [])])
	var checked := 0
	var floating := 0
	var buried := 0
	for it in items:
		var ab: AABB = it[1]
		var c := ab.get_center()
		if Vector2(c.x, c.z).length() > radius or ab.size.y < 0.04:
			continue  # outside pilot, or a flat decal
		checked += 1
		var bottom := ab.position.y
		# Highest surface under any of five points of the footprint (an arm or
		# canopy can overhang the road while the base stands on the sidewalk).
		var support := -INF
		for o in [Vector2(0, 0), Vector2(-0.4, -0.4), Vector2(0.4, -0.4), Vector2(-0.4, 0.4), Vector2(0.4, 0.4)]:
			var probe := Vector3(c.x + o.x * ab.size.x, bottom, c.z + o.y * ab.size.z)
			var start := probe + Vector3(0, minf(0.5, ab.size.y * 0.5), 0)
			var down := _ray(start, probe - Vector3(0, 3.0, 0), WORLD | VIS, it[2])
			if not down.is_empty():
				support = maxf(support, float(down.position.y))
		if is_inf(support):
			continue
		var down := {"position": Vector3(c.x, support, c.z)}
		var gap := bottom - support
		var rec := {"item": it[0], "aabb_bottom_y": snappedf(bottom, 0.001), "support_y": snappedf(float(down.position.y), 0.001),
			"gap_m": snappedf(gap, 0.001), "center": _arr(c.snappedf(0.01)), "size": _arr(ab.size.snappedf(0.01))}
		if gap > 0.08 and not _attached(ab, it[2]):
			floating += 1
			_find("floating_geometry", "S3" if gap > 0.25 else "S4", "confirmed" if gap > 0.15 else "candidate",
				"Bottom of the object is %.2f m above the surface below it and it touches no wall." % gap, rec)
		elif gap < -0.30 and ab.size.y > 0.5:
			buried += 1
			_find("intersecting_geometry", "S3", "candidate",
				"Object bottom is %.2f m below the surface it stands on (sunk into ground/curb or intersecting a surface)." % -gap, rec)
	stats["props"] = {"checked": checked, "floating": floating, "buried": buried,
		"multimesh_instances": "NOT_RUN (headless: instance transforms unavailable)" if _headless() else "checked"}


func _attached(ab: AABB, exclude: Array) -> bool:
	var c := ab.get_center()
	for d in [Vector3.RIGHT, Vector3.LEFT, Vector3.FORWARD, Vector3.BACK, Vector3.UP]:
		var reach := absf(ab.size.dot(d)) / 2.0 + 0.2
		if not _ray(c, c + d * reach, WORLD | VIS, exclude).is_empty():
			return true
	return false


func _audit_duplicates() -> void:
	var seen := {}
	var dup := 0
	for m in w.find_children("*", "MeshInstance3D", true, false):
		var mi := m as MeshInstance3D
		if mi.mesh == null or not mi.is_visible_in_tree():
			continue
		var ab := mi.global_transform * mi.get_aabb()
		if Vector2(ab.get_center().x, ab.get_center().z).length() > radius + 15.0:
			continue
		var key := "%d|%s|%s" % [mi.mesh.get_surface_count(), str(ab.position.snappedf(0.01)), str(ab.size.snappedf(0.01))]
		if seen.has(key):
			dup += 1
			_find("duplicate_mesh", "S3", "confirmed",
				"Two visible meshes with identical bounds and surface count (coplanar duplicate, z-fighting risk).",
				{"a": seen[key], "b": str(w.get_path_to(mi)), "aabb": [_arr(ab.position), _arr(ab.size)]})
		else:
			seen[key] = str(w.get_path_to(mi))
	# Double storefront representations (procedural interval + authored asset).
	for n in w.find_children("storefront_*", "Node3D", true, false):
		var id := String(n.name).trim_prefix("storefront_")
		var asset := w.find_child("BusinessAsset_" + id, true, false) as Node3D
		if asset and asset.is_visible_in_tree() and (n as Node3D).is_visible_in_tree():
			dup += 1
			_find("duplicate_facade", "S2", "confirmed", "Procedural storefront interval and authored asset are both visible.", {"business_id": id})
	# Same multimesh instance placed twice (needs a real rendering server).
	for m in ([] if _headless() else w.find_children("*", "MultiMeshInstance3D", true, false)):
		var mm := (m as MultiMeshInstance3D).multimesh
		if mm == null:
			continue
		var seen_t := {}
		for i in mm.instance_count:
			var o := mm.get_instance_transform(i).origin.snappedf(0.01)
			if seen_t.has(o):
				dup += 1
				_find("duplicate_instance", "S4", "confirmed", "Two instances of the same prop at the same position.",
					{"multimesh": str(w.get_path_to(m)), "parent": str(m.get_parent().name), "indices": [seen_t[o], i], "position": _arr(o)})
			seen_t[o] = i
	stats["duplicates"] = dup


func _audit_entrances() -> void:
	var ent := w.get_node_or_null("Entrances")
	var rows := {}
	if ent == null:
		_find("entrances_missing", "S1", "confirmed", "World has no Entrances node.", {})
		return
	var reg: Variant = _json(GEO + "LOCATION_REGISTER.json")
	var facing := {}
	for l in reg.locations:
		if l.get("entrance_facing") != null:
			facing[str(l.business_id)] = Vector3(float(l.entrance_facing[0]), 0, float(l.entrance_facing[2])).normalized()
	var cap := CapsuleShape3D.new()
	cap.radius = PLAYER_RADIUS
	cap.height = PLAYER_HEIGHT
	for m in ent.get_children():
		var id := str(m.get_meta(&"business_id", String(m.name)))
		var p: Vector3 = (m as Node3D).global_position
		var out: Vector3 = facing.get(id, Vector3.ZERO)
		var rec := {"business_id": id, "marker": _arr(p)}
		# 1) standing room on the marker
		var q := PhysicsShapeQueryParameters3D.new()
		q.shape = cap
		q.collision_mask = WORLD
		q.transform = Transform3D(Basis(), p + Vector3(0, PLAYER_HEIGHT / 2.0 + 0.05, 0))
		rec.capsule_overlaps = space.intersect_shape(q, 4).size()
		# 2) a 2.5 m approach corridor from the street side
		var approach_free := 1.0
		if out != Vector3.ZERO:
			q.transform = Transform3D(Basis(), p + out * 2.5 + Vector3(0, PLAYER_HEIGHT / 2.0 + 0.05, 0))
			q.motion = -out * 2.3
			var frac := space.cast_motion(q)
			q.motion = Vector3.ZERO
			approach_free = float(frac[0]) if frac.size() > 0 else 1.0
		rec.approach_free_fraction = snappedf(approach_free, 0.001)
		# 3) what is behind the marker: a door/storefront surface, and is it reachable?
		if out != Vector3.ZERO:
			var eye := p + Vector3(0, 1.2, 0)
			var vh := _ray(eye, eye - out * 4.0, VIS)
			var chit := _ray(eye, eye - out * 4.0, WORLD)
			rec.visual_surface_behind_m = snappedf(eye.distance_to(vh.position), 0.01) if not vh.is_empty() else null
			rec.collision_behind_m = snappedf(eye.distance_to(chit.position), 0.01) if not chit.is_empty() else null
			rec.visual_behind_source = str(vh.collider.get_meta(&"source", "?")) if not vh.is_empty() else null
			if vh.is_empty():
				_find("entrance_no_facade", "S2", "confirmed", "No visible facade within 4 m behind the entrance marker.", rec)
			elif eye.distance_to(vh.position) > 2.0:
				_find("entrance_far_from_door", "S3", "confirmed",
					"The visible storefront is %.2f m behind the marker; the interaction point is not at the door." % eye.distance_to(vh.position), rec)
		# 4) walkable sidewalk depth in front of the door (until the curb drop)
		if out != Vector3.ZERO:
			# The curb is a step (> 5 cm within 10 cm) or the roadbed level
			# (< 4 cm); a gentle sidewalk cross-slope is not a curb.
			var depth := 0.0
			var prev_y := INF
			var profile: Array = []
			while depth < 8.0:
				var q2 := p + out * (depth + 0.1)
				var gh := _ray(q2 + Vector3(0, 1, 0), q2 - Vector3(0, 1, 0), WORLD)
				var gy := float(gh.position.y) if not gh.is_empty() else -INF
				profile.append(snappedf(gy, 0.001))
				if gh.is_empty() or gy < 0.04 or (not is_inf(prev_y) and prev_y - gy > 0.05):
					break
				prev_y = gy
				depth += 0.1
			rec.ground_profile_outward_y = profile
			# Same walk against the visible ground: where does the curb *look* to be?
			var vdepth := 0.0
			var vprev := INF
			while vdepth < 8.0:
				var q4 := p + out * (vdepth + 0.1)
				var vh := _ray(q4 + Vector3(0, 1, 0), q4 - Vector3(0, 1, 0), VIS)
				var vy := float(vh.position.y) if not vh.is_empty() else -INF
				if vh.is_empty() or vy < 0.04 or (not is_inf(vprev) and vprev - vy > 0.05):
					break
				vprev = vy
				vdepth += 0.1
			rec.visual_sidewalk_depth_from_marker_m = snappedf(vdepth, 0.1)
			if absf(vdepth - depth) > 0.3:
				_find("curb_collision_mismatch", "S2", "confirmed",
					"The visible curb is %.1f m from the entrance marker but the collision curb is %.1f m: the player steps down where the sidewalk is still drawn (or walks on drawn roadbed)." % [vdepth, depth], rec)
			rec.sidewalk_depth_from_marker_m = snappedf(depth, 0.1)
			# Same walk against the *source* sidewalk polygons.
			var sdepth := 0.0
			while sdepth < 8.0:
				var q3 := p + out * (sdepth + 0.1)
				var inside := false
				for poly in sidewalks:
					if Geometry2D.is_point_in_polygon(Vector2(q3.x, q3.z), poly):
						inside = true
						break
				if not inside:
					break
				sdepth += 0.1
			rec.source_sidewalk_depth_from_marker_m = snappedf(sdepth, 0.1)
			if sdepth - depth > 0.3:
				_find("curb_closer_than_survey", "S3", "confirmed",
					"Walkable sidewalk in front of the entrance ends %.1f m from the marker at runtime, but the source sidewalk polygon extends %.1f m: the runtime curb sits %.1f m closer to the door than the survey." % [depth, sdepth, sdepth - depth], rec)
			elif depth < 1.5:
				_find("entrance_narrow_sidewalk", "S3", "candidate",
					"Only %.1f m of sidewalk between the entrance marker and the curb (source agrees); the player is on the roadbed after %.1f m." % [depth, depth], rec)
		# 5) ground
		var g := _ray(p + Vector3(0, 1, 0), p - Vector3(0, 1, 0), WORLD)
		rec.ground_y = snappedf(float(g.position.y), 0.001) if not g.is_empty() else null
		if rec.capsule_overlaps > 0:
			_find("entrance_blocked", "S1", "confirmed", "A player capsule on the entrance marker overlaps collision.", rec)
		if approach_free < 0.999:
			_find("entrance_approach_obstructed", "S2", "confirmed",
				"Collision obstructs the 2.5 m approach to the entrance at %.0f%% of the path." % (approach_free * 100.0), rec)
		if g.is_empty() or absf(float(g.position.y) - p.y) > 0.1:
			_find("entrance_off_ground", "S1", "confirmed", "No ground within 0.1 m of the entrance marker.", rec)
		rows[id] = rec
	stats["entrances"] = rows


func _audit_marker_orientation() -> void:
	var reg: Variant = _json(GEO + "LOCATION_REGISTER.json")
	var rows := {}
	for l in reg.locations:
		if l.get("entrance_facing") == null:
			continue
		var m := w.get_node_or_null("Entrances/" + str(l.business_id)) as Node3D
		if m == null:
			continue
		var f := Vector3(float(l.entrance_facing[0]), 0, float(l.entrance_facing[2])).normalized()
		var b := m.global_transform.basis
		var best := 180.0
		var axis := ""
		for pair in [["+X", b.x], ["-X", -b.x], ["+Z", b.z], ["-Z", -b.z]]:
			var ang := rad_to_deg((pair[1] as Vector3).angle_to(f))
			if ang < best:
				best = ang
				axis = pair[0]
		rows[str(l.business_id)] = {"closest_axis": axis, "angle_deg": snappedf(best, 0.01), "marker_yaw_deg": snappedf(rad_to_deg(b.get_euler().y), 0.01),
			"register_facing_yaw_deg": snappedf(rad_to_deg(atan2(-f.x, -f.z)), 0.01)}
	var bad := rows.keys().filter(func(k): return rows[k].angle_deg > 5.0)
	if not bad.is_empty():
		_find("entrance_marker_yaw_mismatch", "S3", "confirmed",
			"No axis of these entrance markers points along LOCATION_REGISTER.entrance_facing; marker yaw is the register yaw with its sign flipped. Gameplay currently uses marker position only, so this is latent, but any door-facing use (camera, spawn-out, interior portal) would face the wrong way.",
			{"markers": bad, "detail": rows})
	stats["marker_orientation"] = rows


# ------------------------------------------------------------------ output
func _find(check: String, severity: String, classification: String, summary: String, where: Dictionary) -> void:
	findings.append({"check": check, "severity": severity, "classification": classification, "summary": summary, "where": where})


func _finish(world_path: String) -> void:
	# Stable ids: sort by check, then by a canonical location string.
	findings.sort_custom(func(a, b): return (a.check + JSON.stringify(a.where)) < (b.check + JSON.stringify(b.where)))
	var counters := {}
	for f in findings:
		counters[f.check] = int(counters.get(f.check, 0)) + 1
		f.id = "%s-%03d" % [f.check, counters[f.check]]
	var accepted := {}
	var acc_doc: Variant = _json(str(args.get("accepted", "res://tests/world/m05/accepted_findings.json")))
	if acc_doc is Dictionary:
		for a in acc_doc.get("accepted", []):
			accepted[str(a.get("check", "")) + "|" + JSON.stringify(a.get("where_match", {}))] = a
	var fail_on: PackedStringArray = str(args.get("fail-on", "")).split(",", false)
	var blocking: Array = []
	for f in findings:
		f.accepted = false
		for key in accepted:
			var parts: PackedStringArray = key.split("|", true, 1)
			if parts[0] == f.check and _matches(f.where, JSON.parse_string(parts[1])):
				f.accepted = true
				f.accepted_reason = accepted[key].get("reason", "")
		if fail_on.has(f.severity) and not f.accepted:
			blocking.append(f.id)
	var by_sev := {}
	var by_check := {}
	for f in findings:
		by_sev[f.severity] = int(by_sev.get(f.severity, 0)) + 1
		by_check[f.check] = int(by_check.get(f.check, 0)) + 1
	var doc := {"tool": "tests/world/m05/world_audit.gd", "engine": Engine.get_version_info().string, "world": world_path,
		"display_server": DisplayServer.get_name(), "adapter": RenderingServer.get_video_adapter_name(),
		"pilot_radius_m": radius, "pilot_buildings": _pilot_buildings(), "summary": {"by_severity": by_sev, "by_check": by_check, "total": findings.size()},
		"fail_on": Array(fail_on), "blocking": blocking, "stats": stats, "findings": findings}
	var out := str(args.get("out", "user://m05_audit.json"))
	DirAccess.make_dir_recursive_absolute(out.get_base_dir())
	var f := FileAccess.open(out, FileAccess.WRITE)
	f.store_string(JSON.stringify(doc, "  ") + "\n")
	f.close()
	print("[audit] %d findings %s; blocking %d -> %s" % [findings.size(), str(by_sev), blocking.size(), out])
	quit(4 if not blocking.is_empty() else 0)


func _matches(where: Dictionary, pattern: Variant) -> bool:
	if not pattern is Dictionary:
		return false
	for k in pattern:
		if not where.has(k) or JSON.stringify(where[k]) != JSON.stringify(pattern[k]):
			return false
	return true


func _local_aabb(n: Node3D) -> AABB:
	var inv := n.global_transform.affine_inverse()
	var box := AABB()
	var have := false
	for v in n.find_children("*", "VisualInstance3D", true, false):
		var vi := v as VisualInstance3D
		var a := (inv * vi.global_transform) * vi.get_aabb()
		box = a if not have else box.merge(a)
		have = true
	return box


func _signed_area(poly: PackedVector2Array) -> float:
	var s := 0.0
	for i in poly.size():
		var a := poly[i]
		var b := poly[(i + 1) % poly.size()]
		s += a.x * b.y - b.x * a.y
	return s / 2.0


func _json(path: String) -> Variant:
	if not FileAccess.file_exists(path):
		return null
	return JSON.parse_string(FileAccess.get_file_as_string(path))


func _arr(v: Vector3) -> Array:
	return [v.x, v.y, v.z]


func _fatal(msg: String) -> void:
	printerr("[audit] ERROR ", msg)
	quit(2)
