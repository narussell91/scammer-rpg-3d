class_name LesDiagnostics
extends RefCounted
## Ordered, structured findings from the LES building pipeline.
## Every entry says what is wrong, where, and what to do about it.

const ERROR := "error"
const WARNING := "warning"
const INFO := "info"

var entries: Array[Dictionary] = []


func add(severity: String, code: String, building_id: String, path: String, message: String, hint: String = "") -> void:
	entries.append({
		"severity": severity,
		"code": code,
		"building_id": building_id,
		"path": path,
		"message": message,
		"hint": hint,
	})


func error(code: String, building_id: String, path: String, message: String, hint: String = "") -> void:
	add(ERROR, code, building_id, path, message, hint)


func warn(code: String, building_id: String, path: String, message: String, hint: String = "") -> void:
	add(WARNING, code, building_id, path, message, hint)


func info(code: String, building_id: String, path: String, message: String, hint: String = "") -> void:
	add(INFO, code, building_id, path, message, hint)


func merge(other: LesDiagnostics) -> void:
	entries.append_array(other.entries)


func count(severity: String) -> int:
	return entries.filter(func(e: Dictionary) -> bool: return e["severity"] == severity).size()


func has_errors(building_id: String = "") -> bool:
	for entry in entries:
		if entry["severity"] == ERROR and (building_id == "" or entry["building_id"] == building_id):
			return true
	return false


func has_code(code: String) -> bool:
	for entry in entries:
		if entry["code"] == code:
			return true
	return false


func codes(severity: String = "") -> PackedStringArray:
	var found := PackedStringArray()
	for entry in entries:
		if (severity == "" or entry["severity"] == severity) and not found.has(entry["code"]):
			found.append(entry["code"])
	return found


static func format(entry: Dictionary) -> String:
	var line := "[LES] %s %s" % [String(entry["severity"]).to_upper(), entry["code"]]
	if entry["building_id"] != "":
		line += " " + entry["building_id"]
	if entry["path"] != "":
		line += " at " + entry["path"]
	line += ": " + entry["message"]
	if entry["hint"] != "":
		line += " -> " + entry["hint"]
	return line


## Errors and warnings go to the Godot debugger; info only prints when verbose.
func emit_to_log(verbose: bool) -> void:
	for entry in entries:
		match entry["severity"]:
			ERROR:
				push_error(format(entry))
			WARNING:
				push_warning(format(entry))
			_:
				if verbose:
					print(format(entry))
