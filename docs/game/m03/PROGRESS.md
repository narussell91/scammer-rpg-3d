# M03-C gameplay — progress log

Branch `feature/m03-gameplay` · base `4c32a71fea138e40d216142317a1b7eab52aa472` · engine Godot 4.8.stable.official.6b1d9928d (same build as M01 evidence).
Owned paths: `game/`, `player/`, `systems/`, `tests/game/`, `docs/game/m03/`. No edits to `world/`, `tools/art/`, `tools/geography/`, `assets/models/businesses/`, `project.godot` or `export_presets.cfg`.

## G0 — Preserve baseline ✅
- Ran `tests/game/run_all.sh` unchanged with the official 4.8 Linux build (downloaded from the godotengine GitHub release; same build string as the M01 evidence).
- Runtime: **Xvfb 17/17 PASS**. **Headless 16 PASS, 1 NOT_RUN** (G14 mouse capture needs a display; the same as M01).
- G01 import/parse PASS, G17-cli `--world=` override PASS, G20 PASS.
- G18 reported FAIL only because it applies the M01 ownership list to the owner-authored `docs/m03/*.json`. This is expected, not a regression. M03 uses its own ownership check (`tests/game/m03/run_m03.sh`).
- Evidence: `docs/game/m03/evidence/g0_baseline/`. The M01 evidence files in `tests/game/evidence/` were restored, not overwritten.
- Inspected interfaces: `Main.entry_requested(business_id)`, `Main.player_spawned`, `Interactable.interact()` (physics-frame cooldown, echo-safe), `InteractionController.try_interact`, `EntranceBinder.bind_markers` (metadata `business_id`). The world has `Entrances/{lukes,bar_valentina,sunday_to_sunday,dudleys,kallmeyer}` Marker3Ds and `PlayerSpawn`.

(Later packages are appended below as they land.)

## G1 — Data-driven NPC interaction and dialogue ✅
- Content lives in `game/content/{npcs,quests,items,dialogue}.json` (read-only `GameContent`, cross-reference validated). Runtime state is separate (`GameState`).
- Six stable NPC IDs: `luke, nate, kris, matan, andruw, kemal`. Each is a `NpcInteractable` (extends the existing `Interactable`: layer 3, explicit F, physics-frame cooldown, echo-safe). The visual is a neutral grey capsule plus a name/role tag. There are no likenesses and no collision body.
- `DialogueRunner` walks authored graphs (conditions `quest_stage`/`has_item`, actions through `GameState`). There is no runtime text generation.
- `DialoguePanel`: speaker, text, option buttons. Keys: ↑/↓, Enter/Space, 1–9, Esc, and mouse. It swallows `interact` while open.
- Input lock: `Player.set_gameplay_input_enabled()` adds flags to Player, CameraController and InteractionController. Movement, camera and zoom are frozen while dialogue is open and restored exactly on close.
- Spawn adapter `NpcSpawnAdapter` is keyed by existing `Entrances/<id>` markers and never edits `world/`. **Finding:** the M02 world's marker axes are *not* aligned with the facades. Sidewalks run diagonally in marker space, and a marker-axis layout put NPCs in the roadway. The adapter therefore ignores marker orientation. It searches a 0.35 m grid for floor level with the marker (±6 cm, so never below a curb), capsule clearance and line of sight. It prefers a row 0.75–1.5 m off the facade at 1.4 m spacing (relaxing to ≥1.05 m only if needed), keeps the player spawn free, and faces each prop away from the nearest wide wall. Optional override: `<world>/NpcSpawns/<key>` Marker3Ds.
- Standalone fixture `tests/game/gameplay_fixture.tscn` uses the same marker convention, one inward-facing marker, and a bollard.
- `GameplayDirector` (child of Main) activates only if the world has entrances for `lukes` and every active destination. It is inert on the M01 fixture, so M01 behaviour is unchanged.

