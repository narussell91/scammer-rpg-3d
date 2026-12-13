class_name AnimationAdapter
extends Node
## Optional bridge between Player locomotion and a future rigged model.
## It searches VisualRoot for an AnimationPlayer and maps a locomotion state
## (idle / walk / run) to clip names. It degrades gracefully: with no
## AnimationPlayer, or missing clips, it only tracks `current_state` and
## plays nothing. Missing clips fall back run → walk → idle, and it never
## errors.

## Locomotion state -> clip name in the model's AnimationPlayer.
@export var clips: Dictionary = {"idle": "idle", "walk": "walk", "run": "run"}
@export var walk_threshold_mps: float = 0.2
@export var run_threshold_mps: float = 4.0
@export var blend_s: float = 0.15

var current_state: String = "idle"
## Clip actually playing, or "" when none is available.
var current_clip: String = ""
var anim_player: AnimationPlayer
var _player: Player


func _ready() -> void:
	_player = get_parent() as Player
	refresh()


## Re-scan for an AnimationPlayer (call after swapping the visual model).
func refresh() -> void:
	anim_player = null
	current_clip = ""
	if _player == null:
		return
	var found := _player.get_node(^"VisualRoot").find_children("*", "AnimationPlayer", true, false)
	if not found.is_empty():
		anim_player = found[0] as AnimationPlayer


func _physics_process(_delta: float) -> void:
	if _player == null:
		return
	var speed := _player.get_horizontal_speed()
	var s := "idle"
	if speed >= run_threshold_mps:
		s = "run"
	elif speed >= walk_threshold_mps:
		s = "walk"
	set_state(s)


func set_state(s: String) -> void:
	current_state = s
	if anim_player == null:
		return
	var clip := resolve_clip(s)
	if clip.is_empty() or clip == current_clip:
		return
	current_clip = clip
	anim_player.play(clip, blend_s)


## Best available clip for a state, or "" if none exists.
func resolve_clip(s: String) -> String:
	if anim_player == null:
		return ""
	var chain := {"run": ["run", "walk", "idle"], "walk": ["walk", "idle"], "idle": ["idle"]}
	for candidate in chain.get(s, ["idle"]):
		var name := str(clips.get(candidate, candidate))
		if anim_player.has_animation(name):
			return name
	return ""
