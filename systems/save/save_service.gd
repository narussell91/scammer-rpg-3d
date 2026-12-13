class_name SaveService
extends RefCounted
## Versioned JSON persistence under user:// only.
##
## Document: {"format": "scammer_rpg_ii_save", "version": 1, "state": {...}}
##   state = GameState.to_snapshot(): cash, inventory, reputation, quests,
##   employment, trial_tasks_done. No timestamps, paths or personal data.
##
## Writes are atomic: the document goes to `<path>.tmp`, is read back and
## parsed, then renamed over `<path>`. A crash mid-write leaves the previous
## save intact. Reads validate format, version, types, ranges, known IDs and
## cross-field consistency (GameState.apply_snapshot). Any failure returns an
## error and never partially applies state.

const FORMAT := "scammer_rpg_ii_save"
const VERSION := 1
const DEFAULT_PATH := "user://saves/savegame_v1.json"
const MAX_BYTES := 65536


static func is_allowed_path(path: String) -> bool:
	return path.begins_with("user://") and not path.contains("..") and path.get_extension() == "json"


static func build_document(state: GameState) -> Dictionary:
	return {"format": FORMAT, "version": VERSION, "state": state.to_snapshot()}


## Returns "" on success or an error message.
static func save(state: GameState, path: String = DEFAULT_PATH) -> String:
	if not is_allowed_path(path):
		return "save path must be a user://….json path (got '%s')" % path
	var dir_path := path.get_base_dir()
	if not DirAccess.dir_exists_absolute(dir_path):
		var mk := DirAccess.make_dir_recursive_absolute(dir_path)
		if mk != OK:
			return "cannot create save folder (%s)" % error_string(mk)
	var text := JSON.stringify(build_document(state), "  ", true)
	var tmp := path + ".tmp"
	var f := FileAccess.open(tmp, FileAccess.WRITE)
	if f == null:
		return "cannot open temp file (%s)" % error_string(FileAccess.get_open_error())
	f.store_string(text)
	f.flush()
	var werr := f.get_error()
	f.close()
	if werr != OK:
		DirAccess.remove_absolute(tmp)
		return "write failed (%s)" % error_string(werr)
	# Verify what actually landed on disk before replacing the old save.
	if FileAccess.get_file_as_string(tmp) != text:
		DirAccess.remove_absolute(tmp)
		return "temp file verification failed"
	return _replace(tmp, path)


static func _replace(tmp: String, path: String) -> String:
	var dir := DirAccess.open(path.get_base_dir())
	if dir == null:
		return "cannot open save folder"
	var err := dir.rename(tmp.get_file(), path.get_file())
	if err == OK:
		return ""
	# Fallback for platforms where rename does not replace an existing file:
	# move the old save aside, rename, then drop the backup.
	var bak := path.get_file() + ".bak"
	if dir.file_exists(path.get_file()):
		if dir.file_exists(bak):
			dir.remove(bak)
		if dir.rename(path.get_file(), bak) != OK:
			dir.remove(tmp.get_file())
			return "cannot replace existing save (%s)" % error_string(err)
	err = dir.rename(tmp.get_file(), path.get_file())
	if err != OK:
		dir.rename(bak, path.get_file())  # restore previous save
		dir.remove(tmp.get_file())
		return "cannot move temp save into place (%s)" % error_string(err)
	dir.remove(bak)
	return ""


## Reads and validates a save document. Returns
## {"ok": bool, "missing": bool, "error": String, "snapshot": Dictionary}.
static func read(path: String = DEFAULT_PATH) -> Dictionary:
	var out := {"ok": false, "missing": false, "error": "", "snapshot": {}}
	if not is_allowed_path(path):
		out.error = "save path must be a user://….json path"
		return out
	if not FileAccess.file_exists(path):
		out.missing = true
		out.error = "no save file"
		return out
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		out.error = "cannot open save (%s)" % error_string(FileAccess.get_open_error())
		return out
	if f.get_length() > MAX_BYTES:
		out.error = "save file too large"
		return out
	var text := f.get_as_text()
	f.close()
	var json := JSON.new()
	if json.parse(text) != OK:
		out.error = "malformed JSON (line %d: %s)" % [json.get_error_line(), json.get_error_message()]
		return out
	var doc: Variant = json.data
	if not doc is Dictionary:
		out.error = "save root must be an object"
		return out
	if doc.get("format") != FORMAT:
		out.error = "not a Scammer RPG II save"
		return out
	if not GameState._is_integral(doc.get("version")):
		out.error = "missing or non-integer version"
		return out
	var v := int(doc.version)
	if v > VERSION:
		out.error = "save version %d is newer than supported version %d" % [v, VERSION]
		return out
	if v < 1:
		out.error = "unsupported save version %d" % v
		return out
	# Future: migrate older versions here, one step at a time.
	if not doc.get("state") is Dictionary:
		out.error = "missing state"
		return out
	out.snapshot = doc.state
	out.ok = true
	return out


## Reads, validates and applies into `state`. The state is untouched on failure.
## Returns {"ok", "missing", "error"}.
static func load_into(state: GameState, path: String = DEFAULT_PATH) -> Dictionary:
	var r := read(path)
	if not r.ok:
		return {"ok": false, "missing": r.missing, "error": r.error}
	var err := state.apply_snapshot(r.snapshot)
	if not err.is_empty():
		return {"ok": false, "missing": false, "error": "invalid save: " + err}
	return {"ok": true, "missing": false, "error": ""}


## Moves an unreadable save aside (to `<path>.rejected`) so a later save
## cannot silently overwrite the player's only copy. Returns the new path or "".
static func quarantine(path: String) -> String:
	if not is_allowed_path(path) or not FileAccess.file_exists(path):
		return ""
	var dir := DirAccess.open(path.get_base_dir())
	if dir == null:
		return ""
	var target := path.get_file() + ".rejected"
	if dir.file_exists(target):
		dir.remove(target)
	return path + ".rejected" if dir.rename(path.get_file(), target) == OK else ""
