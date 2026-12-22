# M09 — Structured facade component study

Review-only upstream deliverable; no main merge or hero asset changes. This is the next iteration of the five Orchard South pilot parcels, not a survey of their actual elevations.

## Pipeline

One [GitHub Actions run](https://github.com/narussell91/scammer-rpg-3d/actions/runs/51086236611) used Gemini 3.1 Flash-Lite to extract five strict JSON design profiles from our own previously generated concept JPEG (hash checked); no provider photos submitted. The returned profiles contain only bounded counts, enumerated architectural components and a descriptive note. The run made one API request: 1,237 input and 584 output tokens (1,821 total); billing not checked. No generated code is executed.

The assignment of profiles to BINs, story/bay spacing fitted to the survey height, and two manual visual overrides (angular lintel on concept front 2; near-black shop fascia on front 5) are explicit in m09_profiles.py. They are design choices, not observations from identified properties. The source_commit field inherited from the survey manifest identifies the underlying source, not this generator revision.

## Output

- Original 256x256 diffuse atlas (16 tiles), nearest sampling, baked vertex colors, unlit, no authored PBR/normal/specular maps. One mesh/material surface per building.
- Layered window jambs/sills, flat or pediment lintels, cornice/parapet profiles, recessed separate residential entries, divided storefront mullions and panels, local material wear. No invented business signage.
- Five GLBs: 840 / 1,208 / 896 / 1,844 / 1,684 triangles in street order. Total 6,472 versus the previous 7,434 (12.9% lower). All within the owner-specified 800–2,500 range.
- Identical surveyed footprints, front bearing, roof heights and ground positions. Roofs and party walls remain simple. Same atlas shared key does not yet guarantee runtime texture deduplication or draw-call batching.
- Separate generic three-level fire-escape model: 444 triangles, 128px binary alpha rail mask, nearest sampling, hard-edge low-poly decks/steps/stringers. No connection to any parcel, no claim of code-compliant egress; omitted from the building manifest. No verified escape/hero/storefront assignments changed.
- The facade preview is an orthographic comparison, not the player's view. It is still substantially plainer than the Nano Banana concept, especially in cornice silhouette, signage, individual weathering and ironwork. No full world readiness claim.

## Validation

Blender 4.3.2; Claude's unchanged Godot 4.8 validator: 5 generated, 0 errors, 0 warnings; one surface each. Godot imported the generic ironwork as alpha-scissor, nearest, unshaded, 128x128; inspected embedded PNG alpha values exactly 0 and 255. All 20 Python tests passed. No macOS or full-game FPS benchmark. The delivery is isolated from normal Godot imports using .gdignore.

## Reproduce

From upstream checkout (use a fresh output directory):

```sh
D=tools/les_pipeline
blender -b --python-exit-code 1 --python "$D/m09_generate.py" -- --manifest "$D/contract_pilot/manifest.json" --concept "$D/m09_pilot/concept_profiles.json" --out /tmp/les-m09
blender -b --python-exit-code 1 --python "$D/render_archetype_block.py" -- --delivery /tmp/les-m09 --out /tmp/les-m09/preview.png
blender -b --python-exit-code 1 --python "$D/m09_ironwork.py" -- --out /tmp/les-m09-ironwork
(cd "$D" && python -m unittest -v test_m09 test_retro_style test_archetype_study test_kartaview_adapter test_kartaview_diverse)
```

The editable .blend sources referenced in the manifest are generated locally, not committed; the recipe is the source of truth. No further paid run is necessary to regenerate.

Claude's branch retains the loader and validator; test in an isolated worktree:
```sh
godot --headless --path . -s res://systems/les_pipeline/validate_block.gd -- --manifest=/tmp/les-m09/manifest.json --json=/tmp/les-m09/validation.json
```

## Next visual gate

Before bulk generation, add distinctive cornice profiles, storefront decals and signage where authorized, better material aging and selected roof/side details. Separately agree with Claude on an explicit interpretive fire-escape status and allowable geometry projection; keep evidence-based and unverified placement distinct. Build a street-level block render with the real player camera and compare to the concept. Hero buildings retain precedence, including Scarr's and Leisure Centre outside the current pilot.
