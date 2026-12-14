# M04 environment art progress

Branch: `feature/m04-environment-art`
Base: `c1808768d217e49e45010dbda098a550d9c72baa`. Contract commit: `1a68926`.
`owner_visual_approval`: false. Stop at the hero intersection.

## A0

Matched M03 captures are in `docs/m04/evidence/before/` (29 frames). Defects recorded there: flat sky, hard sun, noisy brick, uniform windows, bitmap signs, box cars, sphere trees, a tag across the tenant door, an intercom in the glass, and orphan panes at the map edge.

## A1

Three lighting trials are in `light_neutral`, `light_warm`, and `light_hazy`. Warm was rejected as an orange grade. Density 0.012 haze buried the shops. The locked look is muted daylight in `broome_orchard.tscn`, captured with the scene environment in `evidence/after/`. Browser export reported `fog_enabled true` and sky `background_mode 2`.

## A2

`tools/art/m02/textures.py` now builds low-frequency brick, stone, asphalt, flagstone, curb, and wear maps at measured repeats. Facades were rebuilt (71 buildings, 191085 triangles). Glass is single-sided. The brick shader and a small per-building tint are in `m02_visuals.gd`. This library is shared. It is not a new cornice on every building.

## A3

Hero window cards, at most three air conditioners per hero building, and cornice lips are in `world/buildings/generated/m04/hero_dressing.glb`. The five storefronts were regenerated. Door centers stayed −1.311, 3.489, 2.151, −0.025, 0.764. `STOREFRONT_SLOTS.json` is unchanged.

## A4

Sedan, taxi, hatchback, SUV, and both street trees were replaced in place. Leaf cards use glTF `MASK`.

## A5

Street shader uses the new asphalt, 5 ft flags, curb, and macro wear. Fictional tags sit on the brick band above Luke's tenant door. Intercom 6 and 12 sit on the tenant jamb (`artistic_placement`). Backdrop masses and an asphalt skirt are visual only.

## A6

Geography 25/25. `validate_m03` pass. M01 0 FAIL. M03 0 FAIL, including Coffee Run on this world. Desktop 30 s route: 119.7 fps median, p95 13.3 ms, 396 draws, 126937 tris, 34.0 MiB textures. Chrome ANGLE probe: five signals, one Coffee Run reward, save written, fog on, 59.9 fps on the 3 s sample after the walk. Handoff is `HANDOFF.md` / `HANDOFF.json`. Waiting on Nate before any wider restyle.
