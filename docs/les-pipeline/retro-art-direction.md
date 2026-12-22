# Retro architectural art direction — M09 design contract

Adopt the owner-provided [retro_style_contract.json](../../tools/les_pipeline/retro_style_contract.json), style ID `retro_low_poly_game_asset`, version 1.0.0. Reference era: early 2000s polygonal PS2/PC environment art; original game assets, not reproductions of other games. LES geography and authored hero locations remain the architectural source of truth. Detail and variety in the Nano Banana concept remain the art-quality target; reduce fidelity of **rendering**, not fidelity of local architecture.

## Implementation decisions

| Element | Rule |
|---|---|
| Ordinary building triangles | 800–2,500 target; no arbitrary subdivision for simpler objects. Existing hero geometry and overrides not replaced. Tier ceilings from loader remain unchanged. |
| Texture | 128 or 256 px diffuse sheet(s), nearest pixel sampling; no normal/specular/metallic maps. Shared opaque atlas where possible. |
| Lighting | Original quantized diffuse colors, deterministic baked vertex shading multiplied by diffuse in unlit glTF material. No modern PBR shading. Future painted weathering, AO and shadow details are art requirements. |
| Silhouettes | Hard angular geometry on massing, cornices, reveals and storefronts; structural deck/platform geometry if supported by reference. Thin railings, ladders and vegetation may use binary opaque/transparent cutouts (MASK, not blended). A future cutout library and real facade placement are still needed. |
| Imperfections | Slight texture stretch, crunchy pixel palette and faceted seams intentional. Affine warping optional later; not implemented in this pilot. |
| Survey and modularity | Existing footprint/height/anchor/collision are authoritative. Sidewalk slab, grid, axis gizmo and gray background in asset preview only, never embedded in survey GLB, because Godot already owns streets and sidewalks. Props/NPCs separately instantiated. |
| Camera | Original user prompt 3/4 perspective for presentation, neutral #D0D0D0 (the input lists two grays; chose stated hex). Use clean front orthographic elevation without grid or props for machine interpretation. |
| Signage | Exact owner-approved hero lettering; no random branding for generic buildings. Remain separate overrides. Preserve Luke's, Bar Valentina and all existing hero storefronts. |

## New technical retro pilot

Existing `archetype_pilot` remains an unchanged baseline. New `retro_pilot` is a separate review-only delivery. Reused surveyed footprints, heights and explicit interpretive profiles; no new claims about actual windows, shop identity or fire escapes. No new Gemini API calls, no photos uploaded.

- Added `--retro` flag to Blender generator; 256x256 atlas, 5-bit/channel-like quantization, unlit material with actual exported COLOR_0 vertex colors and nearest sampler. No specular/normal maps; one surface per building. 858–2,156 tris, 7,434 total.
- Style audit checks glTF unlit extension, embedded diffuse dimensions, vertex colors, sampler, triangle limit, opacity mode and absence of extra maps. It does not verify visual likeness, alpha pixels or semantic architectural detail.
- Godot 4.8 validator passed all five, 0 errors and 0 warnings. An independent representative Godot GLTFDocument import confirmed unshaded, nearest-with-mipmaps and vertex-color-as-albedo. 0.33 MB imported texture per building vs 1.33 MB previously; still separate embedded textures, not shared GPU memory or batched draws.
- 16 Python tests passed (including the original 12 and four new style checks).
- Updated Gemini concept prompt compiler to inject owner style; two prompt views, orthographic elevation versus 3/4 asset presentation. No paid call made this iteration.
- `viewport.jpg` is an actual Blender render of a representative exported GLB, with neutral presentation grid and slab. They are not part of GLB. This remains a simple unadorned interpretation, not a finished asset. Architectural ornament, reference-verified fire escape placement, true cutout planes, rich diffuse wear, AO, roof/set dressing, and automatic spec conversion not delivered yet. No game integration or hardware performance measurement.

Rebuild:
```sh
blender -b --python-exit-code 1 --python tools/les_pipeline/archetype_study.py -- --manifest tools/les_pipeline/contract_pilot/manifest.json --out /tmp/les-retro --retro
blender -b --python-exit-code 1 --python tools/les_pipeline/render_retro_asset.py -- --model /tmp/les-retro/models/bin_1005272.glb --out /tmp/les-retro/viewport.png
(cd tools/les_pipeline && python -m unittest -v test_retro_style test_archetype_study test_kartaview_adapter test_kartaview_diverse)
```

## Next M09 work

1. Build explicit concept-to-structured-profile converter using original generated elevations and text architecture descriptions; visual review before mesh generation.
2. Make corner, tenement and storefront component kit match Nano Banana concept at this art contract's resolution/material budget. Introduce atlas tiles for varied window trim, panels, weathered brick and cornices.
3. Coordinate with Claude on explicit reference/interpretive fire escape distinction, alpha-tested material class and batchable shared material override. No unsupported placement and no random party-wall escapes.
4. Keep original hero overrides, props and NPCs independent. Iterate pilot visually before scaling.
