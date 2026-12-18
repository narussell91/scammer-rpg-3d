# M05-QA Q04: authored location placement validation

Script: `tests/world/m05/placement_validation.gd` (headless). Self-test fixtures are in `tests/world/m05/fixtures/placement/`. Frozen entrance baseline: `tests/world/m05/baseline/entrance_markers.json`.

```sh
# Current world (M03 business manifest + storefront slots) plus negative controls:
godot --headless --path . -s res://tests/world/m05/placement_validation.gd -- \
  --out=$PWD/placement.json --self-test
# Once the placement branch ships an M05 manifest:
godot --headless --path . -s res://tests/world/m05/placement_validation.gd -- \
  --out=$PWD/placement.json --self-test --manifest=res://<path>/m05_location_placement.json
```

Exit codes: **0** means every check is PASS or NOT_APPLICABLE and every negative control was caught. **1** means a check FAILed or a control was missed. **2** means the validator could not run (a missing source file or a world that does not instantiate).

The validator only reads. It edits nothing under `res://`. Mutations used by the self-test happen only on in-memory world instances.

## What it validates

**Inputs.**
- The M03 business path, which is always checked: `assets/models/businesses/MANIFEST.json`, `world/buildings/generated/m02/STOREFRONT_SLOTS.json` and `world/lower_east_side/storefront_adapter.gd` (runtime nodes `BusinessAsset_<id>` and `storefront_<id>`).
- An optional M05 manifest, given with `--manifest=`.
- The instantiated world.

| ID | Requirement (Q04) | Rule |
|---|---|---|
| S1 | Unique location IDs | Unique, non-empty, snake_case IDs within each source: business manifest, slots, `LOCATION_REGISTER`, M05 `location_id`. Every placed business ID must be registered. |
| S2 | Valid asset resource paths | Each path is `res://`, is a `.glb`/`.gltf`/`.tscn`/`.scn`, does not point into `art_source/`, passes `ResourceLoader.exists`, loads as a `PackedScene`, instantiates, and contains at least one triangle. |
| S3 | Finite transforms (manifest) | Positions are finite and within ±500 m. Yaw is present and finite. Scale is finite, greater than 0 and at most 10. |
| R1 | Unique IDs (runtime) | No duplicated `BusinessAsset_*`, `Location_*` or `storefront_*` node. Entrance `business_id` and `m05_location_id` metadata are each unique. |
| R2 | Finite transforms (runtime) | Every placed node and all its descendants, plus every entrance marker: finite global transform, within ±500 m, and basis determinant greater than 0 (no mirroring or collapse). |
| R3 | Correct replacement of procedural geometry | For every storefront slot there is exactly one visible representation. With an authored replacement, the `storefront_<id>` interval (and every M05 `replaces` target) is hidden, the replacement is visible and has geometry, its centre lies inside the surveyed interval (at most width/2 along, 2 m across), and it does not float more than 0.25 m above the slot. Without a replacement, the interval must be visible (no hole). |
| R4 | Persistence of manual overrides | Each M05 row with `placement_source: "manual"` (or `manual_override: true`) must appear at runtime exactly where the manifest says: position within 1 mm, yaw within 0.01°. The result is NOT_APPLICABLE when no M05 manifest is given or the manifest has no manual rows. |
| R5 | Preservation of gameplay entrance markers | Checked against the frozen baseline, for all 5 markers: position within 0.02 m, yaw within 1° of the authored marker, `business_id` metadata intact, `EntranceBinder` still binds a `BusinessEntrance`, a 0.32 × 1.8 m player capsule overlaps neither world collision nor the *visual* surfaces of placed geometry, and walkable ground lies within 0.1 m below the marker. |
| R6 | Deterministic placement | Two independent world instances give an identical signature: global transforms to 1e-4, visibility and AABBs of all placement nodes, intervals and markers. `run_m05_qa.sh` also compares `signature_sha256` across two separate processes. |

**Negative controls (`--self-test`).** There are 22 controls, and each one must trip exactly the named check:
- 10 static fixtures plus 1 valid fixture (0 failures expected).
- 8 in-memory mutations: re-showing the procedural interval, deleting the replacement, moving the marker 0.5 m, blocking the entrance with collision, sliding the facade over the door, a NaN transform, a mirrored transform, and a duplicated placement node.
- A perturbed signature.
- A matching and a moved manual-override row.

The NaN mutation makes the engine print one `Condition "!v.is_finite()"` error. That error is expected.

## Proposed M05 placement manifest (interface proposal, not implemented by QA)

The placement branch (`feature/m05-location-placement`) has no commits yet, so there is no manifest to validate. The validator accepts the schema below. **This is a proposal for the placement agent and the owner.** Per AGENTS.md, interface changes are agreed before implementation. If the placement agent chooses a different shape, the static checks need a small adapter. The runtime checks (R1–R3, R5, R6) do not depend on the manifest format: they find placements by node name or metadata.

```json
{
  "schema": "m05_location_placement/1",
  "locations": [
    {
      "location_id": "lukes",                       // unique snake_case
      "business_id": "lukes",                       // optional; must exist in LOCATION_REGISTER
      "assets": [{"group": "masonry", "path": "res://assets/models/locations/lukes/lukes_v001_masonry.glb"}],
      "asset_path": "res://...glb",                 // alternative to assets[] for a single GLB
      "position": [-18.0884, 0.0, 1.2539],          // metres, world space
      "yaw_deg": -21.29,
      "scale": [1, 1, 1],                            // optional
      "placement_source": "manual",                 // "manual" (hand-set override) | "generated"
      "replaces": ["storefront_lukes"],              // procedural nodes hidden by this placement
      "runtime_node": "Location_lukes"              // optional; default Location_<location_id>
    }
  ]
}
```

Runtime convention the validator expects: placed roots are named `Location_<location_id>` (or `runtime_node`), or carry `m05_location_id` metadata. The existing `BusinessAsset_<id>` nodes are also recognised. `assets[]` matches the split-GLB export in `tools/art/m05/generate_location_studies.py` (one GLB per collection group). Paths into `art_source/` are rejected because they are editable source, not runtime assets.

**Overrides surviving regeneration.** R4 proves that a manual row is honoured at runtime. If the placement agent adds a generator that rewrites the manifest, add the following acceptance step (checklist item P-7): run the generator twice, then show that every `placement_source: "manual"` row is byte-identical before and after. Use `python3 -c` with `json` and compare the filtered rows. QA cannot write this step until the generator exists.

## Result on the integration target (`34b29f7`, the M04 integration tree)

Every check PASSes except R4, which is NOT_APPLICABLE (no M05 manifest yet). All 22 negative controls are caught. Evidence: `evidence/placement.json`, `evidence/placement_rerun.json`.

Two baseline decisions:
- R5 compares the marker against its **own authored yaw**, not against `LOCATION_REGISTER.entrance_facing`. The two disagree at this commit. That disagreement is recorded as defect M05-D10 instead of being baked into the preservation check.
- The capsule-versus-visual test replaced an earlier axis-aligned-bounds test. The bounds test produced false positives under awnings: an awning's bounding box covers the space beneath it.
