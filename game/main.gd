class_name Main
extends Node3D
## Application composition: instantiates a world scene, places the player at
## the world's PlayerSpawn marker, and binds business entrances.
##
## World substitution (no player changes needed):
##   - Integration: set `world_scene` on game/main.tscn to
##     res://world/lower_east_side/broome_orchard.tscn
##   - Command line: godot --path . -- --world=res://path/to/world.tscn

signal world_loaded(world: Node3D)
signal player_spawned(player: Player)
## Re-emitted from any BusinessEntrance in the loaded world.
signal entry_requested(business_id: String)

const WORLD_ARG_PREFIX := "--world="

@export var world_scene: PackedScene
@export var player_scene: PackedScene = preload("res://player/player.tscn")
## Path of the spawn Marker3D relative to the world root (contract: PlayerSpawn).
@export var spawn_node_path: NodePath = ^"PlayerSpawn"
## Optional: node under the world whose Marker3D children are entrance
## markers to convert with EntranceBinder. Empty = none.
@export var entrance_markers_path: NodePath

var world: Node3D
var player: Player
## Human-readable reason when startup could not complete; empty when OK.
var startup_error: String = ""
var last_entry_request: String = ""

@onready var hud: DebugHud = $DebugHud


func _ready() -> void:
	var scene := _resolve_world_scene()
	if scene == null:
		_fail("No world scene assigned (set Main.world_scene or pass --world=res://...).")
		return
	var instance := scene.instantiate()
	if not instance is Node3D:
		instance.free()
		_fail("World scene '%s' root must be Node3D." % scene.resource_path)
		return
	world = instance as Node3D
	add_child(world)
	world_loaded.emit(world)

	var spawn := world.get_node_or_null(spawn_node_path) as Marker3D
	if spawn == null:
		_fail("World '%s' has no Marker3D at '%s'. Player NOT spawned to avoid placing it inside geometry." % [scene.resource_path, spawn_node_path])
		return

	player = player_scene.instantiate() as Player
	add_child(player)
	player.place_at(spawn.global_transform)
	player.interaction.target_changed.connect(hud.show_target)
	player.camera_controller.mouse_capture_changed.connect(hud.show_mouse_capture)

	if not entrance_markers_path.is_empty():
		var markers := world.get_node_or_null(entrance_markers_path)
		# The fixture parents markers at EntranceMarkers. The surveyed world
		# parents them at Entrances. Either name binds; neither is renamed.
		if markers == null:
			markers = world.get_node_or_null(^"Entrances")
		if markers == null:
			markers = world.get_node_or_null(^"EntranceMarkers")
		if markers:
			EntranceBinder.bind_markers(markers)
		else:
			push_warning("[Main] entrance_markers_path '%s' not found in world; no marker entrances bound." % entrance_markers_path)
	_bind_entrances(world)
	player_spawned.emit(player)
	print("[Main] World '%s' loaded; player spawned at %s." % [scene.resource_path, spawn.global_position])


func _resolve_world_scene() -> PackedScene:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with(WORLD_ARG_PREFIX):
			var path := arg.substr(WORLD_ARG_PREFIX.length())
			var res := load(path) as PackedScene
			if res == null:
				push_error("[Main] --world path '%s' is not a loadable PackedScene." % path)
			return res
	return world_scene


func _bind_entrances(root: Node) -> void:
	for node in root.find_children("*", "BusinessEntrance", true, false):
		var entrance := node as BusinessEntrance
		if not entrance.entry_requested.is_connected(_on_entry_requested):
			entrance.entry_requested.connect(_on_entry_requested)


func _on_entry_requested(business_id: String) -> void:
	last_entry_request = business_id
	print("[Main] entry_requested(\"%s\") — interiors are not implemented in M01." % business_id)
	hud.show_event("Entry requested: %s (interiors not in M01)" % business_id)
	entry_requested.emit(business_id)


func _fail(message: String) -> void:
	startup_error = message
	push_error("[Main] " + message)
	hud.show_event("STARTUP ERROR: " + message)
