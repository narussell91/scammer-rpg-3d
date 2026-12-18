extends SceneTree
## Check physical curb-to-curb widths and street crossings.
var failures := 0

func _initialize() -> void:
    run.call_deferred()

func check(ok: bool, label: String) -> void:
    if not ok:
        failures += 1
        push_error(label)

func run() -> void:
    var main := (load("res://game/main.tscn") as PackedScene).instantiate() as Main
    root.add_child(main)
    for i in 15:
        await physics_frame
    if main.world == null or main.player == null:
        quit(1)
        return
    var player := main.player
    var coll := main.world.get_node("Collision")
    var walk := func(c: int, r: int) -> CollisionShape3D:
        return coll.get_node("Walk%d_%d" % [c,r]) as CollisionShape3D
    var bounds := func(c: int,r: int) -> Vector4:
        var shape: CollisionShape3D = walk.call(c,r)
        var size := (shape.shape as BoxShape3D).size
        check(is_equal_approx(size.x,36.0) and is_equal_approx(size.z,102.0), "Sidewalk dimensions")
        return Vector4(shape.position.x-size.x/2,shape.position.x+size.x/2,shape.position.z-size.z/2,shape.position.z+size.z/2)
    for r in range(4):
        var a: Vector4 = bounds.call(0,r)
        var b: Vector4 = bounds.call(1,r)
        var c: Vector4 = bounds.call(2,r)
        check(is_equal_approx(b.x-a.y,8.0), "Orchard width")
        check(is_equal_approx(c.x-b.y,8.0), "Ludlow width")
        check(is_equal_approx(coll.get_node("OuterWalkX0").position.x+1.5,a.x-16.0), "Allen width")
        check(is_equal_approx(coll.get_node("OuterWalkX2").position.x-1.5,c.y+14.0), "Essex width")
    for c in range(3):
        var a: Vector4 = bounds.call(c,0)
        var b: Vector4 = bounds.call(c,1)
        var d: Vector4 = bounds.call(c,2)
        var e: Vector4 = bounds.call(c,3)
        check(is_equal_approx(b.z-a.w,8.0), "Broome width")
        check(is_equal_approx(d.z-b.w,12.0), "Grand width")
        check(is_equal_approx(e.z-d.w,8.0), "Hester width")
        check(is_equal_approx(coll.get_node("OuterWalkZ0").position.z+1.5,a.z-16.0), "Delancey width")
        check(is_equal_approx(coll.get_node("OuterWalkZ2").position.z-1.5,e.w+14.0), "Canal width")
    # Start on a sidewalk, cross the road using ordinary player movement,
    # and prove the far curb can be climbed. Separate tests cover each street.
    for pair in [
        [Vector2(-5.5,45),Vector2(5.5,45)],
        [Vector2(38.5,45),Vector2(49.5,45)],
        [Vector2(-20,-5.5),Vector2(-20,5.5)],
        [Vector2(-20,104.5),Vector2(-20,119.5)],
        [Vector2(-20,218.5),Vector2(-20,229.5)],
        [Vector2(60,328.5),Vector2(60,345.5)],
        [Vector2(82.5,45),Vector2(99.5,45)]
    ]:
        var start: Vector2 = pair[0]
        var dest: Vector2 = pair[1]
        player.place_at(Transform3D(Basis.IDENTITY,Vector3(start.x,0.03,start.y)))
        for i in 15:
            await physics_frame
        var delta := dest - start
        player.camera_controller.yaw_deg = rad_to_deg(atan2(-delta.x,-delta.y))
        var road := false
        Input.action_press("move_forward")
        for i in 500:
            await physics_frame
            road = road or player.position.y < -0.10
            if Vector2(player.position.x,player.position.z).distance_to(dest) < 0.25:
                break
        Input.action_release("move_forward")
        for i in 20:
            await physics_frame
        check(road and player.is_on_floor() and absf(player.position.y) < 0.04 and Vector2(player.position.x,player.position.z).distance_to(dest) < 0.65, "Crossing %s -> %s ended %s" % [start,dest,player.position])
    print("M08 width and crossing checks, failures ", failures)
    main.queue_free()
    await process_frame
    quit(1 if failures else 0)
