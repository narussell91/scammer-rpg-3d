class_name LesSchema
extends RefCounted
## Validates parsed JSON against the subset of JSON Schema 2020-12 that the LES
## contract uses, so Godot and Blender-side tools read one schema file.
## An unimplemented keyword is an error, never silently ignored.

const _ANNOTATIONS := ["$schema", "$id", "title", "description", "$defs"]
const _KEYWORDS := ["$ref", "type", "const", "enum", "pattern", "minLength", "minimum", "maximum",
	"exclusiveMinimum", "exclusiveMaximum", "minItems", "maxItems", "uniqueItems", "items",
	"properties", "required", "additionalProperties", "allOf", "if", "then"]

var root: Dictionary
var _regex := {}


func _init(schema: Dictionary) -> void:
	root = schema


static func from_file(path: String) -> LesSchema:
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	return LesSchema.new(parsed) if typeof(parsed) == TYPE_DICTIONARY else null


## Returns [{path, message}]. `pointer` picks a definition, e.g. "building".
func validate(value: Variant, definition: String = "") -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var schema: Dictionary = root if definition == "" else root["$defs"][definition]
	_check(value, schema, "", out)
	return out


func _check(v: Variant, s: Dictionary, path: String, out: Array[Dictionary]) -> void:
	for key in s:
		if not _KEYWORDS.has(key) and not _ANNOTATIONS.has(key):
			_fail(out, path, "schema keyword '%s' is not implemented" % key)
	if s.has("$ref"):
		_check(v, root["$defs"][String(s["$ref"]).trim_prefix("#/$defs/")], path, out)
	if s.has("type") and not _is_type(v, s["type"]):
		_fail(out, path, "must be %s, got %s" % [s["type"], JSON.stringify(v).left(60)])
		return
	if s.has("const") and not _equal(v, s["const"]):
		_fail(out, path, "must be %s, got %s" % [JSON.stringify(s["const"]), JSON.stringify(v).left(60)])
	if s.has("enum") and not (s["enum"] as Array).any(func(o: Variant) -> bool: return _equal(v, o)):
		_fail(out, path, "must be one of %s, got %s" % [JSON.stringify(s["enum"]), JSON.stringify(v).left(60)])
	if v is String:
		_check_string(v, s, path, out)
	elif v is float or v is int:
		_check_number(v, s, path, out)
	elif v is Array:
		_check_array(v, s, path, out)
	elif v is Dictionary:
		_check_object(v, s, path, out)
	for sub in s.get("allOf", []):
		_check(v, sub, path, out)
	if s.has("if") and s.has("then"):
		var probe: Array[Dictionary] = []
		_check(v, s["if"], path, probe)
		if probe.is_empty():
			_check(v, s["then"], path, out)


func _check_string(v: String, s: Dictionary, path: String, out: Array[Dictionary]) -> void:
	if s.has("minLength") and v.length() < int(s["minLength"]):
		_fail(out, path, "must not be empty")
	if s.has("pattern"):
		var pattern: String = s["pattern"]
		if not _regex.has(pattern):
			_regex[pattern] = RegEx.create_from_string(pattern)
		if (_regex[pattern] as RegEx).search(v) == null:
			_fail(out, path, "'%s' does not match %s" % [v.left(80), pattern])


func _check_number(v: float, s: Dictionary, path: String, out: Array[Dictionary]) -> void:
	if s.has("minimum") and v < s["minimum"]:
		_fail(out, path, "%s is below the minimum %s" % [v, s["minimum"]])
	if s.has("maximum") and v > s["maximum"]:
		_fail(out, path, "%s is above the maximum %s" % [v, s["maximum"]])
	if s.has("exclusiveMinimum") and v <= s["exclusiveMinimum"]:
		_fail(out, path, "%s must be greater than %s" % [v, s["exclusiveMinimum"]])
	if s.has("exclusiveMaximum") and v >= s["exclusiveMaximum"]:
		_fail(out, path, "%s must be less than %s" % [v, s["exclusiveMaximum"]])


func _check_array(v: Array, s: Dictionary, path: String, out: Array[Dictionary]) -> void:
	if s.has("minItems") and v.size() < int(s["minItems"]):
		_fail(out, path, "needs at least %d items, has %d" % [s["minItems"], v.size()])
	if s.has("maxItems") and v.size() > int(s["maxItems"]):
		_fail(out, path, "allows at most %d items, has %d" % [s["maxItems"], v.size()])
	if s.get("uniqueItems", false):
		for i in v.size():
			if v.find(v[i]) != i:
				_fail(out, "%s/%d" % [path, i], "duplicates an earlier item")
	if s.has("items"):
		for i in v.size():
			_check(v[i], s["items"], "%s/%d" % [path, i], out)


func _check_object(v: Dictionary, s: Dictionary, path: String, out: Array[Dictionary]) -> void:
	var props: Dictionary = s.get("properties", {})
	for key in s.get("required", []):
		if not v.has(key):
			_fail(out, "%s/%s" % [path, key], "is required but missing")
	for key in v:
		if props.has(key):
			_check(v[key], props[key], "%s/%s" % [path, key], out)
		elif s.get("additionalProperties", true) is bool and not s.get("additionalProperties", true):
			_fail(out, "%s/%s" % [path, key], "is not part of the contract")


static func _equal(a: Variant, b: Variant) -> bool:
	if (a is float or a is int) and (b is float or b is int):
		return float(a) == float(b)
	return typeof(a) == typeof(b) and a == b


static func _is_type(v: Variant, type: String) -> bool:
	match type:
		"object": return v is Dictionary
		"array": return v is Array
		"string": return v is String
		"boolean": return v is bool
		"number": return v is float or v is int
		"integer": return v is int or (v is float and v == floorf(v))
	return false


static func _fail(out: Array[Dictionary], path: String, message: String) -> void:
	out.append({"path": path if path != "" else "/", "message": message})
