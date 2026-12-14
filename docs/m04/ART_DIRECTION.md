# M04 art direction — Broome and Orchard

`owner_visual_approval`: false. This is the hero-intersection pass. It is not approval to restyle the other buildings.

## References

GTA III (2001) for a textured, slightly grimy street at eye height. Ape Escape (1999) for readable silhouettes and a little personality in signs, trees, and cars. Ocarina of Time (1998) for a composed view: a corner, a path, and a closed distance. Photographs in `REFERENCE_REGISTER.json` informed brick, sash, and street-wall continuity. No photograph pixels and no shop logos were copied.

## Locked light

Muted daylight, written into `broome_orchard.tscn`.

- Sky is a procedural gradient, top `#94A8BD`, horizon `#C7C2B3`.
- Sun is warm-white `#F2E0C2`, energy 1.1, rotation (−52°, 28°, 0), two-split shadows.
- Ambient is cool gray at energy 0.62, so the shadow side of a storefront stays readable.
- Exponential fog, density 0.0045, aerial perspective 0.4. Godot Compatibility accepted this in the browser export (`fog_enabled true`, `background_mode 2`).

Rejected after looking at the captures:

- **Warm afternoon** (`docs/m04/evidence/light_warm`). The low sun and orange horizon read as a grade. The brief rules that out.
- **Heavy haze** (`docs/m04/evidence/light_hazy`, density 0.012). The street end closed, and the hero storefronts disappeared into it.
- **Neutral overcast** (`docs/m04/evidence/light_neutral`). Usable as a control. The sky is flatter and the shadows harder than the locked look.

The locked frames are `docs/m04/evidence/after/`, shot with the scene's own environment, not a capture override.

## Materials

Shared library, real-world repeat, low frequency. Brick courses are 2.0 m tiles (about 71 mm high). Sidewalk flags are 1.524 m (5 ft), two flags per concrete tile. Asphalt repeats at 8 m. A separate gray wear map, about 18 m across, keeps the dirt from tiling with the bricks. Glass is single-sided so the map edge does not grow orphan panes. Grime on brick is a height grade in the shader, plus a small per-building tint. This library is on every facade that already used those materials. Cornices, window cards, and air conditioners are not.

## Hero architecture

Only bins 1005447, 1005274, and 1005448 get the extra mesh: sash, blind, or curtain cards in some upper windows, at most three air conditioners per building, and a stone lip on the street wall. The other footprints keep their existing openings. Storefront lettering is an original geometric face, sized in fascia meters. Window displays are opaque shelf silhouettes. Door centers are unchanged.

## Street

Parked sedan, taxi, hatchback, and SUV are generic early-2000s silhouettes with one atlas each. They are not a specific production car. Street trees are a trunk, two branches, and olive leaf cards with cutout alpha (`MASK`), not spheres. Fictional tags sit on the brick band above Luke's tenant door. The intercom plates sit on the tenant jamb. Those moves are `artistic_placement`, not surveyed vandalism. Backdrop blocks and an asphalt skirt outside the playable streets are visual only. They have no collision and they do not add a street.

## What is still coarse

The tree is a young canopy, not a full crown. Some upper windows stay plain on purpose. The outward boundary camera still sees the end of the skirt, because that camera looks away from the block. From the sidewalk, Orchard and Broome close in haze and the backdrop masses.
