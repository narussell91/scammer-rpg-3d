# M11 — Living Block, first streetscape dressing study

## Art direction

Keep the existing M10 survey massing and architectural catalog. Add a separate, lightweight, editable dressing layer rather than baking additional props into the buildings. The study prioritizes neighborhood character over exact storefront identity. Nothing here describes a real shop or apartment. Hero ownership/overrides remain untouched; no paid API calls.

## Architecture

- `dressing_profiles.json` is a curated five-building recipe: generic fictional signs, per-window AC selections, awnings, planters, stickers, abstract paint marks and curbside clutter.
- `dressing_layout.py` calculates placement from the actual M10 frontage and window geometry. It rejects non-review M10 manifests, mismatched IDs, occupied storefront slots and authored fire escapes. Window address is (upper-story index, bay index). This is deterministic, not randomized content.
- `dressing_atlas.py` makes an original 256x256 pixel atlas from authored 5x7 glyphs and patterned color tiles. No source image, commercial logo or font dependency. Five generic labels are placeholder design cues, not verified business names.
- `m11_dressing.py` constructs 46 individual placement records with batched mesh primitives; vertex colors and texture filtering follow the retro style. The output is one mesh/material surface, not 46 draw calls. Runtime component-level swapping is not implemented; regenerate from the layout recipe.
- `render_dressed_block.py` renders the actual GLB models from M10 with the actual M11 dressing mesh. Sidewalk and curb are presentation-only (estimated 2.65 m, not surveyed). The street camera is 1.70 m above the preview ground, not the Godot game camera.
- Optional `--concept-ironwork` renders two illustrative modules from M09 spanning adjacent window bays, with AC placement in the remaining bay and two cloth swatches. These are strictly visual studies; they are not survey evidence or an egress design. They are not included in the dressing GLB, placement manifest or any building. No fire escape is claimed to exist on a specific parcel.

## Output

| Dressing component | Instances |
| --- | ---: |
| Window AC | 12 |
| Stickers | 12 |
| Trash bags | 6 |
| Generic signs | 5 |
| Cardboard boxes | 3 |
| Awnings | 2 |
| Planters | 2 |
| Abstract paint marks | 2 |
| Hydrant | 1 |
| Street pole | 1 |
| Total | 46 |

1,254 triangles, one material surface, one original 256px diffuse sheet. The five M10 buildings (7,606 triangles) plus M11 dressing total 8,860 triangles and six mesh surfaces before batching across buildings. Pavement, lighting and optional concept ironwork are excluded. The real runtime performance is not measured here.

## Verification

Five new Python tests and five M10 tests passed. Godot 4.8 standalone GLTF import audit passed: one mesh, one surface, 1,254 triangles, unshaded nearest 256x256 texture with vertex colors, matching file hash. Existing M10 validated models were not changed. This is not a collision test, unobstructed sidewalk verification, full player scene, macOS test or frame-rate benchmark. The review-only file is excluded from normal project import with .gdignore.

## Reproduce

```sh
D=tools/les_pipeline
blender -b --python-exit-code 1 --python "$D/m11_dressing.py" -- --manifest "$D/m10_pilot/manifest.json" --out /tmp/les-m11
blender -b --python-exit-code 1 --python "$D/render_dressed_block.py" -- --delivery "$D/m10_pilot" --dressing /tmp/les-m11 --out /tmp/les-m11/street.png --view street
blender -b --python-exit-code 1 --python "$D/render_dressed_block.py" -- --delivery "$D/m10_pilot" --dressing /tmp/les-m11 --out /tmp/les-m11/concept.png --view elevation --concept-ironwork
(cd "$D" && python -m unittest -v test_dressing test_architecture)
godot --headless --path . -s res://tools/les_pipeline/validate_dressing.gd -- /tmp/les-m11/placement.json
```

## Handoff

The dressing GLB already uses survey-local world coordinates, so import at identity under the survey world root, not parented under any individual building. `placement.json` records model SHA, exact M10 manifest dependency SHA, component IDs, frontage position and dimensions. This is intentional review data outside the existing building contract. Claude should implement independent art dressing loading, separate from verified storefront slots, hero precedence, and colliders, and gate it behind an explicit scene/flag. Do not add the preview sidewalk or concept fire escapes to production. Before release, use actual sidewalk geometry, check clearances/occlusion and specify appropriate collision policy.

Next pass: improve the repetitive signs and shop glass, add more distinctive store configurations, street trash/weathering decals and real character presence. The block is still sparse and not a complete visual benchmark. The two concept iron escapes are generic and simplified; they require review, not automatic placement.
