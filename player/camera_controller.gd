class_name CameraController
extends Node3D
## Third-person orbit camera. Attach to the CameraPivot node.
## Yaw is applied to this pivot, pitch to the SpringArm3D child; the camera
## basis is never rolled. The pivot is a child of the (never-rotating)
## player body, so it follows position but not the visual facing.
##
## Distance handling: the spring arm length is driven every physics frame so
## the camera snaps inward on obstruction (no clipping) and eases back out
## when the obstruction clears.

signal mouse_capture_changed(captured: bool)

@export_group("Orbit")
@export var mouse_sensitivity_deg_per_px: float = 0.25
@export var invert_y: bool = false
@export var keyboard_yaw_speed_deg_s: float = 120.0
@export_range(-89.0, 0.0) var min_pitch_deg: float = -65.0
@export_range(0.0, 89.0) var max_pitch_deg: float = 25.0
@export var initial_pitch_deg: float = -20.0
@export var capture_mouse_while_orbiting: bool = true

@export_group("Distance")
@export var default_distance_m: float = 4.5
@export var min_distance_m: float = 1.5
@export var max_distance_m: float = 8.0
@export var zoom_step_m: float = 0.5
## Speed at which the arm extends back out after an obstruction or zoom out.
@export var recover_speed_mps: float = 6.0
## Speed for zooming in when not obstructed.
@export var zoom_in_speed_mps: float = 10.0

@export_group("Lens")
@export var field_of_view_deg: float = 65.0

@onready var spring_arm: SpringArm3D = $SpringArm3D
@onready var camera: Camera3D = $SpringArm3D/Camera3D

var yaw_deg: float = 0.0:
	set(value):
		yaw_deg = wrapf(value, -180.0, 180.0)
		rotation.y = deg_to_rad(yaw_deg)
var pitch_deg: float = 0.0:
	set(value):
		pitch_deg = clampf(value, min_pitch_deg, max_pitch_deg)
		if spring_arm:
			spring_arm.rotation.x = deg_to_rad(pitch_deg)
## Distance the player asked for with the zoom controls.
var target_distance_m: float = 4.5:
	set(value):
		target_distance_m = clampf(value, min_distance_m, max_distance_m)
## Distance currently applied to the arm (<= target while obstructed).
var current_distance_m: float = 4.5
var is_orbiting: bool = false
## Cumulative signed yaw travelled, for diagnostics and orbit tests.
var total_yaw_travel_deg: float = 0.0
## False while modal UI owns input: no orbit, zoom or keyboard yaw.
var input_enabled: bool = true


func _ready() -> void:
	camera.fov = field_of_view_deg
	camera.current = true
	yaw_deg = rad_to_deg(rotation.y)
	pitch_deg = initial_pitch_deg
	target_distance_m = default_distance_m
	current_distance_m = target_distance_m
	spring_arm.spring_length = current_distance_m
	# Never collide with the owning character.
	var body := _find_body()
	if body:
		spring_arm.add_excluded_object(body.get_rid())


func _find_body() -> CollisionObject3D:
	var n := get_parent()
	while n != null:
		if n is CollisionObject3D:
			return n
		n = n.get_parent()
	return null


func _unhandled_input(event: InputEvent) -> void:
	if not input_enabled:
		return
	if event.is_action_pressed(&"release_mouse"):
		_set_captured(false)
		is_orbiting = false
		# Escape only releases the mouse; it does not quit the game.
		get_viewport().set_input_as_handled()
		return
	if event.is_action(&"camera_orbit"):
		is_orbiting = event.is_pressed()
		if capture_mouse_while_orbiting:
			_set_captured(is_orbiting)
		get_viewport().set_input_as_handled()
		return
	if event is InputEventMouseMotion and is_orbiting:
		var motion := event as InputEventMouseMotion
		# screen_relative is unaffected by viewport stretch, so sensitivity
		# does not change with window size.
		var rel := motion.screen_relative
		rotate_by(-rel.x * mouse_sensitivity_deg_per_px,
			rel.y * mouse_sensitivity_deg_per_px * (1.0 if invert_y else -1.0))
		get_viewport().set_input_as_handled()
		return
	if event.is_action_pressed(&"camera_zoom_in"):
		zoom(-zoom_step_m)
		get_viewport().set_input_as_handled()
	elif event.is_action_pressed(&"camera_zoom_out"):
		zoom(zoom_step_m)
		get_viewport().set_input_as_handled()


func _notification(what: int) -> void:
	# Never leave the cursor trapped when the window loses focus.
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT or what == NOTIFICATION_WM_WINDOW_FOCUS_OUT:
		is_orbiting = false
		_set_captured(false)


func _physics_process(delta: float) -> void:
	var key_yaw := Input.get_axis(&"camera_right", &"camera_left") if input_enabled else 0.0
	if key_yaw != 0.0:
		rotate_by(key_yaw * keyboard_yaw_speed_deg_s * delta, 0.0)
	_update_distance(delta)


func _update_distance(delta: float) -> void:
	var hit := spring_arm.get_hit_length()
	if hit < current_distance_m - 0.01:
		# Obstructed: snap in so the camera never sits inside geometry.
		current_distance_m = hit
	elif current_distance_m > target_distance_m:
		current_distance_m = move_toward(current_distance_m, target_distance_m, zoom_in_speed_mps * delta)
	else:
		current_distance_m = move_toward(current_distance_m, target_distance_m, recover_speed_mps * delta)
	# Probe slightly further than the applied distance so that a clearing
	# obstruction is noticed and the arm can grow back.
	spring_arm.spring_length = minf(current_distance_m + recover_speed_mps * delta + 0.01, target_distance_m)


func rotate_by(yaw_delta_deg: float, pitch_delta_deg: float) -> void:
	total_yaw_travel_deg += yaw_delta_deg
	yaw_deg += yaw_delta_deg
	pitch_deg += pitch_delta_deg


func zoom(delta_m: float) -> void:
	target_distance_m += delta_m


## Horizontal unit vector the camera looks along (forward on screen).
func get_planar_forward() -> Vector3:
	var f := -global_basis.z
	f.y = 0.0
	return f.normalized() if f.length_squared() > 1e-6 else Vector3.FORWARD


## Horizontal unit vector pointing to screen-right.
func get_planar_right() -> Vector3:
	var r := global_basis.x
	r.y = 0.0
	return r.normalized() if r.length_squared() > 1e-6 else Vector3.RIGHT


## Actual pivot-to-camera distance this frame.
func get_effective_distance() -> float:
	return camera.global_position.distance_to(global_position)


## Disabling stops orbiting and frees the cursor for UI. Yaw, pitch and
## zoom are left untouched so enabling resumes exactly where play stopped.
func set_input_enabled(enabled: bool) -> void:
	input_enabled = enabled
	if not enabled:
		is_orbiting = false
		_set_captured(false)


func is_mouse_captured() -> bool:
	return Input.mouse_mode == Input.MOUSE_MODE_CAPTURED


func _set_captured(captured: bool) -> void:
	var mode := Input.MOUSE_MODE_CAPTURED if captured else Input.MOUSE_MODE_VISIBLE
	if Input.mouse_mode == mode:
		return
	Input.mouse_mode = mode
	mouse_capture_changed.emit(captured)
