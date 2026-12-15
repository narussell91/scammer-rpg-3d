# M05 authored storefront pilot: Luke's

Read the canonical skill at skills/retro-low-poly-game-asset/SKILL.md and the referenced JSON first.

Status: editable Blender generator authored; Blender execution and visual review pending. No runtime integration. The owner-supplied concept is the visual reference, not a measured facade survey.

## Build
From the M05 worktree:
```sh
/Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --python-exit-code 1 --python tools/art/m05/generate_lukes.py -- --revision v001 --render
```
Outputs art_source/blender/m05/lukes/lukes_v001.blend, JSON report and optional PNG. Existing revision files are never overwritten. Open the blend, then Save As lukes_artist_v001.blend before editing. Regenerate only to a new revision, never over manual edits.

## Artist workflow
Collections 01–07 separate masonry, frame, door, sign, display, fixtures and optional glazing. 90 is preview sidewalk, 91 review camera/lights. Text is editable Blender font, not exact logo. Replace with authorized lettering texture or traced vector artwork. Packed 256px diffuse textures are initial procedural materials; replace or paint localized weathering. Glass collection is disabled intentionally so you can inspect and edit merchandise; configure a restrained transparent material before enabling it. The shallow display room has backing, returns, floor and ceiling; garments have actual silhouette and depth. No NPC or dog mesh is included in this pilot.

Review camera is set up for a neutral isolated model render. Use Numpad 0 (or View > Cameras > Active Camera), F12 to render, material preview for editing. Inspect front and oblique views. The grid is an editor overlay, not modeled geometry.

## Integration gate
The concept module is provisionally 4.2 x 3.78 m, while the existing M03 Luke's manifest reports a 12.774 m frontage, 3.7 m height and door center -1.311 m. Resolve actual commercial intervals and measurements before runtime placement. Never stretch the module across the whole frontage, change a surveyed footprint, or obscure a residential door. Shallow interior needs a deliberate opening in existing visual facade and collision remains independently controlled. No runtime GLB exported by this study; export only after approval, excluding preview collections and configuring glazing. Mesh triangle count in report excludes editable font tessellation; measure evaluated export and document deviations from style target.

Branch is based on M03 main; canonical style documents copied from feature/retro-art-skill without merging unrelated M04 production changes. No existing game files modified. Do not merge into main until artist review. Subsequent five storefronts deferred until the Luke's pilot is evaluated.
