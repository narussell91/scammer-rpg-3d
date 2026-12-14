extends SceneTree
## One-off generator: freezes the M03 screenshot poses into explicit numbers.
## Replicates the pose derivations of tests/integration/capture_baseline.gd
## (I0 set) and tests/integration/capture_integration.gd (integrated set) at
## the baseline commit, reading the same world data files. The output manifest
## never reads world data again, so later world revisions are captured from
## identical cameras.
##   godot --headless --path . -s res://tests/visual/tools/freeze_poses.gd -- --out=tests/visual/poses/m03_poses.json --commit=<sha>

var out_path := "tests/visual/poses/m03_poses.json"
var commit := "unknown"


func _initialize() -> void:
	for a in OS.get_cmdline_user_args():
		if a.begins_with("--out="):
			out_path = a.substr(6)
		elif a.begins_with("--commit="):
			commit = a.substr(9)
	var poses: Array = []
	var I0 := "res://docs/integration/m03/baseline/screenshots/%s_godot.png"
	var INT := "res://docs/integration/m03/screenshots/%s_godot.png"
	# ---- shared street views (identical parameters in both M03 scripts)
	var shared := [
		["01_overhead", Vector3(0, 220, 0), Vector3(0, 0, 0), Vector3(0, 0, -1), 220.0, 55.0],
		["02_orchard_north", Vector3(5.8, 1.65, -18.0), Vector3(-8, 2.5, 22), Vector3.UP, 0.0, 55.0],
		["03_orchard_south", Vector3(-8, 1.65, 28), Vector3(-16, 3, 4), Vector3.UP, 0.0, 55.0],
		["04_broome_east", Vector3(12, 1.65, 6), Vector3(-18, 3, 0), Vector3.UP, 0.0, 55.0],
		["05_broome_west", Vector3(-22, 1.65, -8), Vector3(-4, 3, 2), Vector3.UP, 0.0, 55.0],
		["06_corner", Vector3(-4, 2.2, 8), Vector3(-20, 6, 12), Vector3.UP, 0.0, 55.0],
	]
	for v in shared:
		poses.append(_art(v[0], v[1], v[2], v[3], v[4], v[5], {"m03_i0": I0 % v[0], "m03_integrated": INT % v[0]}))
	# Boundary: same parameters, named 16_boundary in I0 and 15_boundary in the integrated set.
	poses.append(_art("boundary", Vector3(96.0, 1.65, 94.0), Vector3(104.0, 0.8, 108.0), Vector3.UP, 0.0, 55.0,
		{"m03_i0": I0 % "16_boundary", "m03_integrated": INT % "15_boundary"}))
	# ---- I0-only views
	var furniture := Vector3(-8.0, 0.15, 4.0)
	var placement: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://world/buildings/generated/m02/PLACEMENT.json"))
	if typeof(placement) == TYPE_DICTIONARY:
		for prop in placement.get("props", []):
			if String(prop.get("asset_id", "")) == "bench" or String(prop.get("asset_id", "")) == "streetlight":
				var at: Array = prop["position_xyz"]
				furniture = Vector3(float(at[0]), float(at[1]), float(at[2]))
				if String(prop.get("asset_id", "")) == "bench":
					break
	var i0_only := [
		["07_lukes", Vector3(-13.3, 1.7, -7.3), Vector3(-16.6, 2.4, 1.0), 55.0],
		["08_orchard_shops", Vector3(-6.5, 1.7, 14.0), Vector3(-16.0, 2.2, 12.0), 55.0],
		["09_sunday_kallmeyer", Vector3(-4.0, 1.7, 6.0), Vector3(-14.0, 3.0, 28.0), 60.0],
		["11_windows", Vector3(-12.5, 4.5, -2.0), Vector3(-17.5, 6.5, 2.5), 40.0],
		["12_oblique", Vector3(-2, 16, 18), Vector3(-22, 8, 8), 55.0],
		["13_furniture", furniture + Vector3(2.4, 1.5, 1.6), furniture + Vector3(0, 0.8, 0), 45.0],
		["15_seam", Vector3(62.0, 1.65, -27.0), Vector3(68.5, 0.15, -33.5), 55.0],
	]
	for v in i0_only:
		var pose := _art(v[0], v[1], v[2], Vector3.UP, 0.0, v[3], {"m03_i0": I0 % v[0]})
		if v[0] == "07_lukes":
			# capture_baseline.gd shows an orange 0.28 x 1.8 m capsule scale figure here.
			pose["scale_figure"] = {"position": [-16.6, 0.9, 1.0], "radius": 0.28, "height": 1.8, "color": [0.85, 0.45, 0.2]}
		poses.append(pose)
	# ---- integrated-only views derived from storefront slots and urban placement
	var slots: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://world/buildings/generated/m02/STOREFRONT_SLOTS.json"))
	for slot in slots.get("slots", []):
		var id := String(slot["business_id"])
		var anchor: Array = slot["anchor_xyz"]
		var yaw := float(slot["yaw_y"])
		var origin := Vector3(float(anchor[0]), float(anchor[1]), float(anchor[2]))
		var forward := Vector3(sin(yaw), 0.0, cos(yaw))
		var side := Vector3(cos(yaw), 0.0, -sin(yaw))
		var look := origin + Vector3(0, 1.8, 0)
		var fid := "shop_%s_front" % id
		var oid := "shop_%s_oblique" % id
		poses.append(_art(fid, origin + forward * 8.0 + Vector3(0, 1.6, 0), look, Vector3.UP, 0.0, 42.0, {"m03_integrated": INT % fid}))
		poses.append(_art(oid, origin + forward * 7.0 + side * 4.5 + Vector3(0, 1.7, 0), look, Vector3.UP, 0.0, 42.0, {"m03_integrated": INT % oid}))
	var urban: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://world/buildings/generated/m03/URBAN_PLACEMENT.json"))
	for row in urban.get("instances", []):
		var asset := String(row["asset_id"])
		if asset not in ["orchard_broome_sign", "intercom_6", "sedan", "street_tree_a", "trash_bag_cluster"]:
			continue
		var at: Array = row["position_xyz"]
		var p := Vector3(float(at[0]), float(at[1]), float(at[2]))
		var yaw := float(row["rotation_y"])
		var forward := Vector3(sin(yaw), 0.0, cos(yaw))
		var look_y := 2.8 if asset == "orchard_broome_sign" else (1.2 if asset != "intercom_6" else 1.35)
		var dist := 6.5 if asset == "orchard_broome_sign" else (2.4 if asset == "intercom_6" else 4.5)
		var pid := "prop_%s" % asset
		poses.append(_art(pid, p + forward * dist + Vector3(0, 1.55, 0), p + Vector3(0, look_y, 0), Vector3.UP, 0.0, 40.0, {"m03_integrated": INT % pid}))
	for row in urban.get("decals", []):
		if String(row.get("mount", "")) != "wall":
			continue
		var at: Array = row["position_xyz"]
		var n: Array = row["normal_xyz"]
		var p := Vector3(float(at[0]), float(at[1]), float(at[2]))
		var normal := Vector3(float(n[0]), 0.0, float(n[2])).normalized()
		var did := "decal_%s" % String(row["asset_id"])
		poses.append(_art(did, p + normal * 2.2 + Vector3(0, 0.2, 0), p, Vector3.UP, 0.0, 35.0, {"m03_integrated": INT % did}))
		break
	# ---- third-person player view (frozen spawn transform; the world's
	# PlayerSpawn may move in later revisions, the pose must not).
	var world := (load("res://world/lower_east_side/broome_orchard.tscn") as PackedScene).instantiate() as Node3D
	var spawn := (world.get_node("PlayerSpawn") as Node3D).transform
	world.free()
	poses.append({
		"id": "10_spawn_player", "kind": "third_person",
		"player_position": [spawn.origin.x, spawn.origin.y, spawn.origin.z],
		"player_basis_z": [spawn.basis.z.x, spawn.basis.z.y, spawn.basis.z.z],
		"camera": "default (CameraController defaults at spawn, settled 20 physics frames)",
		"reference_images": {"m03_integrated": INT % "10_spawn_player", "m03_i0": I0 % "10_spawn_player"},
		"reference_note": "I0 and integrated captured the same default player camera at that commit's PlayerSpawn.",
	})
	poses.append({
		"id": "14_wide_player", "kind": "third_person",
		"player_position": [spawn.origin.x, spawn.origin.y, spawn.origin.z],
		"player_basis_z": [spawn.basis.z.x, spawn.basis.z.y, spawn.basis.z.z],
		"camera": "distance 8 m, pitch -12 deg (capture_baseline.gd)",
		"camera_distance_m": 8.0, "camera_pitch_deg": -12.0,
		"reference_images": {"m03_i0": I0 % "14_wide_player"},
	})
	poses.append({
		"id": "ui_hud_spawn", "kind": "ui",
		"player_position": [spawn.origin.x, spawn.origin.y, spawn.origin.z],
		"player_basis_z": [spawn.basis.z.x, spawn.basis.z.y, spawn.basis.z.z],
		"camera": "default; game/main.tscn with debug HUD, status panel; isolated save; no reference image",
		"reference_images": {},
	})
	var doc := {
		"schema": "m04_pose_manifest/1",
		"generated_by": "tests/visual/tools/freeze_poses.gd",
		"source_commit": commit,
		"resolution": [1280, 720],
		"renderer": "gl_compatibility",
		"world": "res://world/lower_east_side/broome_orchard.tscn",
		"defaults": {"near": 0.05, "far": 4000.0, "warmup_frames": 40, "settle_frames": 6},
		"note": "Poses frozen from the M03 capture scripts. Reference images were captured on macOS/Metal by the integration agent; a Linux/llvmpipe capture of the same pose is NOT pixel-comparable to them (different GPU/driver). Compare like with like.",
		"poses": poses,
	}
	var f := FileAccess.open(out_path, FileAccess.WRITE)
	f.store_string(JSON.stringify(doc, "  ", false))
	f.close()
	print("FROZE %d poses -> %s" % [poses.size(), out_path])
	quit(0)


func _art(id: String, pos: Vector3, look: Vector3, up: Vector3, ortho: float, fov: float, refs: Dictionary) -> Dictionary:
	return {
		"id": id, "kind": "art",
		"projection": "ortho" if ortho > 0.0 else "perspective",
		"ortho_size": ortho, "fov": fov,
		"position": [pos.x, pos.y, pos.z], "look_at": [look.x, look.y, look.z], "up": [up.x, up.y, up.z],
		"reference_images": refs,
	}
