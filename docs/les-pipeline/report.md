# LES pipeline: status and handoff

Branch `feature/les-asset-pipeline`, from `3bbf6e9`. Nothing merged. **No existing file was modified.** Owner visual approval: not given.

## Summary

A manifest-driven building loader, a validator and an isolated five-building test scene work in Godot 4.8. The pipeline is ready to receive Blender assets that follow the [contract](asset-contract.md). No real building has been through it yet: all five buildings are synthetic.

The owner has since chosen the surveyed world, flat ground and the provisional triangle budgets ([decisions](asset-contract.md#owner-decisions)). The next step is to settle one [difference](asset-contract.md#difference-to-settle-with-the-upstream-pilot) with the upstream pilot, so its real buildings can load.

## Run it (macOS, project owner)

```sh
git fetch origin && git switch feature/les-asset-pipeline
GODOT=/Applications/Godot.app/Contents/MacOS/Godot
"$GODOT" --headless --path . --import
"$GODOT" --path . res://tests/les_pipeline/scene/les_test_block.tscn
```

Keys: `1`–`4` cameras, `R` replace building 2, `H` hero overrides on or off.

To walk around it with the real player:

```sh
"$GODOT" --path . -- --world=res://tests/les_pipeline/scene/les_test_block.tscn
```

The plain game is unchanged: run it as usual.

## Hand over a building (ChatGPT)

1. Read the [contract](asset-contract.md) and answer its open questions.
2. Export GLBs and write a manifest. `tools/les_pipeline/build_fixtures.py` shows both.
3. Check it. The files may be anywhere on disk:

   ```sh
   godot --headless --path . -s res://systems/les_pipeline/validate_block.gd -- \
     --manifest=/abs/path/manifest.json --json=/abs/path/report.json
   ```

   Exit code 0 is a pass. Every error names the building, the problem and the fix. Run it without `--overrides`, because a building hidden behind a hero is not checked.
4. View it: `godot --path . res://tests/les_pipeline/scene/les_test_block.tscn -- --manifest=/abs/path/manifest.json`
5. Add the files to the repository, run `--import`, and commit the `.import` files. Set `gltf/embedded_image_handling=3` in them, or Godot writes a loose PNG beside each GLB.

A good first delivery is `bin:1005449` or another ordinary building already in `BUILDING_REGISTER.json`.

## Decisions

| Decision | Why |
| --- | --- |
| Use the surveyed EPSG:32118 frame | The brief requires real footprints, and the repository already has it |
| Projection implemented in GDScript | The loader can cross-check longitude/latitude itself. It matches pyproj to under 1 mm |
| One schema file read by both sides | Two hand-written validators would drift apart |
| One node per building | Any building can be swapped without touching its neighbours |
| Collision from the footprint | Existing project policy. An asset may supply its own |
| Overrides in a separate file | Regeneration cannot erase artist work |
| Refuse bad assets instead of substituting | The brief forbids silent fallback |
| Fixtures and scene under `tests/` | The web export already excludes `tests/*` |

## Tests

`tests/les_pipeline/run_all.sh`, on Linux with Godot 4.8.stable.official.6b1d9928d:

| Check | Result |
| --- | --- |
| Contract, Python | 4 of 4 tests, covering 31 invalid manifests |
| Engine suite | 105 of 105 checks |
| Block validator | 5 buildings, 0 errors, 0 warnings |
| Real player walks into a building in the unmodified game | Pass; stops 0.33 m from the wall |
| Screenshot comparison | 6 of 6 unchanged; a deliberately swapped image is caught |
| M01 suite, after | 17 of 17 |
| M03 suite, after | 21 of 21 |
| `validate_m03.gd`, after | 5 of 5 |

The engine suite also checks real data: existing business coordinates land within about 1 mm of their current scene positions, and all 71 surveyed footprints are accepted with no false overlap errors.

Not run: macOS, a web export, an interactive session with a real GPU.

## Performance

40 synthetic buildings on one street, 1280 × 720. Data: [benchmark.json](benchmark.json).

| Approach | Draw calls, median | Draw calls, max | Replace one building |
| --- | --- | --- | --- |
| Independent buildings (current) | 341 | 620 | Yes |
| Independent, hidden past 90 m | 331 | 405 | Yes |
| Merged per block by material | 163 | 241 | Re-merge its block |
| Merged per block, one shared material | 24 | 31 | Re-merge its block |

- **Materials, not triangles, are the constraint.** Each building has 6–7 materials.
- **Atlas:** worth agreeing on now, because it changes how assets are generated.
- **Merging:** worth adding once real assets exist, keeping separate nodes as the editable source. Not built.
- **Distance culling:** cuts the worst case by a third, but barely moves the median.
- **Block streaming:** a five-building block loads in roughly 6–15 ms including checks, varying by run. One loader per block already supports load and unload.
- **Level of detail:** Godot generates mesh levels on import. Geometry is not the bottleneck, so nothing further was added.
- **Window instancing:** not measured. The fixtures bake their windows.

Rendering was done in software, so no frame rate is reported. These buildings are simpler than real ones; compare the rows with each other, not with a budget.

## Visual inspection

I looked at all six baseline images. Buildings sit on their lots, face the street and share party walls; the hero, the existing Dudley's shopfront and the swapped building appear where they should. That confirms placement, not art: the buildings are deliberate placeholders.

| Hero assets in place | Generated only |
| --- | --- |
| ![Hero assets](baseline/01_hero_street_front.png) | ![Generated only](baseline/03_generated_only_street_front.png) |

![Elevated view](baseline/01_hero_elevated.png)

## Known limitations

- Automated checks cannot judge likeness, signage or style. The validator says so on every run.
- Authored hero scenes are loaded but not measured. Only a storefront's width is compared with its slot.
- Fire escape checks trust object names. One merged into the body is not recognised, though it must still stay within its edge's projection limit.
- The overlap check ignores up to 0.10 m per footprint, to tolerate survey drafting.
- Overlaps are checked within one manifest, not between blocks.
- Texture memory in validator output is an uncompressed estimate.
- An exported build needs the manifest, overrides, both schemas and `WORLD_ORIGIN.json` added to the export include filter. `export_presets.cfg` was left alone.
- The screenshot baseline is from Linux. On macOS the runner captures images but does not compare them.

## Files

All new:

- `systems/les_pipeline/`: loader, validator, coordinate frame, schemas
- `tests/les_pipeline/`: suites, fixtures, test scene, capture, comparison, benchmark
- `tools/les_pipeline/build_fixtures.py`: fixture generator
- `docs/les-pipeline/`: these documents, baseline images, benchmark data

The Python side needs `pip install jsonschema pyproj pillow`, plus `bpy numpy` to rebuild fixtures.
