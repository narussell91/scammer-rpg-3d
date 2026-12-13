class_name WardrobeAttachments
extends Node3D
## Slot contract for future wardrobe items. Attached to the existing
## `VisualRoot/Attachments` node of player.tscn. Wardrobe *content*,
## inventory linkage, style scoring and UI are deferred. This only defines
## where and how an item node is mounted.
##
## Slots (stable IDs): headwear, top, pants, shoes.
## Mount point for slot `s` = child node named `s.capitalize()` (Headwear,
## Top, Pants, Shoes). Today these are Marker3D placeholders. On the shared
## skeleton they become BoneAttachment3D nodes with the SAME names, so no
## caller changes (see docs/game/m03/CHARACTER_WARDROBE.md).
##
## Item node contract: a Node3D whose origin is the mount point and whose
## forward is -Z. Optional metadata `wardrobe_slot` (must match the slot)
## and `style_tags` (PackedStringArray, informational only, never priced).

signal equipped(slot: String, item: Node3D)
signal unequipped(slot: String, item: Node3D)

const SLOTS: PackedStringArray = ["headwear", "top", "pants", "shoes"]

var _equipped: Dictionary = {}  ## slot -> Node3D
var last_error: String = ""


static func is_slot(slot: String) -> bool:
	return slot in SLOTS


func get_mount(slot: String) -> Node3D:
	if not is_slot(slot):
		return null
	return get_node_or_null(NodePath(slot.capitalize())) as Node3D


## Slots that have no mount node (empty = contract satisfied).
func missing_mounts() -> PackedStringArray:
	var out: PackedStringArray = []
	for s in SLOTS:
		if get_mount(s) == null:
			out.append(s)
	return out


## Mounts `item` in `slot`. If something is already there, it is detached
## and returned via `unequipped`, and the caller owns it. Returns true on success.
func equip(slot: String, item: Node3D) -> bool:
	last_error = ""
	if not is_slot(slot):
		last_error = "unknown slot '%s'" % slot
		return false
	if item == null:
		last_error = "item is null"
		return false
	if item.has_meta(&"wardrobe_slot") and str(item.get_meta(&"wardrobe_slot")) != slot:
		last_error = "item is for slot '%s', not '%s'" % [item.get_meta(&"wardrobe_slot"), slot]
		return false
	var mount := get_mount(slot)
	if mount == null:
		last_error = "no mount node for '%s'" % slot
		return false
	unequip(slot)
	if item.get_parent():
		item.get_parent().remove_child(item)
	mount.add_child(item)
	item.transform = Transform3D.IDENTITY
	_equipped[slot] = item
	equipped.emit(slot, item)
	return true


## Detaches and returns the item in `slot` (caller owns it), or null.
func unequip(slot: String) -> Node3D:
	var item: Node3D = _equipped.get(slot)
	if item == null or not is_instance_valid(item):
		_equipped.erase(slot)
		return null
	_equipped.erase(slot)
	if item.get_parent():
		item.get_parent().remove_child(item)
	unequipped.emit(slot, item)
	return item


func get_equipped(slot: String) -> Node3D:
	var item: Node3D = _equipped.get(slot)
	return item if is_instance_valid(item) else null
