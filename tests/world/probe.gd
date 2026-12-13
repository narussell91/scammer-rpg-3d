extends CharacterBody3D

var active := false
var falling := false
var arrived := false
var elapsed := 0.0
var limit := 1.0
var target := Vector3.ZERO


func drop(seconds: float) -> void:
	active = false
	falling = true
	arrived = false
	elapsed = 0.0
	limit = seconds
	velocity = Vector3.ZERO


func go(point: Vector3, seconds: float) -> void:
	target = point
	limit = seconds
	elapsed = 0.0
	arrived = false
	falling = false
	active = true
	velocity = Vector3.ZERO


func _physics_process(delta: float) -> void:
	if not active and not falling:
		return
	elapsed += delta
	var direction := Vector3.ZERO
	if active:
		var flat := target - global_position
		flat.y = 0.0
		if flat.length() > 0.5:
			direction = flat.normalized()
		else:
			arrived = true
			active = false
	velocity.x = direction.x * 2.4
	velocity.z = direction.z * 2.4
	velocity.y -= 9.8 * delta
	move_and_slide()
	if elapsed >= limit:
		active = false
		falling = false
