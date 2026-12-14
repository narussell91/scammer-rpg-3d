# M04 manual visual checklist

Use it with the side-by-side sheets from `tests/visual/compare.py compare`. Automated warnings only point at frames worth looking at. A human makes every call below. Record each item as **pass / issue / n/a** with the pose ID and a short note. Owner visual approval is a separate decision and is not implied by this checklist.

Review at 1280×720, at 100 % zoom, one pose at a time, A and B side by side.

## Boundary voids
- [ ] No sky or background colour visible *below* the horizon where ground should continue (poses `boundary`, `15_seam`, `12_oblique`, `01_overhead` edges).
- [ ] The edge of the modelled area is hidden or deliberately terminated (fence, building, fog) from every street-level pose.
- [ ] No gaps between the road, curb, sidewalk and building base (look along the curb lines in `02`–`06`).

Known at the M03 baseline: `boundary` shows open sky below the horizon past the road end. `01_overhead` shows background around the block, which is expected for an orthographic overview.

## Floating windows and detached geometry
- [ ] Every window, door and fascia sits on a wall. No panels float in the air (M03 `boundary` shows dark panels floating above the horizon).
- [ ] Window frames are flush or recessed consistently. Nothing pokes through a wall from behind (`11_windows`, shop obliques).
- [ ] Storefronts line up with the facade above them, with no vertical gap or overlap (`shop_*_front`).

## Grounded props
- [ ] Props stand on the surface below them: no hovering and no sinking (`13_furniture`, `prop_*`, hydrants, trees, bins, cars).
- [ ] Cars are on the road and not inside the curb. Trees and poles stand on the sidewalk.
- [ ] Contact shadows exist where expected. A prop without a shadow may be floating.

## Signage readability
- [ ] Shop names are legible at the front pose (`shop_*_front`) and recognisable at the oblique pose.
- [ ] The street sign reads correctly (`prop_orchard_broome_sign`). Text is not mirrored, clipped or z-fighting.
- [ ] No sign text is cut by a wall edge or door frame.

## Seams
- [ ] No visible texture seams or brightness steps between adjacent facade modules or sidewalk tiles (`15_seam`, `04`, `05`).
- [ ] No z-fighting flicker on coplanar surfaces. Compare the two repeat captures: if `repeat_identical` is false on an art view, look for flicker.
- [ ] No cracks or light leaks at building corners (`06_corner`, `12_oblique`).

## Glass
- [ ] Shop glass reads as glass: some reflection or tint, and the interior is either visible or plausibly obscured. It is not opaque grey or invisible.
- [ ] No sorting errors (objects behind glass drawn in front of it, or vanishing).
- [ ] Glass edges sit inside their frames.

## Style consistency
- [ ] Texel density is similar across neighbouring buildings and props (no one blurry or one razor-sharp element).
- [ ] Palette and roughness are consistent across the block. New assets don't look like a different game.
- [ ] Lighting direction and shadow softness match between views (compare `lighting_state` in `capture.json` when shadows differ).

## UI view (`ui_hud_spawn`, separate from art views)
- [ ] The status panel shows text and does not cover the right side of the screen. (The M03 baseline failed this on a fresh boot. Fixed in M04-QA: see `STATUS_PANEL_ANOMALY.md`.)
- [ ] The debug HUD is legible and does not overlap the status panel.

## Recording results

Copy the table below into the review notes.

| pose | category | pass / issue | note |
|---|---|---|---|
| | | | |
