class_name Inventory
extends RefCounted
## Stable item IDs -> nonnegative integer quantities. Every mutation is a
## transaction: `apply(changes)` validates all deltas first and either
## applies all of them or none. Unknown items, non-integer or zero deltas,
## insufficient stock and stack overflow are rejected with `last_error` set.

signal changed(item_id: String, count: int)

var _known: Dictionary  ## item_id -> max_stack
var _counts: Dictionary = {}
var last_error: String = ""


func _init(known_items: Dictionary = {}) -> void:
	_known = {}
	for id in known_items:
		_known[id] = int(known_items[id].get("max_stack", 99)) if known_items[id] is Dictionary else 99


func count(item_id: String) -> int:
	return _counts.get(item_id, 0)


func has(item_id: String, qty: int = 1) -> bool:
	return count(item_id) >= qty


func is_known(item_id: String) -> bool:
	return _known.has(item_id)


func add(item_id: String, qty: int = 1) -> bool:
	return apply({item_id: qty})


func remove(item_id: String, qty: int = 1) -> bool:
	return apply({item_id: -qty})


## Validates all deltas, then commits atomically. Returns false and changes
## nothing if any delta is invalid.
func can_apply(changes: Dictionary) -> bool:
	last_error = ""
	if changes.is_empty():
		last_error = "empty transaction"
		return false
	for id in changes:
		var d: Variant = changes[id]
		if not d is int or d == 0:
			last_error = "delta for '%s' must be a nonzero integer" % id
			return false
		if not _known.has(id):
			last_error = "unknown item '%s'" % id
			return false
		var after: int = count(id) + d
		if after < 0:
			last_error = "insufficient '%s': have %d, need %d" % [id, count(id), -d]
			return false
		if after > _known[id]:
			last_error = "'%s' would exceed max stack %d" % [id, _known[id]]
			return false
	return true


func apply(changes: Dictionary) -> bool:
	if not can_apply(changes):
		return false
	for id in changes:
		var after: int = count(id) + int(changes[id])
		if after == 0:
			_counts.erase(id)
		else:
			_counts[id] = after
		changed.emit(id, after)
	return true


func to_dict() -> Dictionary:
	return _counts.duplicate()


## Replaces contents from an already-validated snapshot. No per-item signals.
func _replace(counts: Dictionary) -> void:
	_counts = {}
	for id in counts:
		if int(counts[id]) > 0:
			_counts[id] = int(counts[id])


func max_stack(item_id: String) -> int:
	return _known.get(item_id, 0)
