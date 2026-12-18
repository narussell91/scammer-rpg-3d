extends RefCounted

## Optional business-storefront placement.
## A missing manifest or a bad row keeps the generic facade interval.
## This script does not author business meshes. ChatGPT owns those paths.

const DEFAULT_MANIFEST := "res://assets/models/businesses/MANIFEST.json"
const SLOTS_PATH := "res://world/buildings/generated/m02/STOREFRONT_SLOTS.json"

const SOURCE_STATES: Array[String] = ["reference_verified", "provisional"]
const VERIFY_STATES: Array[String] = ["generated", "runtime_validated", "owner_approved"]


static func apply(facades: Node, manifest_path: String = DEFAULT_MANIFEST, skip_ids: Dictionary = {}) -> void:
	if facades == null:
		push_warning("[M03] storefront adapter has no facade root")
		return
	if not FileAccess.file_exists(manifest_path):
		push_warning("[M03] business manifest missing at %s; generic storefronts kept" % manifest_path)
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(manifest_path))
	if typeof(parsed) != TYPE_DICTIONARY or not (parsed as Dictionary).has("assets"):
		push_warning("[M03] business manifest at %s is not the shared object; generic storefronts kept" % manifest_path)
		return
	var slots := _slots()
	var assets: Array = (parsed as Dictionary).get("assets", [])
	for row in assets:
		if typeof(row) != TYPE_DICTIONARY:
			push_warning("[M03] business manifest row is not an object; row skipped")
			continue
		var item: Dictionary = row
		var business_id := String(item.get("business_id", ""))
		var reason := _invalid(item)
		if reason != "":
			push_warning("[M03] business asset '%s' skipped: %s. Generic facade kept." % [business_id, reason])
			continue
		if not slots.has(business_id):
			push_warning("[M03] business asset '%s' has no surveyed storefront interval; generic facade kept" % business_id)
			continue
		if skip_ids.has(business_id) or skip_ids.has("storefront_" + business_id):
			continue
		var interval := facades.find_child("storefront_" + business_id, true, false)
		if interval == null:
			push_warning("[M03] business asset '%s' interval node is missing; asset not placed" % business_id)
			continue
		var packed := load(String(item["path"])) as PackedScene
		if packed == null:
			push_warning("[M03] business asset '%s' at %s did not import; generic facade kept" % [business_id, item["path"]])
			continue
		var placed := packed.instantiate()
		placed.name = "BusinessAsset_" + business_id
		var slot: Dictionary = slots[business_id]
		var anchor: Array = slot["anchor_xyz"]
		var yaw := float(slot["yaw_y"])
		placed.transform = Transform3D(Basis(Vector3.UP, yaw), Vector3(float(anchor[0]), float(anchor[1]), float(anchor[2])))
		# Hide the generic interval only after the replacement is parented,
		# so a failed instance cannot leave a hole with nothing in front of it.
		facades.add_child(placed)
		interval.visible = false


static func _slots() -> Dictionary:
	var found := {}
	if not FileAccess.file_exists(SLOTS_PATH):
		push_warning("[M03] storefront slot file missing at %s" % SLOTS_PATH)
		return found
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(SLOTS_PATH))
	if typeof(parsed) != TYPE_DICTIONARY:
		return found
	for slot in (parsed as Dictionary).get("slots", []):
		if typeof(slot) == TYPE_DICTIONARY and slot.has("business_id"):
			found[String(slot["business_id"])] = slot
	return found


static func _invalid(item: Dictionary) -> String:
	var business_id := String(item.get("business_id", ""))
	if business_id == "":
		return "business_id is empty"
	var path := String(item.get("path", ""))
	if not path.begins_with("res://"):
		return "path must be a res:// path"
	# Exported packs keep the imported scene and a .remap, not the source GLB.
	# FileAccess.file_exists is false there even when load() succeeds.
	if not ResourceLoader.exists(path):
		return "file missing at " + path
	for key in ["width_m", "height_m", "depth_m"]:
		var value: Variant = item.get(key, null)
		if typeof(value) != TYPE_FLOAT and typeof(value) != TYPE_INT:
			return key + " is not a number"
		if float(value) <= 0.0 or float(value) > 40.0:
			return key + " is outside 0–40 m"
	if String(item.get("anchor", "")) != "frontage_midpoint_ground":
		return "anchor must be frontage_midpoint_ground"
	if String(item.get("front", "")) != "+Z":
		return "front must be +Z"
	if not SOURCE_STATES.has(String(item.get("source_status", ""))):
		return "source_status is not reference_verified or provisional"
	if typeof(item.get("source_refs", null)) != TYPE_ARRAY:
		return "source_refs must be an array"
	if not VERIFY_STATES.has(String(item.get("verification_status", ""))):
		return "verification_status is not a known state"
	var triangles: Variant = item.get("triangle_count", null)
	if triangles != null and typeof(triangles) != TYPE_FLOAT and typeof(triangles) != TYPE_INT:
		return "triangle_count must be an integer or null"
	return ""
