# M10 — Parametric architectural moldings

The intent is an original early-2000s game environment that feels like the LES, not an exact reconstruction of every parcel. This increment is a review-only five-building study. M09 is retained unmodified. Hero locations remain protected. No paid Gemini calls were made: the M09 concept interpretation is reused.

## Implementation and review points

- `architectural_catalog.json`: seven normalized cross-section templates (square, stepped, crown, ogee, beveled, lip and double band), five cornices, four window heads, three sills and three surrounds; 22 total profile/component definitions and four compatible architectural families. Dimensions, materials, brackets, dentils, casing and window-head path are independent controlled parameters. The current five assignments are authored design choices, not exact observed elevations.
- `architectural_profiles.py`: validates the catalog's core geometry limits, resolves only compatible choices, and exposes a deterministic compatibility-constrained fallback selection function. The latter is not used to randomly assign the pilot buildings. This is a foundation, not a complete citywide generator or full schema for every possible component.
- `molding.py`: a mesh-builder sweep along arbitrary horizontal or segmented rising paths, with optional end caps. It emits two triangles per cross-section segment per path segment, plus caps. It uses the existing shared atlas rather than instantiating a separate Blender object for each molding.
- `m10_components.py`: composes roof cornices, frieze panels, large brackets, painted dentils, layered sill and hood profiles (including segmental heads), narrow stone surrounds and a base stringcourse. Retains the M09 storefront and original 256px atlas, with stronger vertex-light contrast. The facade walls are recessed to make relief readable; the structural footprint is unchanged.
- `m10_generate.py`: uses original surveyed ground, footprints, roof heights and facing; writes one mesh/material surface per building and the manifest. Blender .blend files are reproducible locally, not committed.

## Explicit projection policy

The M09 all-inset constraint flattened architectural silhouettes. The existing Claude contract already supports `edges[].max_projection_m`. For this review study, M10 declares up to 0.20 m on the designated street frontage edges only (actual chosen envelopes 0.03–0.20 m). The structural footprint, collision strategy, party/exposed wall limits and heights are not changed. This allowance is an **authored visual-envelope proposal, not a surveyed clearance or permission**. No unverified fire escape is placed; storefront slots and protected hero assets are unchanged. Further exterior attachments require separate decisions and validation.

## Review artifacts

- `tools/les_pipeline/m10_pilot/preview.jpg`: orthographic five-building comparison.
- `tools/les_pipeline/m10_pilot/detail.jpg`: angled close-up of light masonry cornice/window relief.
- `compiled_profiles.json`: resolved components, including all catalog values used to generate the mesh.
- `style_audit.json` and `validation.json`: style audit and actual Godot loader checks.

| BIN | M09 tris | M10 tris |
| --- | ---: | ---: |
| 1005273 | 840 | 874 |
| 1005272 | 1208 | 1578 |
| 1005271 | 896 | 950 |
| 1005270 | 1844 | 2358 |
| 1005269 | 1684 | 1846 |
| Total | 6472 | 7606 |

All five satisfy 800–2,500 triangles, one material surface each, original 256x256 nearest diffuse texture, baked vertex colors and unlit material. Godot 4.8 (isolated project with unchanged LES validator from Claude's feature branch and its actual world origin): five generated, zero errors, zero warnings. Five added Python tests passed, covering profiles, compatibility, deterministic choices, sweep geometry, manifests and model hashes.

## Reproduction

```sh
D=tools/les_pipeline
blender -b --python-exit-code 1 --python "$D/m10_generate.py" -- --manifest "$D/contract_pilot/manifest.json" --concept "$D/m09_pilot/concept_profiles.json" --out /tmp/les-m10
blender -b --python-exit-code 1 --python "$D/render_archetype_block.py" -- --delivery /tmp/les-m10 --out /tmp/les-m10/preview.png
blender -b --python-exit-code 1 --python "$D/render_architecture_detail.py" -- --delivery /tmp/les-m10 --out /tmp/les-m10/detail.png
(cd "$D" && python -m unittest -v test_architecture)
```

Run the unchanged Godot validator in Claude's checkout:
```sh
godot --headless --path . -s res://systems/les_pipeline/validate_block.gd -- --manifest=/tmp/les-m10/manifest.json
```

## Visual gate

The close-up reads more architectural, although the cornice frieze is still simplified and repetitive, facades are brighter/cleaner than the concept and the block lacks verified ironwork, signage, ACs, clutter and decals. The pilot is not a full player-camera capture or FPS benchmark. No macOS testing. Modern infill, wider commercial, corner and other archetypes still require their own facade systems. No claim that 22 definitions is the full proposed catalog. Extend the library in response to visual needs rather than chasing an arbitrary component count. Next: street-level inhabited test block with a few reusable prop attachments and manually curated focal points.
