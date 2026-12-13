# M01 game foundation — interfaces, controls, tests

Branch `feature/game-foundation`, based on shared contract commit `1404a6a`.
Engine: Godot **4.8.stable.official.6b1d9928d**, GDScript, **Compatibility** renderer, Jolt Physics.

## Run

```sh
godot --path .                                   # play main scene (test fixture world)
godot --path . -- --world=res://some/world.tscn  # play with another world, no edits
tests/game/run_all.sh                            # all automated checks (needs xvfb-run for G14)
tests/game/playtest_xdotool.sh                   # scripted OS-input playtest + screenshots (Linux, Xvfb, xdotool)
```

Individual runtime suites:

```sh
godot --headless --path . --fixed-fps 60 -s res://tests/game/run_tests.gd -- --report=tests/game/evidence/runtime_headless.json
xvfb-run -a -s "-screen 0 1280x720x24" godot --path . --fixed-fps 60 -s res://tests/game/run_tests.gd -- --report=tests/game/evidence/runtime_xvfb.json
```

## Controls (InputMap actions in `project.godot`)

| Action | Default binding | Notes |
|---|---|---|
| `move_forward` / `move_backward` / `move_left` / `move_right` | W/S/A/D (physical keys) + arrow keys | Camera-relative; diagonals clamped to speed |
| `sprint` | Shift | walk 3.0 m/s, run 5.5 m/s |
| `camera_left` / `camera_right` | Q / E | Keyboard orbit fallback, 120°/s |
| `camera_orbit` | Right mouse button (hold + drag) | Captures the mouse only while held |
| `camera_zoom_in` / `camera_zoom_out` | Wheel up / down | 0.5 m steps, 1.5–8.0 m |
| `interact` | F | Explicit action; proximity alone never triggers |
| `release_mouse` | Escape | Releases capture; does not quit |

The mouse is also released when the window loses focus. In browsers, pointer lock needs a user gesture; the RMB press is that gesture, and Q/E work without any mouse capture.

## Scene interfaces

### `res://player/player.tscn` — `Player` (CharacterBody3D)
- Origin is at the feet. Capsule radius 0.32 m, height 1.8 m. Physics layer 2 (`player`), mask 1 (`world`).
- The body never rotates. `VisualRoot` turns to face movement and `CameraPivot` owns the view yaw, so the two stay independent.
- `place_at(spawn: Transform3D)` uses position and heading only, ignoring any marker tilt.
- Exported tuning: `walk_speed_mps`, `run_speed_mps`, `acceleration_mps2`, `deceleration_mps2`, `rotation_speed_deg_s`, `max_step_height_m` (0.2), `step_probe_distance_m`.
- `VisualRoot/PlaceholderAndroid` is a temporary model built from primitives (forward = −Z, visor + orange chest light mark the front). Replace this subtree with the final model.
- `VisualRoot/Attachments/{Headwear,Top,Pants,Shoes}` are reserved Marker3D attachment points that M01 does not use. Swap them for `BoneAttachment3D` nodes with the same names once a shared skeleton exists.

### `CameraPivot` — `CameraController`
- Yaw lives on the pivot and pitch on `SpringArm3D`, so there is no roll. Pivot height 1.5 m, FOV 65°, pitch −65°…25°, distance 1.5–8.0 m (default 4.5).
- Spring arm mask = 1 only, and the owning body is added via `add_excluded_object`, so the player never retracts the arm.
- On obstruction the arm snaps inward. When the obstruction clears it eases back out at `recover_speed_mps`.
- Mouse look uses `screen_relative`, so sensitivity does not change with window size or stretch.
- Signal `mouse_capture_changed(captured: bool)`.

### Interaction (`res://systems/interaction/`)
- `Interactable` (Area3D, layer 3 `interactable`): `interact(interactor) -> bool`, `can_interact()`, `get_prompt()`, `set_highlighted()`, signal `interacted(interactor)`. Rejects a second acceptance within `cooldown_s` (physics-frame based) and ignores key-repeat echoes, so one press gives exactly one emission. It creates a default box detection shape if it has none.
- `BusinessEntrance extends Interactable`: `@export business_id: String`, `display_name`, **signal `entry_requested(business_id: String)`** (contract interface). It does not load interiors.
- `InteractionController` (player's `InteractionArea`, r = 1.5 m): picks the nearest valid target, weighted toward facing direction. Signals `target_changed(target)` and `interaction_performed(target)`. The target shows a floating `[F] …` prompt.
- `EntranceBinder.bind_markers(markers_root)`: the integration adapter. It converts plain world-side `Marker3D` entrance markers into `BusinessEntrance` nodes at runtime, so the world branch needs no game scripts. ID source: marker metadata `business_id` (preferred), else the snake_cased node name. Optional metadata: `display_name`.

### `res://game/main.tscn` — `Main` (Node3D)
- `@export world_scene: PackedScene` defaults to the **temporary** fixture `res://tests/game/test_environment.tscn`.
- `spawn_node_path` = `PlayerSpawn` (contract), and the world root must be Node3D.
- If the spawn is missing, `Main` sets `startup_error`, pushes an explicit error, shows it on the HUD, and does **not** spawn the player.
- `entrance_markers_path` (default `EntranceMarkers`) is optional. Every `BusinessEntrance` in the world is bound automatically.
- Signals: `world_loaded(world)`, `player_spawned(player)`, `entry_requested(business_id)` (re-emitted from any entrance).
- CLI override: `-- --world=res://…tscn`.

### Physics layers
1 `world` (all walkable/collidable world geometry — Godot's default for StaticBody3D), 2 `player`, 3 `interactable`.

## World integration (integration branch, owner: Nate)

1. Merge `feature/game-foundation` and `feature/world-foundation`.
2. In `game/main.tscn`, set `Main.world_scene` to `res://world/lower_east_side/broome_orchard.tscn` (a one-line integration edit; no player code changes). Or test first with `godot --path . -- --world=res://world/lower_east_side/broome_orchard.tscn`.
3. Confirm the world has a direct `Marker3D` child `PlayerSpawn` at ground level, with −Z pointing toward the desired starting heading.
4. Confirm world collision is on physics layer 1. If the world uses another layer, change the player `collision_mask` and `SpringArm3D.collision_mask` together.
5. Set `Main.entrance_markers_path` to the world's entrance-marker parent, per the world agent's documentation, and give each marker `business_id` metadata matching the contract IDs (`lukes`, `bar_valentina`, …). If the world's convention differs, adapt `EntranceBinder` only.
6. The fixture is removed simply by no longer referencing it; nothing in `player/` or `systems/` depends on it.
7. Re-run `tests/game/run_all.sh` and play-test on the real geometry (curb heights, narrow sidewalks, camera near façades).

## Test fixture

`tests/game/test_environment.tscn` is a neutral greybox for engineering use only. It is **not** the Lower East Side. Its geometry is data in `test_environment.gd` (`BOXES`): opposing building faces at x = −6 and x = 4, an external corner at (4, 0), a 0.15 m curb at x = −3, a 1.0 m gap at z = −14, a 4 m camera-obstruction column at (6, 6), the door `lukes` (BusinessEntrance node) and the marker `test_shop` (bound via EntranceBinder). `alt_world_fixture.tscn` and `no_spawn_world_fixture.tscn` are substitution fixtures for G17.

## Evidence
`tests/game/evidence/` holds import/run logs, runtime JSON reports (headless + Xvfb), `repo_checks.txt`, and `playtest/` (screenshots from the actual running game, driven by X11 key and mouse events). `.gdignore` keeps Godot from importing it.
