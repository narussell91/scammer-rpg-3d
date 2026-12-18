# M05 location placement handoff

`owner_visual_approval`: **false**. Stop here. Do not merge to main. The integration target is `integration/m05-hero-block`. This branch is `feature/m05-location-placement`.

Godot 4.8.stable.official.6b1d9928d, Compatibility renderer. The delivering commit is the tip of this branch that contains this file.

## What changed

Artists can place a GLB or an editable scene on a stable location and building id. The transform lives in `world/lower_east_side/authored_placements.tscn`, which the facade and slot generators do not rewrite. A placement hides only the generated ids it lists.

The demonstration uses assets already in the project: Luke's storefront on the surveyed Broome slot, the Orchard planter in place of `planter_152`, and an editable scene that instances the existing water-tower GLB in place of urban seed 28. The other four storefronts still come from `StorefrontAdapter`. Entrance markers, spawn, business ids, and surveyed collision are unchanged.

Three visual crack walls and three Orchard sidewalk aprons cover slits and the footprint-to-sidewalk gap in the pilot. They are not collision. Alleys at or above 0.70 m stay open, including the 1.366 m passage between bins 1005447 and 1005448. The Allen Street setback is not filled. The curb line is not moved.

Fog density went from 0.0045 to 0.0024 and aerial perspective from 0.4 to 0.22. Sky, sun, and ambient are the locked M04 daylight. Matched frames are `docs/world/m05/evidence/before/` and `evidence/after/` (29 frames, 1280×720, write error 0). Pixel comparison of those pairs: overhead mean channel-sum difference 42, street hero frames about 19–25. The top band of the street frames is darker after the change (hero Orchard sky 120 to 115, overhead sky 191 to 180). The remaining gray is the overcast sky, which this pass did not recolor.

Read `AUDIT.md` for the survey findings and `EDITOR_WORKFLOW.md` for how to add the next asset. Widths, doors, corners, and sidewalk gaps are in `LOCATION_PLACEMENT.json`.

## Tests

| Check | Result |
| --- | --- |
| `tools/art/m05/measure_frontages.py` | 5 locations, 3 closure walls, 3 aprons, 22 preserved passages, 17 pilot bins |
| `python -m unittest tests.world.test_m05_placement -v` | 6 passed |
| `validate_m05.gd` headless, Compatibility | 9 checks, 0 failed. See `validation_runtime.json` |
| Player rest | y 0.119 at `PlayerSpawn` after 30 physics frames, inside the 0.05–0.6 band |
| Collision scope | 0 leaked static bodies under authored placements, closures, or facade batches |
| Entrance markers | worst error 0.000 m |
| Screenshot capture | display driver `macos`, not headless. 29 frames before the scene edit, 29 after |

`validate_m05.gd` confirms Luke's generated interval and the adapter copy are both absent, the other four shops remain, one street prop and one urban instance are suppressed, and Luke's +Z is (0.363142, 0, -0.931734).

Commands, from the repo root, with the geography venv that has numpy and shapely:

```
/Users/admin/Dev/scammer-world/tools/geography/.venv/bin/python tools/art/m05/measure_frontages.py
/Users/admin/Dev/scammer-world/tools/geography/.venv/bin/python -m unittest tests.world.test_m05_placement -v
/Applications/Godot.app/Contents/MacOS/Godot --headless --path . --import --quit
/Applications/Godot.app/Contents/MacOS/Godot --headless --path . --rendering-method gl_compatibility -s res://tests/world/validate_m05.gd
```

Import once in a fresh worktree. Headless Godot has no framebuffer, so the frames use `--rendering-driver opengl3 --display-driver macos --audio-driver Dummy -s res://tests/world/capture_m04.gd -- --out=res://docs/world/m05/evidence/after`.

## Known flaws

- Visual approval is not claimed. The frames show a lighter haze and the same storefront meshes. They are not an owner sign-off.
- The capture cameras are scripted. The runtime check rests the player at the surveyed spawn. It does not walk the new aprons.
- Closure walls and aprons are visual. Walking collision is still the surveyed extrusion, so a body does not feel the sealed slit.
- Bin 1005447 edge 7 against 1090650 is a 0–6 cm taper whose midpoint falls inside a footprint. The street corner already meets. That slit was left.
- The roof tower is the existing water-tower mesh moved onto the footprint centroid. It is not a surveyed tank and it does not replace the upper facade.
- Luke's mesh matches the adapter's GLB on the same slot, so the shop front looks continuous with the previous milestone. The new fact is that the transform is authored and the adapter skips that id.
- Apron top is y 0.156, just above the sidewalk at 0.1524, to limit z-fighting. A grazing camera can still catch a shimmer.
- Player rest y 0.119 is the capsule relative to the sidewalk at 0.1524. It is inside the existing test band and was not retuned.
- `load_steps` on `broome_orchard.tscn` is 16. Godot loaded the scene. A later editor save may rewrite that count.

## Assumptions

- World axes stay +X east, +Y up, -Z north. Asset front is +Z. Origin is the storefront center at ground.
- Incoming Blender models are out of scope. Dimensions in the manifest are measured from the current frontages and stay provisional until a new mesh is fitted.
- Party-wall seals between 0.012 m and 0.38 m are drafting gaps. Openings at or above 0.70 m are passages. Those thresholds are this milestone's, not a survey.
- Curb height 0.1524 m remains the project estimate.