## G2 — Quest engine ✅
- Stages 0 not_started, 1 accepted, 2 objective_complete, 3 turned_in. Legal transitions are accept 0→1, complete 1→2, turn-in 2→3, abandon 1|2→0 (retry). Everything else is rejected with state unchanged and no emission. Each legal transition emits exactly once.
- Vertical slice `luke_intro_favor` "Coffee Run" is **marked DRAFT replacement** for the out-of-scope Scarr's "Lunch Run". Flow: accept from Luke → exterior pickup proxy at `sunday_to_sunday` (interactable only while accepted) → return → reward (+30 Luke, +$5) with dialogue and toast feedback.
- The reward is applied once: the stage goes to terminal before effects. A re-entrant turn-in from a signal handler is rejected (U04).
- The other five staff favors are `draft_inactive` (three have out-of-scope destinations recorded). The engine refuses them. **The full hiring loop is not playable** with the current content, by design.

## G3 — Inventory and progression ✅
- `Inventory`: stable IDs, nonnegative integer quantities, max stack, all-or-nothing transactions.
- Cash is an integer starting at 20 (draft). There are no real financial transactions.
- Reputation is per-staff, clamped 0..100. The reward of 30 and the threshold of 30 are draft data.
- Employment `unemployed → trial_unlocked` requires **all six** ≥30, so one favor never unlocks it. `trial_complete` requires a recorded trial task (placeholder ID `trial_shift_draft`; no trial content). `hired` is reachable only from `trial_complete`. All of this is tested with fixture reputations (U09).
- `StatusPanel` (top-right) shows the objective, items, cash, six reputations and employment. Tab toggles detail. Fonts scale to keep ≥13 physical px when a small window shrinks the 1280×720 canvas. Verified under X11 at 1280×720, 1024×768, 960×540, 800×450 and 640×360 (I05).

## G4 — Persistence ✅
- `SaveService`: `user://saves/savegame_v1.json`, `{"format":"scammer_rpg_ii_save","version":1,"state":{…}}`. The write is atomic: temp write, read-back verify, then rename, with a backup-rename fallback.
- Validation covers format, version (newer and older rejected), integral types, ranges, known item/staff/quest IDs, no progress on inactive drafts, stage 2 requiring its item, and employment requirements. 29 corrupt/unsupported cases are rejected with live state untouched (U11).
- An unreadable save at startup gives a new game, and the old file moves to `.rejected` (never silently overwritten). F5 saves, F9 loads, and an existing save is autoloaded at startup (`--new-game` skips this; `--save-path=user://…json` overrides the path). Tests use the isolated `user://m03_test_saves/`.
- There is no cloud, remote service or personal data. Non-`user://` paths are refused.

## G5 — Character and wardrobe interfaces ✅
See `CHARACTER_WARDROBE.md`. `WardrobeAttachments` slot contract (headwear/top/pants/shoes) sits on the existing Attachments node. `AnimationAdapter` degrades gracefully without clips. The placeholder android is kept. There are no project.godot changes.

## G6 — Tests and handoff
- M03 suite `tests/game/m03/run_m03_tests.gd`: **21/21 PASS headless and 21/21 PASS under Xvfb/X11**.
- M01 regression (unchanged `tests/game/run_tests.gd`): **headless 16 PASS + G14 NOT_RUN** (needs a pointer, as in M01) and **Xvfb 17/17 PASS**. `--world=` override PASS.
- Process note (2026-12-13): an Xvfb run of a suite takes ~6–8 min on this 2-core software-rendered (lavapipe) container. One status check used an unconditional sleep. It was replaced by direct process/log inspection and the run had already completed (no hang). Later runs use `timeout` bounds.
- Graphical xdotool playtest (`tests/game/m03/playtest_m03.sh`, bounded with `timeout 300`, finished in ~75 s):
  - **Run 1 PASS** with real X11 keys: accept, pickup, return, reward, status/Tab, F5 save, and a repeat talk that gave no reward. Screenshots 01–13, the game log and `save_after_playtest.json` (stage 3, $25, Luke 30).
  - **Run 2 (relaunch + autoload) NOT COUNTED.** The second launch under Xvfb stopped presenting frames: shots 14/15 are identical and the status panel was never drawn. Its log shows "Save loaded". Persistence across relaunch is covered by automated I04. macOS graphical validation is planned at integration.
