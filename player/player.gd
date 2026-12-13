class_name Player
extends CharacterBody3D
## Reusable third-person character. Origin is at the feet.
## The body itself never rotates: VisualRoot turns to face movement and the
## CameraPivot owns view yaw, so camera and visual orientation stay separate.
## Movement is camera-relative and contains no geographic assumptions.

@export_group("Movement")
@export var walk_speed_mps: float = 3.0
@export var run_speed_mps: float = 5.5
@export var acceleration_mps2: float = 18.0
@export var deceleration_mps2: float = 24.0
## How fast the visual model turns toward the movement direction.
@export var rotation_speed_deg_s: float = 720.0

@export_group("Ground")
## Highest vertical lip (e.g. a curb) climbed without jumping.
@export var max_step_height_m: float = 0.2
@export var step_enabled: bool = true
## Minimum horizontal probe when stepping. Must exceed the distance the
## rounded capsule bottom needs to reach a walkable contact on the lip
## (about 0.05 m for a 0.32 m radius and 0.15 m curb).
@export var step_probe_distance_m: float = 0.1

@onready var visual_root: Node3D = $VisualRoot
@onready var camera_controller: CameraController = $CameraPivot
@onready var interaction: InteractionController = $InteractionArea

var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity", 9.8)
## Number of curb/step corrections applied; diagnostic only.
var steps_taken: int = 0
## False while a modal UI (dialogue) owns input. Movement input reads as
## zero, so the body decelerates normally and gravity still applies.
var input_enabled: bool = true


func _physics_process(delta: float) -> void:
	var input := _read_move_input()
	var direction := _camera_relative(input)
	var speed := run_speed_mps if input_enabled and Input.is_action_pressed(&"sprint") else walk_speed_mps
	var target := direction * speed

	var horizontal := Vector3(velocity.x, 0.0, velocity.z)
	var rate := acceleration_mps2 if target.length_squared() > 0.0 else deceleration_mps2
	horizontal = horizontal.move_toward(target, rate * delta)
	velocity.x = horizontal.x
	velocity.z = horizontal.z

	if not is_on_floor():
		velocity.y -= _gravity * delta

	var was_on_floor := is_on_floor()
	move_and_slide()

	if step_enabled and was_on_floor and direction != Vector3.ZERO and is_on_wall():
		_try_step_up(direction * maxf(horizontal.length() * delta, step_probe_distance_m))

	if direction != Vector3.ZERO:
		_face(direction, delta)


func _read_move_input() -> Vector2:
	if not input_enabled:
		return Vector2.ZERO
	# get_vector clamps the combined vector to length 1, so diagonals are
	# never faster than a single direction.
	return Input.get_vector(&"move_left", &"move_right", &"move_forward", &"move_backward")


func _camera_relative(input: Vector2) -> Vector3:
	if input == Vector2.ZERO:
		return Vector3.ZERO
	var forward := camera_controller.get_planar_forward()
	var right := camera_controller.get_planar_right()
	var dir := right * input.x - forward * input.y
	return dir.limit_length(1.0)


func _face(direction: Vector3, delta: float) -> void:
	var target_yaw := atan2(-direction.x, -direction.z)
	var y := visual_root.rotation.y
	var diff := wrapf(target_yaw - y, -PI, PI)
	var step := deg_to_rad(rotation_speed_deg_s) * delta
	visual_root.rotation.y = y + clampf(diff, -step, step)


## Climbs a low vertical lip (curb). Probes up, forward, then down with the
## real collision shape and only moves if a walkable surface is found.
func _try_step_up(motion: Vector3) -> bool:
	var wall_normal := get_wall_normal()
	if wall_normal.dot(motion.normalized()) > -0.3:
		return false
	var from := global_transform
	var col := KinematicCollision3D.new()
	var up := Vector3.UP * max_step_height_m
	if test_move(from, up, col):
		up = col.get_travel()
	if up.y < 0.02:
		return false
	var raised := from.translated(up)
	var forward := motion
	if test_move(raised, forward, col):
		forward = col.get_travel()
	if Vector2(forward.x, forward.z).length() < 0.001:
		return false
	var advanced := raised.translated(forward)
	if not test_move(advanced, Vector3.DOWN * (up.y + 0.05), col):
		return false
	if col.get_normal().angle_to(Vector3.UP) > floor_max_angle:
		return false
	var landed := advanced.origin + col.get_travel()
	var rise := landed.y - from.origin.y
	if rise < 0.005 or rise > max_step_height_m + 0.01:
		return false
	global_position = landed
	steps_taken += 1
	return true


## Places the player at a spawn transform. Only position and heading are
## used, so a tilted marker can never introduce roll or pitch.
func place_at(spawn: Transform3D) -> void:
	global_position = spawn.origin
	velocity = Vector3.ZERO
	var fwd := -spawn.basis.z
	fwd.y = 0.0
	var yaw := atan2(-fwd.x, -fwd.z) if fwd.length_squared() > 1e-6 else 0.0
	visual_root.rotation = Vector3(0.0, yaw, 0.0)
	camera_controller.yaw_deg = rad_to_deg(yaw)
	reset_physics_interpolation()


func get_horizontal_speed() -> float:
	return Vector2(velocity.x, velocity.z).length()


## Gates player-driven movement, camera and interaction input together (used
## by modal UI such as dialogue). Re-enabling restores the exact same camera
## yaw, pitch and zoom, because disabling never changes them.
func set_gameplay_input_enabled(enabled: bool) -> void:
	input_enabled = enabled
	camera_controller.set_input_enabled(enabled)
	interaction.input_enabled = enabled
